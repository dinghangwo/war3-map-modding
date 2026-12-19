#!/usr/bin/env python3
"""w3mpq - StormLib MPQ bridge for Warcraft III map editing (ctypes, zero deps).

StormLib v9.40 x64 is built UNICODE, so every path argument is wchar_t*.
Entry names inside the archive stay ANSI (const char *).

  list    <map>                    list entries inside an MPQ / map file
  extract <map> <outdir>           extract every entry to a directory
  cat     <map> <name> [outfile]   dump one entry (stdout by default)
  replace <map> <name> <file>      add or overwrite one entry
  remove  <map> <name>             delete one entry
  compact <map>                    rebuild the archive after removals
  build   <indir> <outmap>         build a fresh MPQ archive from a directory
  info    <map>                    archive summary
  selftest [path]                  round-trip self test
"""
import argparse
import os
import sys

import ctypes
from ctypes import (POINTER, byref, c_bool, c_char, c_char_p, c_uint32,
                    c_void_p, c_wchar_p)

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_stormlib():
    """StormLib.dll is not shipped (third-party binary). Look in common spots.

    Override with the STORMLIB_DLL environment variable, or drop StormLib.dll
    (the x64 UNICODE build) next to this script.
    """
    env = os.environ.get("STORMLIB_DLL")
    if env:
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, "StormLib.dll"),
        os.path.join(here, "lib", "StormLib.dll"),
        os.path.join(os.path.dirname(here), "lib", "StormLib.dll"),
        os.path.join(os.path.dirname(here), "StormLib.dll"),
        r"C:\StormLib.dll",
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return candidates[0]


DLL_PATH = _find_stormlib()
TMP_DIR = os.environ.get("W3MPQ_TMP") or os.path.join(HERE, "tmp")

HANDLE = c_void_p
DWORD = c_uint32
BOOL = c_bool
MAX_PATH = 260

MPQ_OPEN_READ_ONLY = 0x00000100
MPQ_OPEN_NO_LISTFILE = 0x00010000
MPQ_CREATE_LISTFILE = 0x00100000
MPQ_CREATE_ATTRIBUTES = 0x00200000
MPQ_CREATE_SIGNATURE = 0x04000000
MPQ_FILE_COMPRESS = 0x00000200
MPQ_FILE_REPLACEEXISTING = 0x80000000
MPQ_COMPRESSION_ZLIB = 0x02
SFILE_OPEN_FROM_MPQ = 0x00000000


class SFILE_FIND_DATA(ctypes.Structure):
    _fields_ = [
        ("cFileName", c_char * MAX_PATH),
        ("szPlainName", c_void_p),
        ("dwHashIndex", DWORD),
        ("dwBlockIndex", DWORD),
        ("dwFileSize", DWORD),
        ("dwFileFlags", DWORD),
        ("dwCompSize", DWORD),
        ("dwFileTimeLo", DWORD),
        ("dwFileTimeHi", DWORD),
        ("lcLocale", DWORD),
    ]


def _load_library():
    if not os.path.isfile(DLL_PATH):
        raise SystemExit("StormLib not found: " + DLL_PATH)
    lib = ctypes.CDLL(DLL_PATH)
    sigs = {
        "SFileOpenArchive": ([c_wchar_p, DWORD, DWORD, POINTER(HANDLE)], BOOL),
        "SFileCreateArchive": ([c_wchar_p, DWORD, DWORD, POINTER(HANDLE)], BOOL),
        "SFileCloseArchive": ([HANDLE], BOOL),
        "SFileOpenFileEx": ([HANDLE, c_char_p, DWORD, POINTER(HANDLE)], BOOL),
        "SFileGetFileSize": ([HANDLE, POINTER(DWORD)], DWORD),
        "SFileReadFile": ([HANDLE, c_void_p, DWORD, POINTER(DWORD), c_void_p], BOOL),
        "SFileCloseFile": ([HANDLE], BOOL),
        "SFileAddFileEx": ([HANDLE, c_wchar_p, c_char_p, DWORD, DWORD, DWORD], BOOL),
        "SFileRemoveFile": ([HANDLE, c_char_p, DWORD], BOOL),
        "SFileFlushArchive": ([HANDLE], BOOL),
        "SFileCompactArchive": ([HANDLE, c_wchar_p, BOOL], BOOL),
        "SFileFindFirstFile": ([HANDLE, c_char_p, POINTER(SFILE_FIND_DATA), c_wchar_p], HANDLE),
        "SFileFindNextFile": ([HANDLE, POINTER(SFILE_FIND_DATA)], BOOL),
        "SFileFindClose": ([HANDLE], BOOL),
        "SFileSetLocale": ([DWORD], DWORD),
    }
    missing = []
    for name, pair in sigs.items():
        try:
            fn = getattr(lib, name)
        except AttributeError:
            missing.append(name)
            continue
        fn.argtypes = pair[0]
        fn.restype = pair[1]
    lib._missing = missing
    return lib


LIB = _load_library()
_K32 = ctypes.WinDLL("kernel32")


def _last_error():
    try:
        return int(_K32.GetLastError())
    except Exception:
        return 0


def _w(path):
    return os.fspath(path)


def _a(name):
    if isinstance(name, bytes):
        return name
    return os.fspath(name).encode("utf-8", "replace")


class MPQError(RuntimeError):
    def __init__(self, action, detail=""):
        code = _last_error()
        msg = str(action) + " failed"
        if detail:
            msg += " (" + str(detail) + ")"
        msg += " [win32 error " + str(code) + "]"
        super().__init__(msg)
        self.code = code


class Archive:
    def __init__(self, handle, path, writable):
        self._h = handle
        self.path = path
        self.writable = writable

    @classmethod
    def open(cls, path, writable=False):
        h = HANDLE()
        flags = 0 if writable else MPQ_OPEN_READ_ONLY
        if not LIB.SFileOpenArchive(_w(path), 0, flags, byref(h)):
            raise MPQError("open archive", path)
        return cls(h, path, writable)

    @classmethod
    def create(cls, path, max_files=4096):
        if os.path.exists(path):
            os.unlink(path)
        h = HANDLE()
        flags = MPQ_CREATE_LISTFILE | MPQ_CREATE_ATTRIBUTES
        if not LIB.SFileCreateArchive(_w(path), flags, int(max_files), byref(h)):
            raise MPQError("create archive", path)
        return cls(h, path, True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def entries(self, mask="*"):
        data = SFILE_FIND_DATA()
        out = []
        find = LIB.SFileFindFirstFile(self._h, _a(mask), byref(data), None)
        if not find:
            return out
        try:
            while True:
                out.append({
                    "name": data.cFileName.decode("mbcs", "replace"),
                    "size": int(data.dwFileSize),
                    "compressed": int(data.dwCompSize),
                    "flags": int(data.dwFileFlags),
                })
                if not LIB.SFileFindNextFile(find, byref(data)):
                    break
        finally:
            LIB.SFileFindClose(find)
        return out

    def names(self):
        return [e["name"] for e in self.entries()]

    def has(self, name):
        hf = HANDLE()
        if LIB.SFileOpenFileEx(self._h, _a(name), SFILE_OPEN_FROM_MPQ, byref(hf)):
            LIB.SFileCloseFile(hf)
            return True
        return False

    def read(self, name):
        hf = HANDLE()
        if not LIB.SFileOpenFileEx(self._h, _a(name), SFILE_OPEN_FROM_MPQ, byref(hf)):
            raise MPQError("open entry", name)
        try:
            high = DWORD(0)
            low = LIB.SFileGetFileSize(hf, byref(high))
            total = int(low) | (int(high.value) << 32)
            if total == 0:
                return b""
            buf = ctypes.create_string_buffer(total)
            got = DWORD(0)
            ok = LIB.SFileReadFile(hf, buf, DWORD(total), byref(got), None)
            if not ok and got.value != total:
                raise MPQError("read entry", name)
            return buf.raw[: got.value]
        finally:
            LIB.SFileCloseFile(hf)

    def add_file(self, src_path, archived_name=None, compress=True):
        name = archived_name or os.path.basename(src_path)
        flags = MPQ_FILE_REPLACEEXISTING | (MPQ_FILE_COMPRESS if compress else 0)
        if not LIB.SFileAddFileEx(self._h, _w(src_path), _a(name), flags,
                                  MPQ_COMPRESSION_ZLIB, MPQ_COMPRESSION_ZLIB):
            raise MPQError("add file", name)
        return name

    def add_bytes(self, archived_name, data, compress=True):
        os.makedirs(TMP_DIR, exist_ok=True)
        tmp = os.path.join(TMP_DIR, "_staged.bin")
        with open(tmp, "wb") as fh:
            fh.write(data)
        try:
            return self.add_file(tmp, archived_name, compress=compress)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    def remove(self, name):
        if not LIB.SFileRemoveFile(self._h, _a(name), SFILE_OPEN_FROM_MPQ):
            raise MPQError("remove entry", name)

    def compact(self):
        if not LIB.SFileCompactArchive(self._h, None, False):
            raise MPQError("compact archive", self.path)

    def flush(self):
        LIB.SFileFlushArchive(self._h)

    def close(self):
        if self._h:
            LIB.SFileCloseArchive(self._h)
            self._h = None


def _safe_join(base, entry_name):
    parts = [p for p in entry_name.replace("/", "\\").split("\\") if p not in ("", ".")]
    if not parts or ".." in parts:
        raise ValueError("unsafe entry name: " + entry_name)
    return os.path.join(base, *parts)


def cmd_list(args):
    with Archive.open(args.map) as arc:
        rows = arc.entries()
        print("entries:", len(rows))
        for e in rows:
            print("%10d %10d  %s" % (e["size"], e["compressed"], e["name"]))
        if not rows:
            print("(no listfile entries - empty archive or protected map with stripped (listfile))")


def cmd_extract(args):
    out = os.path.abspath(args.outdir)
    os.makedirs(out, exist_ok=True)
    with Archive.open(args.map) as arc:
        rows = arc.entries()
        for e in rows:
            target = _safe_join(out, e["name"])
            d = os.path.dirname(target)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(target, "wb") as fh:
                fh.write(arc.read(e["name"]))
    print("extracted", len(rows), "entries to", out)


def cmd_cat(args):
    with Archive.open(args.map) as arc:
        data = arc.read(args.name)
    if args.outfile:
        with open(args.outfile, "wb") as fh:
            fh.write(data)
        print("wrote", len(data), "bytes to", args.outfile)
    else:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()


def cmd_replace(args):
    with Archive.open(args.map, writable=True) as arc:
        arc.add_file(args.file, args.name)
        arc.flush()
    print("replaced", args.name, "<-", args.file)


def cmd_remove(args):
    with Archive.open(args.map, writable=True) as arc:
        arc.remove(args.name)
        arc.flush()
    print("removed", args.name)


def cmd_compact(args):
    with Archive.open(args.map, writable=True) as arc:
        arc.compact()
        arc.flush()
    print("compacted", args.map, os.path.getsize(args.map), "bytes")


def cmd_build(args):
    src = os.path.abspath(args.indir)
    pairs = []
    for root, dirs, files in os.walk(src):
        dirs.sort()
        for n in sorted(files):
            full = os.path.join(root, n)
            rel = os.path.relpath(full, src).replace("/", "\\")
            pairs.append((rel, full))
    arc = Archive.create(os.path.abspath(args.outmap), max_files=max(4096, len(pairs) * 4))
    try:
        added = 0
        for rel, full in pairs:
            if rel.lower() in ("(listfile)", "(attributes)", "(signature)"):
                continue
            arc.add_file(full, rel)
            added += 1
        arc.flush()
    finally:
        arc.close()
    print("built", args.outmap, "with", added, "files")


def cmd_info(args):
    with Archive.open(args.map) as arc:
        rows = arc.entries()
        total = sum(e["size"] for e in rows)
        comp = sum(e["compressed"] for e in rows)
        print("archive :", os.path.abspath(args.map))
        print("bytes   :", os.path.getsize(args.map))
        print("entries :", len(rows))
        print("payload :", total, "stored:", comp)
        for key in ("war3map.w3i", "war3map.j", "war3map.lua", "war3map.w3e",
                    "war3map.w3u", "war3map.w3t", "war3map.w3a", "war3map.wts",
                    "war3map.doo", "war3mapUnits.doo", "war3map.w3r", "war3map.w3c",
                    "(listfile)", "(attributes)"):
            print("  %-18s %s" % (key, "yes" if arc.has(key) else "-"))


def cmd_selftest(args):
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    payloads = {
        "war3map.j": b"function main takes nothing returns nothing\r\nendfunction\r\n",
        "war3map.w3i": bytes(range(256)) * 8,
        "big.bin": os.urandom(200000),
    }
    arc = Archive.create(out)
    try:
        for name, data in payloads.items():
            arc.add_bytes(name, data)
        arc.flush()
    finally:
        arc.close()

    arc = Archive.open(out, writable=True)
    try:
        names = sorted(n for n in arc.names() if not n.startswith("("))
        assert set(names) == set(payloads), names
        for name, data in payloads.items():
            assert arc.read(name) == data, name + " mismatch"
        arc.remove("big.bin")
        arc.flush()
    finally:
        arc.close()

    with Archive.open(out) as arc:
        names = sorted(n for n in arc.names() if not n.startswith("("))
        assert "big.bin" not in names, names
        assert arc.read("war3map.j") == payloads["war3map.j"]
    print("SELFTEST OK ->", out, "| entries:", names, "| bytes:", os.path.getsize(out))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="w3mpq", description="StormLib MPQ bridge for Warcraft III maps")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list");    p.add_argument("map")
    p = sub.add_parser("extract"); p.add_argument("map"); p.add_argument("outdir")
    p = sub.add_parser("cat");     p.add_argument("map"); p.add_argument("name"); p.add_argument("outfile", nargs="?")
    p = sub.add_parser("replace"); p.add_argument("map"); p.add_argument("name"); p.add_argument("file")
    p = sub.add_parser("remove");  p.add_argument("map"); p.add_argument("name")
    p = sub.add_parser("compact"); p.add_argument("map")
    p = sub.add_parser("build");   p.add_argument("indir"); p.add_argument("outmap")
    p = sub.add_parser("info");    p.add_argument("map")
    p = sub.add_parser("selftest"); p.add_argument("out", nargs="?", default=os.path.join(TMP_DIR, "_selftest.mpq"))

    args = ap.parse_args(argv)
    handlers = {
        "list": cmd_list, "extract": cmd_extract, "cat": cmd_cat,
        "replace": cmd_replace, "remove": cmd_remove, "compact": cmd_compact,
        "build": cmd_build, "info": cmd_info, "selftest": cmd_selftest,
    }
    handlers[args.cmd](args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
