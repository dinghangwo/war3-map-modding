#!/usr/bin/env python3
"""w3legacy - Warcraft III 1.27a (w3x/w3m) format toolkit.

Complements wc3-mcp on classic 1.27a maps: wc3-mcp only reads map-level files
there (its game-data catalog requires Reforged `.build.info`), while this tool
works directly on the binary formats inside the MPQ.

Commands (run `w3legacy.py <cmd> -h` for each):

  info      <map>                        summary: w3i / w3e / wts / script / objects / doo
  validate  <map>                        structural sanity checks (exit 1 on errors)
  cat       <map> <entry> [outfile]      dump one archive entry
  replace   <map> <entry> <file>         overwrite/add one entry
  extract   <map> <outdir>               extract all entries
  w3i-get   <map>                        show map header (name/author/desc/...)
  w3i-set   <map> --name ... --author ... --desc ... --players ...
  wts-list  <map> [--grep TEXT]          list wts strings
  wts-set   <map> (--id N | --old TEXT) --text TEXT [--all]
  w3o-list  <map> <entry> [--id ID] [--field ID]
  w3o-get   <map> <entry> <objid> [--field ID]
  w3o-set   <map> <entry> <objid> <field> <value> [--vt N]
  doo-list  <map> [--units] [--doodads]
  w3e-info  <map>
  selftest  [workdir]                    synthetic round-trip test, no game needed

Requires: Python 3.9+, StormLib.dll (x64 UNICODE build) next to w3mpq.py or
STORMLIB_DLL env. All map writes go through StormLib; originals are never
touched unless you pass the map path itself - work on a copy.
"""
import argparse
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w3mpq  # noqa: E402

W3I_KEYS = ("name", "author", "desc", "players")


def _dec(b):
    for enc in ("utf-8", "gbk"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1")


def _cstr(b, o):
    e = b.index(b"\x00", o)
    return _dec(b[o:e]), e + 1


def _enc(s):
    return s.encode("utf-8")


# --------------------------------------------------------------------------
# w3i (map header, v25 = 1.27a)
# --------------------------------------------------------------------------
def w3i_parse(data):
    if len(data) < 16:
        raise ValueError("w3i too short")
    ver, mv, ev = struct.unpack_from("<iii", data, 0)
    if ver != 25:
        raise ValueError("unsupported w3i version %d (w3legacy targets 1.27a, v25)" % ver)
    o = 12
    name, o = _cstr(data, o)
    author, o = _cstr(data, o)
    desc, o = _cstr(data, o)
    rec, o = _cstr(data, o)
    header_end = o
    cam = struct.unpack_from("<8f", data, o); o += 32
    comp = struct.unpack_from("<4i", data, o); o += 16
    width, height = struct.unpack_from("<ii", data, o); o += 8
    flags, = struct.unpack_from("<I", data, o); o += 4
    tileset = chr(data[o]); o += 1
    ls_id, = struct.unpack_from("<i", data, o); o += 4
    ls = []
    for _ in range(4):
        s, o = _cstr(data, o); ls.append(s)
    gds, = struct.unpack_from("<i", data, o); o += 4
    pro = []
    for _ in range(4):
        s, o = _cstr(data, o); pro.append(s)
    fog_type, = struct.unpack_from("<i", data, o); o += 4
    fz1, fz2, fd = struct.unpack_from("<fff", data, o); o += 12
    fog_color = data[o:o + 4]; o += 4
    weather = data[o:o + 4]; o += 4
    sound, o = _cstr(data, o)
    light = data[o:o + 1]; o += 1
    water = data[o:o + 4]; o += 4
    pcount, = struct.unpack_from("<i", data, o); o += 4
    players = []
    for _ in range(pcount):
        num, ptype, race, fixed = struct.unpack_from("<iiii", data, o); o += 16
        pname, o = _cstr(data, o)
        px, py = struct.unpack_from("<ff", data, o); o += 8
        low, high = struct.unpack_from("<II", data, o); o += 8
        players.append({"num": num, "type": ptype, "race": race, "fixed": fixed,
                        "name": pname, "x": px, "y": py,
                        "ally_low": low, "ally_high": high})
    fcount, = struct.unpack_from("<i", data, o); o += 4
    forces = []
    for _ in range(fcount):
        fflag, pf = struct.unpack_from("<II", data, o); o += 8
        fname, o = _cstr(data, o)
        forces.append({"flag": fflag, "players_flag": pf, "name": fname})
    return {
        "version": ver, "map_version": mv, "editor_version": ev,
        "name": name, "author": author, "desc": desc, "players": rec,
        "header_end": header_end,
        "camera": cam, "camera_complements": comp,
        "width": width, "height": height, "flags": flags, "tileset": tileset,
        "loading_screen": {"id": ls_id, "path": ls[0], "text": ls[1], "title": ls[2], "subtitle": ls[3]},
        "game_data_set": gds,
        "prologue": {"path": pro[0], "text": pro[1], "title": pro[2], "subtitle": pro[3]},
        "fog": {"type": fog_type, "start_z": fz1, "end_z": fz2, "density": fd,
                "color": list(fog_color)},
        "environment": {"weather": list(weather), "sound": sound,
                        "light": list(light), "water": list(water)},
        "player_count": pcount, "player_list": players, "forces": forces,
        "tail_consumed": o, "total": len(data),
    }


def w3i_header_bytes(ver, mv, ev, name, author, desc, rec):
    return (struct.pack("<iii", ver, mv, ev) + _enc(name) + b"\x00" + _enc(author) + b"\x00"
            + _enc(desc) + b"\x00" + _enc(rec) + b"\x00")


def w3i_set_fields(data, **changes):
    info = w3i_parse(data)
    vals = {k: info[k] for k in W3I_KEYS}
    for k, v in changes.items():
        if v is not None:
            vals[k] = v
    head = w3i_header_bytes(info["version"], info["map_version"], info["editor_version"],
                            vals["name"], vals["author"], vals["desc"], vals["players"])
    return head + data[info["header_end"]:]


# --------------------------------------------------------------------------
# wts (trigger strings)
# --------------------------------------------------------------------------
_WTS_RE = re.compile(r"STRING\s+(\d+)\s*\r?\n\{\r?\n(.*?)\r?\n\}", re.S)


def wts_parse(data):
    text = data.decode("utf-8-sig", "replace")
    out = []
    for m in _WTS_RE.finditer(text):
        out.append((int(m.group(1)), m.group(2)))
    return out


def wts_build(entries):
    parts = []
    for sid, text in sorted(entries):
        parts.append("STRING %d\r\n{\r\n%s\r\n}\r\n\r\n" % (sid, text))
    return b"\xef\xbb\xbf" + "".join(parts).encode("utf-8")


# --------------------------------------------------------------------------
# object data (w3u/w3t/w3b/w3d/w3q/w3a/w3h)
# --------------------------------------------------------------------------
OBJ_VT_INT = (0, 4, 5)
OBJ_VT_FLOAT = (1, 2)
OBJ_VT_STR = (3, 8)
OBJ_VT_LIST = (6, 7)


def _parse_mod(b, o):
    fid = b[o:o + 4].decode("latin-1"); o += 4
    vt, = struct.unpack_from("<i", b, o); o += 4
    if vt in OBJ_VT_INT or vt in (4, 5):
        val, = struct.unpack_from("<i", b, o); o += 4
    elif vt in OBJ_VT_FLOAT:
        val, = struct.unpack_from("<f", b, o); o += 4
    elif vt in OBJ_VT_STR:
        raw, o = _cstr_bytes(b, o)
        val = _dec(raw)
    elif vt in OBJ_VT_LIST:
        n, = struct.unpack_from("<i", b, o); o += 4
        val = list(struct.unpack_from("<%di" % n, b, o)) if n else []
        o += 4 * n
    else:
        raise ValueError("unknown mod value type %d at offset %d" % (vt, o))
    end, = struct.unpack_from("<i", b, o); o += 4
    if end != 0:
        raise ValueError("bad mod terminator %d at offset %d" % (end, o))
    return [fid, vt, val], o


def _cstr_bytes(b, o):
    e = b.index(b"\x00", o)
    return b[o:e], e + 1


def _parse_rows(b, o, count):
    rows = []
    for _ in range(count):
        old = b[o:o + 4].decode("latin-1"); o += 4
        new = b[o:o + 4].decode("latin-1"); o += 4
        nmod, = struct.unpack_from("<i", b, o); o += 4
        mods = []
        for _ in range(nmod):
            m, o = _parse_mod(b, o)
            mods.append(m)
        rows.append({"old": old, "new": new, "mods": mods})
    return rows, o


def w3o_parse(data):
    ver, c1 = struct.unpack_from("<ii", data, 0)
    rows1, o = _parse_rows(data, 8, c1)
    c2, = struct.unpack_from("<i", data, o); o += 4
    rows2, o = _parse_rows(data, o, c2)
    if o != len(data):
        raise ValueError("trailing bytes after object data: %d/%d" % (o, len(data)))
    return {"version": ver, "original": rows1, "custom": rows2}


def _pack_mod(b, m):
    fid, vt, val = m
    out = fid.encode("latin-1") + struct.pack("<i", vt)
    if vt in OBJ_VT_INT or vt in (4, 5):
        out += struct.pack("<i", int(val))
    elif vt in OBJ_VT_FLOAT:
        out += struct.pack("<f", float(val))
    elif vt in OBJ_VT_STR:
        out += _enc(str(val)) + b"\x00"
    elif vt in OBJ_VT_LIST:
        out += struct.pack("<i", len(val)) + struct.pack("<%di" % len(val), *[int(v) for v in val])
    else:
        raise ValueError("unknown vt %d" % vt)
    return out + struct.pack("<i", 0)


def w3o_build(obj):
    out = bytearray(struct.pack("<ii", obj["version"], len(obj["original"])))
    for rows, key in ((obj["original"], None), (obj["custom"], "custom")):
        if key == "custom":
            out += struct.pack("<i", len(rows))
        for r in rows:
            out += r["old"].encode("latin-1") + r["new"].encode("latin-1")
            out += struct.pack("<i", len(r["mods"]))
            for m in r["mods"]:
                out += _pack_mod(None, m)
    return bytes(out)


def _parse_value(vt, raw):
    if vt in OBJ_VT_INT or vt in (4, 5):
        try:
            return int(raw, 0)
        except ValueError:
            return int(float(raw))
    if vt in OBJ_VT_FLOAT:
        return float(raw)
    if vt in OBJ_VT_STR:
        return raw
    if vt in OBJ_VT_LIST:
        return [int(x, 0) for x in raw.replace(",", " ").split()]
    raise ValueError("unknown vt %d" % vt)


def _all_rows(obj):
    for r in obj["original"]:
        yield "original", r
    for r in obj["custom"]:
        yield "custom", r


def _clean_id(s):
    return s.replace("\x00", "").strip()


def _find_row(obj, objid):
    for kind, r in _all_rows(obj):
        if _clean_id(r["new"]) == objid or _clean_id(r["old"]) == objid:
            return kind, r
    return None, None


# --------------------------------------------------------------------------
# doo (placed units / doodads)
# --------------------------------------------------------------------------
def doo_parse(data):
    """war3map.doo (placed doodads)."""
    if data[:4] != b"W3do":
        raise ValueError("not a W3do file: %r" % data[:4])
    ver, unk = struct.unpack_from("<ii", data, 4)
    o = 12
    count, = struct.unpack_from("<i", data, o); o += 4
    objs = []
    for _ in range(count):
        oid = data[o:o + 4].decode("latin-1"); o += 4
        variation, = struct.unpack_from("<i", data, o); o += 4
        x, y, z = struct.unpack_from("<fff", data, o); o += 12
        angle, = struct.unpack_from("<f", data, o); o += 4
        sx, sy, sz = struct.unpack_from("<fff", data, o); o += 12
        visible, life = data[o], data[o + 1]; o += 2
        drop_table, = struct.unpack_from("<i", data, o); o += 4
        ndrops, = struct.unpack_from("<i", data, o); o += 4
        drops = []
        for _ in range(ndrops):
            drops.append({"item": data[o:o + 4].decode("latin-1"),
                          "chance": struct.unpack_from("<i", data, o + 4)[0]})
            o += 8
        serial, = struct.unpack_from("<i", data, o); o += 4
        objs.append({"id": oid, "variation": variation, "x": x, "y": y, "z": z,
                     "angle": angle, "scale": [sx, sy, sz], "visible": visible,
                     "life": life, "drop_table": drop_table, "drops": drops,
                     "serial": serial})
    special_head, = struct.unpack_from("<i", data, o); o += 4
    specials = []
    if o + 4 <= len(data):
        nsp, = struct.unpack_from("<i", data, o); o += 4
        for _ in range(nsp):
            sid, unk2, a, b = struct.unpack_from("<iiii", data, o); o += 16
            specials.append({"id": sid, "unknown": unk2, "x": a, "y": b})
    return {"version": ver, "subversion": unk, "objects": objs,
            "special_head": special_head, "specials": specials, "consumed": o, "total": len(data)}


def units_doo_parse(data):
    """war3mapUnits.doo (placed units/items, TFT v8/subversion 11).

    Layout per the HiveWE 'war3mapUnits.doo Units & Items' wiki page:
    magic, version, subversion, count, then per unit: id, variation, pos,
    angle, scale, flags, player, unit flags, health, mana, item table, item
    sets, gold, acquire range, hero level, str/agi/int, inventory, modified
    abilities, random payload, custom color, waygate, creation number.
    """
    if data[:4] != b"W3do":
        raise ValueError("not a W3do file: %r" % data[:4])
    ver, sub = struct.unpack_from("<ii", data, 4)
    o = 12
    count, = struct.unpack_from("<i", data, o); o += 4
    units = []
    for _ in range(count):
        u = {}
        u["id"] = data[o:o + 4].decode("latin-1"); o += 4
        u["variation"], = struct.unpack_from("<i", data, o); o += 4
        u["x"], u["y"], u["z"] = struct.unpack_from("<fff", data, o); o += 12
        u["angle"], = struct.unpack_from("<f", data, o); o += 4
        u["scale"] = list(struct.unpack_from("<fff", data, o)); o += 12
        u["flags"], = struct.unpack_from("<b", data, o); o += 1
        u["player"], = struct.unpack_from("<h", data, o); o += 2
        u["unit_flags"], = struct.unpack_from("<i", data, o); o += 4
        u["health"], = struct.unpack_from("<i", data, o); o += 4
        u["mana"], = struct.unpack_from("<i", data, o); o += 4
        u["item_table"], = struct.unpack_from("<i", data, o); o += 4
        nsets, = struct.unpack_from("<i", data, o); o += 4
        u["item_sets"] = []
        for _ in range(nsets):
            nd, = struct.unpack_from("<i", data, o); o += 4
            drops = []
            for _ in range(nd):
                drops.append({"item": data[o:o + 4].decode("latin-1"),
                              "chance": struct.unpack_from("<i", data, o + 4)[0]})
                o += 8
            u["item_sets"].append(drops)
        u["gold"], = struct.unpack_from("<i", data, o); o += 4
        u["acquire"], = struct.unpack_from("<f", data, o); o += 4
        u["hero_level"], = struct.unpack_from("<i", data, o); o += 4
        u["strength"], u["agility"], u["intelligence"] = struct.unpack_from("<iii", data, o); o += 12
        ni, = struct.unpack_from("<i", data, o); o += 4
        u["inventory"] = []
        for _ in range(ni):
            slot, = struct.unpack_from("<i", data, o)
            item = data[o + 4:o + 8].decode("latin-1")
            o += 8
            u["inventory"].append({"slot": slot, "item": item})
        na, = struct.unpack_from("<i", data, o); o += 4
        u["abilities"] = []
        for _ in range(na):
            aid = data[o:o + 4].decode("latin-1")
            ac, lvl = struct.unpack_from("<ii", data, o + 4)
            o += 12
            u["abilities"].append({"id": aid, "autocast": ac, "level": lvl})
        isr, = struct.unpack_from("<i", data, o); o += 4
        u["is_random"] = isr
        if isr == 0:
            lv3 = int.from_bytes(data[o:o + 3], "little", signed=True)
            u["random"] = {"level": lv3, "item_class": data[o + 3]}
            o += 4
        elif isr == 1:
            u["random"] = {"group": struct.unpack_from("<i", data, o)[0],
                           "position": struct.unpack_from("<i", data, o + 4)[0]}
            o += 8
        elif isr == 2:
            nu, = struct.unpack_from("<i", data, o); o += 4
            arr = []
            for _ in range(nu):
                arr.append({"id": data[o:o + 4].decode("latin-1"),
                            "chance": struct.unpack_from("<i", data, o + 4)[0]})
                o += 8
            u["random"] = {"available": arr}
        else:
            raise ValueError("unknown is_random %d at offset %d" % (isr, o))
        u["custom_color"], u["waygate"], u["creation"] = struct.unpack_from("<iii", data, o); o += 12
        units.append(u)
    if o != len(data):
        raise ValueError("units doo: %d/%d bytes consumed" % (o, len(data)))
    return {"version": ver, "subversion": sub, "units": units, "consumed": o, "total": len(data)}


# --------------------------------------------------------------------------
# w3e header
# --------------------------------------------------------------------------
def w3e_parse(data):
    if data[:4] != b"W3E!":
        raise ValueError("not a W3E file: %r" % data[:4])
    ver, = struct.unpack_from("<i", data, 4)
    tileset = chr(data[8])
    o = 9
    custom, = struct.unpack_from("<i", data, o); o += 4
    ng, = struct.unpack_from("<i", data, o); o += 4
    ground = [data[o + 4 * i:o + 4 * i + 4].decode("latin-1") for i in range(ng)]; o += 4 * ng
    nc, = struct.unpack_from("<i", data, o); o += 4
    cliff = [data[o + 4 * i:o + 4 * i + 4].decode("latin-1") for i in range(nc)]; o += 4 * nc
    width, height = struct.unpack_from("<ii", data, o); o += 8
    cx, cy = struct.unpack_from("<ff", data, o); o += 8
    expected = o + width * height * 7
    return {"version": ver, "tileset": tileset, "custom": custom,
            "ground_tilesets": ground, "cliff_tilesets": cliff,
            "width": width, "height": height, "center_x": cx, "center_y": cy,
            "header_bytes": o, "tiles_bytes": len(data) - o,
            "expected_tiles_bytes": width * height * 7}


# --------------------------------------------------------------------------
# helpers to read/write map entries
# --------------------------------------------------------------------------
def _read_map_entry(map_path, name, required=True):
    with w3mpq.Archive.open(map_path) as arc:
        if not arc.has(name):
            if required:
                raise SystemExit("map has no entry: " + name)
            return None
        return arc.read(name)


def _write_map_entry(map_path, name, data, compress=True):
    with w3mpq.Archive.open(map_path, writable=True) as arc:
        arc.add_bytes(name, data, compress=compress)
        arc.flush()


def _jass_stats(data):
    text = data.decode("utf-8-sig", "replace")
    lines = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
    funcs = len(re.findall(r"(?m)^\s*function\s+\w+", text))
    endf = len(re.findall(r"(?m)^\s*endfunction\b", text))
    return {"bytes": len(data), "lines": lines, "functions": funcs, "endfunctions": endf}


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------
def cmd_info(args):
    path = args.map
    print("map       :", os.path.abspath(path), "(%d bytes)" % os.path.getsize(path))
    with w3mpq.Archive.open(path) as arc:
        names = arc.names()
        print("mpq       : %d entries" % len(names))
        info = None
        try:
            info = w3i_parse(arc.read("war3map.w3i"))
            print("w3i       : v%d (map v%d, editor %d)" % (info["version"], info["map_version"], info["editor_version"]))
            print("name      :", info["name"])
            print("author    :", info["author"])
            print("desc      :", info["desc"])
            print("players   :", info["players"], "| player slots:", info["player_count"], "| forces:", len(info["forces"]))
            print("map size  : %dx%d tiles, tileset %s, flags 0x%X" % (info["width"], info["height"], info["tileset"], info["flags"]))
        except Exception as e:
            print("w3i       : FAILED:", e)
        if arc.has("war3map.w3e"):
            try:
                w3e = w3e_parse(arc.read("war3map.w3e"))
                print("w3e       : %dx%d tiles, tileset %s, %d ground / %d cliff tilesets" % (
                    w3e["width"], w3e["height"], w3e["tileset"], len(w3e["ground_tilesets"]), len(w3e["cliff_tilesets"])))
            except Exception as e:
                print("w3e       : FAILED:", e)
        for script in ("war3map.j", "war3map.lua"):
            if arc.has(script):
                data = arc.read(script)
                if script.endswith(".j"):
                    st = _jass_stats(data)
                    print("script    : %s, %d bytes, %d lines, %d functions (endfunction %d)" % (
                        script, st["bytes"], st["lines"], st["functions"], st["endfunctions"]))
                else:
                    print("script    : %s, %d bytes" % (script, len(data)))
        if arc.has("war3map.wts"):
            try:
                print("wts       : %d strings" % len(wts_parse(arc.read("war3map.wts"))))
            except Exception as e:
                print("wts       : FAILED:", e)
        total_obj = []
        for entry in ("war3map.w3u", "war3map.w3t", "war3map.w3b", "war3map.w3d",
                      "war3map.w3q", "war3map.w3a", "war3map.w3h"):
            if arc.has(entry):
                try:
                    obj = w3o_parse(arc.read(entry))
                    n = len(obj["original"]) + len(obj["custom"])
                    total_obj.append("%s=%d(%d orig + %d custom)" % (
                        entry.replace("war3map.", ""), n, len(obj["original"]), len(obj["custom"])))
                except Exception as e:
                    total_obj.append("%s=FAILED(%s)" % (entry.replace("war3map.", ""), e))
        print("objects   :", "; ".join(total_obj) if total_obj else "none")
        units = doodads = None
        if arc.has("war3mapUnits.doo"):
            try:
                units = len(units_doo_parse(arc.read("war3mapUnits.doo"))["units"])
            except Exception as e:
                units = "FAILED(%s)" % e
        if arc.has("war3map.doo"):
            try:
                doodads = len(doo_parse(arc.read("war3map.doo"))["objects"])
            except Exception as e:
                doodads = "FAILED(%s)" % e
        print("placed    : units=%s doodads=%s" % (units, doodads))
        if arc.has("war3map.wtg"):
            wtg = arc.read("war3map.wtg")
            print("triggers  : war3map.wtg present (%d bytes, sig %s)" % (len(wtg), wtg[:4].decode("latin-1", "replace")))
        if arc.has("war3map.wct"):
            print("trigger text: war3map.wct present (%d bytes)" % len(arc.read("war3map.wct")))
    if getattr(args, "json", False):
        # caller can pipe this; keep it short
        pass


def cmd_validate(args):
    path = args.map
    errors = []
    warns = []
    with w3mpq.Archive.open(path) as arc:
        names = set(arc.names())
        for req in ("war3map.w3i", "war3map.w3e"):
            if req not in names:
                errors.append("missing required entry: " + req)
        if "war3map.j" not in names and "war3map.lua" not in names:
            errors.append("missing script (war3map.j / war3map.lua)")
        for entry in sorted(names):
            try:
                arc.read(entry)
            except Exception as e:
                errors.append("cannot read %s: %s" % (entry, e))
        if "war3map.w3i" in names:
            try:
                w3i = w3i_parse(arc.read("war3map.w3i"))
                if not w3i["name"].strip():
                    warns.append("w3i map name is empty")
                if w3i["player_count"] <= 0:
                    warns.append("w3i has no players")
            except Exception as e:
                errors.append("w3i: %s" % e)
        if "war3map.w3e" in names:
            try:
                w3e = w3e_parse(arc.read("war3map.w3e"))
                if w3e["tiles_bytes"] != w3e["expected_tiles_bytes"]:
                    warns.append("w3e tile data size %d != expected %d (%dx%dx7)" % (
                        w3e["tiles_bytes"], w3e["expected_tiles_bytes"], w3e["width"], w3e["height"]))
            except Exception as e:
                errors.append("w3e: %s" % e)
        if "war3map.j" in names:
            st = _jass_stats(arc.read("war3map.j"))
            if st["functions"] != st["endfunctions"]:
                warns.append("jass: %d function vs %d endfunction" % (st["functions"], st["endfunctions"]))
        if "war3map.wts" in names:
            try:
                wts_parse(arc.read("war3map.wts"))
            except Exception as e:
                errors.append("wts: %s" % e)
        for entry in ("war3map.w3u", "war3map.w3t", "war3map.w3b", "war3map.w3d",
                      "war3map.w3q", "war3map.w3a", "war3map.w3h"):
            if entry in names:
                try:
                    w3o_parse(arc.read(entry))
                except Exception as e:
                    errors.append("%s: %s" % (entry, e))
        for entry in ("war3mapUnits.doo", "war3map.doo"):
            if entry in names:
                try:
                    if entry == "war3mapUnits.doo":
                        units_doo_parse(arc.read(entry))
                    else:
                        doo_parse(arc.read(entry))
                except Exception as e:
                    warns.append("%s: %s" % (entry, e))
    for w in warns:
        print("WARN :", w)
    for e in errors:
        print("ERROR:", e)
    print("validate: %s (%d errors, %d warnings)" % ("FAIL" if errors else "OK", len(errors), len(warns)))
    return 1 if errors else 0


def cmd_cat(args):
    data = _read_map_entry(args.map, args.entry)
    if args.outfile:
        with open(args.outfile, "wb") as fh:
            fh.write(data)
        print("wrote", len(data), "bytes to", args.outfile)
    else:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()


def cmd_replace(args):
    with open(args.file, "rb") as fh:
        data = fh.read()
    _write_map_entry(args.map, args.entry, data)
    print("replaced", args.entry, "<-", args.file, "(%d bytes)" % len(data))


def cmd_extract(args):
    out = os.path.abspath(args.outdir)
    os.makedirs(out, exist_ok=True)
    n = 0
    with w3mpq.Archive.open(args.map) as arc:
        for e in arc.entries():
            target = w3mpq._safe_join(out, e["name"])
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as fh:
                fh.write(arc.read(e["name"]))
            n += 1
    print("extracted", n, "entries to", out)


def cmd_w3i_get(args):
    info = w3i_parse(_read_map_entry(args.map, "war3map.w3i"))
    info.pop("tail_consumed", None)
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        for k in ("version", "map_version", "editor_version", "name", "author", "desc",
                  "players", "width", "height", "tileset", "flags", "player_count"):
            print("%-14s %s" % (k + ":", info[k]))
        print("player_list   :", json.dumps(info["player_list"], ensure_ascii=False))
        print("forces        :", json.dumps(info["forces"], ensure_ascii=False))


def cmd_w3i_set(args):
    data = _read_map_entry(args.map, "war3map.w3i")
    new = w3i_set_fields(data, name=args.name, author=args.author, desc=args.desc, players=args.players)
    if new == data:
        print("no change requested")
        return 1
    _write_map_entry(args.map, "war3map.w3i", new)
    info = w3i_parse(new)
    print("w3i updated:", info["name"], "|", info["author"], "|", info["desc"], "|", info["players"])


def cmd_wts_list(args):
    data = _read_map_entry(args.map, "war3map.wts")
    entries = wts_parse(data)
    shown = 0
    for sid, text in entries:
        if args.grep and args.grep not in text:
            continue
        print("[%d] %s" % (sid, text))
        shown += 1
    print("(%d strings, %d shown)" % (len(entries), shown), file=sys.stderr)


def cmd_wts_set(args):
    data = _read_map_entry(args.map, "war3map.wts")
    entries = wts_parse(data)
    changed = 0
    new_entries = []
    for sid, text in entries:
        hit = (args.id is not None and sid == args.id) or (args.old is not None and text == args.old)
        if hit and (args.all or changed == 0 or args.id is not None):
            text = args.text
            changed += 1
        new_entries.append((sid, text))
    if not changed:
        raise SystemExit("no wts string matched")
    _write_map_entry(args.map, "war3map.wts", wts_build(new_entries))
    print("wts updated: %d string(s)" % changed)


def cmd_w3o_list(args):
    obj = w3o_parse(_read_map_entry(args.map, args.entry))
    for kind, r in _all_rows(obj):
        oid = _clean_id(r["new"]); base = _clean_id(r["old"])
        if args.id and oid != args.id and base != args.id:
            continue
        mods = r["mods"]
        if args.field:
            mods = [m for m in mods if _clean_id(m[0]) == args.field]
        print("%-8s %-4s base=%-4s mods=%d" % (kind, oid, base, len(r["mods"])))
        for fid, vt, val in mods:
            print("    %-4s vt=%d %s" % (_clean_id(fid), vt, val))
    if args.summary:
        print("total:", len(obj["original"]) + len(obj["custom"]),
              "original:", len(obj["original"]), "custom:", len(obj["custom"]))


def cmd_w3o_get(args):
    obj = w3o_parse(_read_map_entry(args.map, args.entry))
    kind, r = _find_row(obj, args.objid)
    if r is None:
        raise SystemExit("object not found: " + args.objid)
    print("kind=%s id=%s base=%s mods=%d" % (kind, _clean_id(r["new"]), _clean_id(r["old"]), len(r["mods"])))
    for fid, vt, val in r["mods"]:
        if args.field and _clean_id(fid) != args.field:
            continue
        print("  %-4s vt=%d %s" % (_clean_id(fid), vt, val))


def cmd_w3o_set(args):
    obj = w3o_parse(_read_map_entry(args.map, args.entry))
    kind, r = _find_row(obj, args.objid)
    if r is None:
        raise SystemExit("object not found: " + args.objid)
    hit = None
    for m in r["mods"]:
        if _clean_id(m[0]) == args.field:
            hit = m
            break
    if hit is not None:
        vt = hit[1] if args.vt is None else args.vt
        hit[1] = vt
        hit[2] = _parse_value(vt, args.value)
    else:
        if args.vt is None:
            raise SystemExit("field %s not present on %s; pass --vt N to add it" % (args.field, args.objid))
        if not args.vt in OBJ_VT_INT + OBJ_VT_FLOAT + OBJ_VT_STR + OBJ_VT_LIST:
            raise SystemExit("bad --vt %s" % args.vt)
        r["mods"].append([args.field, args.vt, _parse_value(args.vt, args.value)])
    _write_map_entry(args.map, args.entry, w3o_build(obj))
    print("set %s.%s = %r (vt=%d)" % (args.objid, args.field, hit[2] if hit is not None else r["mods"][-1][2],
                                      hit[1] if hit is not None else args.vt))


def cmd_doo_list(args):
    targets = []
    if args.units:
        targets.append("war3mapUnits.doo")
    if args.doodads:
        targets.append("war3map.doo")
    if not targets:
        targets = ["war3mapUnits.doo", "war3map.doo"]
    for entry in targets:
        data = _read_map_entry(args.map, entry, required=False)
        if data is None:
            print("==", entry, ": absent ==")
            continue
        if entry == "war3mapUnits.doo":
            d = units_doo_parse(data)
            print("==", entry, ": %d units (v%d/%d, %d/%d bytes parsed) ==" % (
                len(d["units"]), d["version"], d["subversion"], d["consumed"], d["total"]))
            for u in d["units"]:
                print("  %-4s pos=(%.1f, %.1f, %.1f) facing=%.1f° player=%d hp=%d mana=%d lvl=%d items=%d abils=%d rand=%d" % (
                    _clean_id(u["id"]), u["x"], u["y"], u["z"], u["angle"] * 57.2957795,
                    u["player"], u["health"], u["mana"], u["hero_level"], len(u["inventory"]),
                    len(u["abilities"]), u["is_random"]))
        else:
            d = doo_parse(data)
            print("==", entry, ": %d objects (v%d/%d, %d/%d bytes parsed) ==" % (
                len(d["objects"]), d["version"], d["subversion"], d["consumed"], d["total"]))
            for o in d["objects"]:
                print("  %-4s var=%d pos=(%.1f, %.1f, %.1f) angle=%.1f scale=(%.2f,%.2f,%.2f) vis=%d life=%d drops=%d serial=%d" % (
                    _clean_id(o["id"]), o["variation"], o["x"], o["y"], o["z"], o["angle"] * 57.2957795,
                    o["scale"][0], o["scale"][1], o["scale"][2], o["visible"], o["life"], len(o["drops"]), o["serial"]))
            if d["specials"]:
                print("  specials:", len(d["specials"]))


def cmd_w3e_info(args):
    w = w3e_parse(_read_map_entry(args.map, "war3map.w3e"))
    print("w3e: v%d tileset=%s width=%d height=%d center=(%.1f, %.1f)" % (
        w["version"], w["tileset"], w["width"], w["height"], w["center_x"], w["center_y"]))
    print("     ground tilesets:", w["ground_tilesets"])
    print("     cliff tilesets :", w["cliff_tilesets"])
    print("     tiles bytes %d (expected %d)" % (w["tiles_bytes"], w["expected_tiles_bytes"]))


# --------------------------------------------------------------------------
# selftest: synthetic map, no game install needed
# --------------------------------------------------------------------------
def selftest(workdir):
    workdir = os.path.abspath(workdir)
    os.makedirs(workdir, exist_ok=True)
    map_path = os.path.join(workdir, "selftest.w3x")
    os.environ.setdefault("W3MPQ_TMP", os.path.join(workdir, "tmp"))
    w3mpq.TMP_DIR = os.environ["W3MPQ_TMP"]

    def mk_w3i(name="自测地图", author="作者", desc="说明", rec="任何"):
        head = w3i_header_bytes(25, 2, 6052, name, author, desc, rec)
        body = bytearray()
        body += struct.pack("<8f", -29440.0, -29952.0, 29440.0, 29440.0,
                            -29440.0, 29440.0, 29440.0, -29952.0)
        body += struct.pack("<4i", 6, 6, 4, 8)
        body += struct.pack("<ii", 468, 468)
        body += struct.pack("<I", 0xDC14)
        body += b"A"
        body += struct.pack("<i", -1)
        for s in ("", "", "", ""):
            body += s.encode() + b"\x00"
        body += struct.pack("<i", -1)
        for s in ("", "", "", ""):
            body += s.encode() + b"\x00"
        body += struct.pack("<i", 0)
        body += struct.pack("<fff", 3000.0, 5000.0, 0.5)
        body += bytes([0, 0, 0, 255])       # fog colour
        body += bytes([0, 0, 0, 0])         # weather
        body += b"\x00"                      # sound environment (empty string)
        body += b"\x00"                      # light environment
        body += bytes([255, 255, 255, 255])  # water colour
        body += struct.pack("<i", 1)  # player count
        body += struct.pack("<iiii", 0, 1, 1, 0) + "玩家 1".encode() + b"\x00"
        body += struct.pack("<ff", 25381.6152, 18973.1777)
        body += struct.pack("<II", 0, 0)
        body += struct.pack("<i", 1)  # forces
        body += struct.pack("<II", 0, 1) + "队伍 1".encode() + b"\x00"
        return head + bytes(body)

    w3i = mk_w3i()
    # sanity: parser should read it back
    parsed = w3i_parse(w3i)
    assert parsed["name"] == "自测地图" and parsed["player_count"] == 1, parsed
    wts = wts_build([(1, "玩家 1"), (2, "提示文字")])
    assert wts_parse(wts) == [(1, "玩家 1"), (2, "提示文字")], wts_parse(wts)
    obj = {"version": 2, "original": [], "custom": [
        {"old": "hfoo", "new": "h000", "mods": [
            ["unam", 3, "测试步兵"], ["uhpm", 0, 500], ["uubs", 1, 1.5]]},
    ]}
    w3u = w3o_build(obj)
    parsed_obj = w3o_parse(w3u)
    assert _clean_id(parsed_obj["custom"][0]["mods"][0][2]) == "测试步兵"
    assert abs(parsed_obj["custom"][0]["mods"][2][2] - 1.5) < 1e-6
    # modify & rebuild
    parsed_obj["custom"][0]["mods"][0][2] = "改过的步兵"
    parsed_obj["custom"][0]["mods"].append(["utub", 8, "新提示"])
    w3u2 = w3o_build(parsed_obj)
    assert w3o_parse(w3u2)["custom"][0]["mods"][3][2] == "新提示"

    # war3mapUnits.doo: one placed unit (TFT v8 / subversion 11), 127 bytes
    unit_bytes = (b"sloc" + struct.pack("<i", 0)
                  + struct.pack("<fff", 15360.0, -19072.0, 0.0)
                  + struct.pack("<f", 4.71238898)
                  + struct.pack("<fff", 1.0, 1.0, 1.0)
                  + struct.pack("<b", 2) + struct.pack("<h", 0)
                  + struct.pack("<iiii", 0, 0, 0, -1)   # flags, hp, mana, item table
                  + struct.pack("<i", 0)                # item sets
                  + struct.pack("<i", 0) + struct.pack("<f", 0.0)
                  + struct.pack("<i", 0)                # gold, acquire, hero level
                  + struct.pack("<iii", 0, 0, 0)        # str / agi / int
                  + struct.pack("<i", 0) + struct.pack("<i", 0)  # inventory, abilities
                  + struct.pack("<i", 0) + struct.pack("<i", 0)  # is_random=0, level/class
                  + struct.pack("<iii", -1, -1, 0))     # color, waygate, creation
    units_doo = b"W3do" + struct.pack("<ii", 8, 11) + struct.pack("<i", 1) + unit_bytes
    assert len(unit_bytes) == 111 and len(units_doo) == 127, len(units_doo)
    pu = units_doo_parse(units_doo)["units"][0]
    assert pu["id"] == "sloc" and pu["x"] == 15360.0 and pu["player"] == 0, pu

    if os.path.exists(map_path):
        os.unlink(map_path)
    arc = w3mpq.Archive.create(map_path, max_files=256)
    try:
        art = {"war3map.w3i": w3i,
               "war3map.wts": wts,
               "war3map.w3u": w3u,
               "war3mapUnits.doo": units_doo,
               "war3map.j": "function main takes nothing returns nothing\r\nendfunction\r\n".encode("utf-8"),
               "war3map.w3e": b"W3E!",  # deliberately minimal -> validate warns
               }
        for n, d in art.items():
            arc.add_bytes(n, d)
        arc.flush()
    finally:
        arc.close()
    with w3mpq.Archive.open(map_path) as a:
        assert a.read("war3map.w3i") == w3i
        assert w3i_parse(a.read("war3map.w3i"))["author"] == "作者"
    with w3mpq.Archive.open(map_path, writable=True) as a:
        a.add_bytes("war3map.w3i", w3i_set_fields(w3i, name="改名地图", desc="新说明"))
        a.flush()
    info = w3i_parse(_read_map_entry(map_path, "war3map.w3i"))
    assert info["name"] == "改名地图" and info["desc"] == "新说明" and info["player_list"][0]["name"] == "玩家 1"
    _write_map_entry(map_path, "war3map.w3u", w3u2)
    got = w3o_parse(_read_map_entry(map_path, "war3map.w3u"))
    assert got["custom"][0]["mods"][0][2] == "改过的步兵"
    print("SELFTEST OK ->", map_path)


def build_parser():
    ap = argparse.ArgumentParser(prog="w3legacy", description="Warcraft III 1.27a w3x format toolkit")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("info"); p.add_argument("map"); p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_info)
    p = sub.add_parser("validate"); p.add_argument("map"); p.set_defaults(func=cmd_validate)
    p = sub.add_parser("cat"); p.add_argument("map"); p.add_argument("entry"); p.add_argument("outfile", nargs="?")
    p.set_defaults(func=cmd_cat)
    p = sub.add_parser("replace"); p.add_argument("map"); p.add_argument("entry"); p.add_argument("file")
    p.set_defaults(func=cmd_replace)
    p = sub.add_parser("extract"); p.add_argument("map"); p.add_argument("outdir"); p.set_defaults(func=cmd_extract)

    p = sub.add_parser("w3i-get"); p.add_argument("map"); p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_w3i_get)
    p = sub.add_parser("w3i-set"); p.add_argument("map")
    for k in W3I_KEYS:
        p.add_argument("--" + k, default=None)
    p.set_defaults(func=cmd_w3i_set)

    p = sub.add_parser("wts-list"); p.add_argument("map"); p.add_argument("--grep", default=None)
    p.set_defaults(func=cmd_wts_list)
    p = sub.add_parser("wts-set"); p.add_argument("map")
    p.add_argument("--id", type=int, default=None); p.add_argument("--old", default=None)
    p.add_argument("--text", required=True); p.add_argument("--all", action="store_true")
    p.set_defaults(func=cmd_wts_set)

    p = sub.add_parser("w3o-list"); p.add_argument("map"); p.add_argument("entry")
    p.add_argument("--id", default=None); p.add_argument("--field", default=None)
    p.add_argument("--summary", action="store_true")
    p.set_defaults(func=cmd_w3o_list)
    p = sub.add_parser("w3o-get"); p.add_argument("map"); p.add_argument("entry"); p.add_argument("objid")
    p.add_argument("--field", default=None); p.set_defaults(func=cmd_w3o_get)
    p = sub.add_parser("w3o-set"); p.add_argument("map"); p.add_argument("entry"); p.add_argument("objid")
    p.add_argument("field"); p.add_argument("value"); p.add_argument("--vt", type=int, default=None)
    p.set_defaults(func=cmd_w3o_set)

    p = sub.add_parser("doo-list"); p.add_argument("map")
    p.add_argument("--units", action="store_true"); p.add_argument("--doodads", action="store_true")
    p.set_defaults(func=cmd_doo_list)
    p = sub.add_parser("w3e-info"); p.add_argument("map"); p.set_defaults(func=cmd_w3e_info)
    p = sub.add_parser("selftest"); p.add_argument("workdir", nargs="?", default=os.path.join(HERE, "..", "tmp_selftest"))
    p.set_defaults(func=lambda a: selftest(a.workdir))
    return ap


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    args = build_parser().parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
