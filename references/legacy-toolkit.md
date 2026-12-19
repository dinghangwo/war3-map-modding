# 1.27a 经典版工具箱（w3legacy / w3mpq）

本仓库自带两个 Python 工具，直接读写经典版（1.27a）地图 MPQ 内的二进制格式，补上 wc3-mcp 在 1.27a 上「只有文件层、不能改数据」的缺口。两者都是零依赖方案，只需 Python 3.9+ 和一份 x64 UNICODE 版 `StormLib.dll`。

已验证环境：Windows 11、Warcraft III 1.27a（无 `.build.info`）、`war3map.w3i` v25（editor 6052）。实测日期 2026-12-20。

## 依赖：StormLib.dll

`w3mpq.py` 是 StormLib 的 ctypes 封装，自身不带二进制。查找顺序（`_find_stormlib()`）：

1. 环境变量 `STORMLIB_DLL`
2. `tools/StormLib.dll`
3. `tools/lib/StormLib.dll`
4. `lib/StormLib.dll`
5. `StormLib.dll`（仓库根）
6. `C:\StormLib.dll`

找不到会直接退出：`StormLib not found: ...`。常见来源是地图工具的 `bin/` 目录（如 YDWE、w3x2lni、本地 stash）。本机实测用的一份 569,856 字节 `StormLib.dll` 可用；不同年份/架构的 DLL 未必兼容，报 `[WinError 193]` 或符号缺失就换一份 x64 UNICODE 构建。

```powershell
$env:STORMLIB_DLL = "D:\path\to\StormLib.dll"   # 或用 -- 具体路径 -- 见下
python tools\w3legacy.py selftest
```

## 快速开始

```powershell
# 0) 自检：合成一张地图跑通 w3i / wts / w3u / war3mapUnits.doo 往返，不需要游戏
python tools\w3legacy.py selftest

# 1) 认图：一次看全 w3i / w3e / wts / 脚本 / 对象表 / 放置单位数
python tools\w3legacy.py info  mycopy.w3x

# 2) 结构校验（exit 1 表示有 error；warn 列出仍需注意的项）
python tools\w3legacy.py validate  mycopy.w3x

# 3) 列出放置的单位/装饰物（War3 1.27a / TFT v8、subversion 11）
python tools\w3legacy.py doo-list mycopy.w3x                 # 两者都列
python tools\w3legacy.py doo-list mycopy.w3x --units         # 只列 war3mapUnits.doo
python tools\w3legacy.py doo-list mycopy.w3x --doodads       # 只列 war3map.doo

# 4) 改地图名/作者/说明/玩家数（只动 w3i 头里的四个字段；wts 引用不自动重建）
python tools\w3legacy.py w3i-set  mycopy.w3x --name "新地图名" --desc "新说明"

# 5) 文本串表（wts）读写
python tools\w3legacy.py wts-list mycopy.w3x
python tools\w3legacy.py wts-set  mycopy.w3x --id 2 --text "新文本"

# 6) 对象表（w3u/w3t/w3b/w3d/w3q/w3a/w3h，TFT 版本 2）查看与改字段
python tools\w3legacy.py w3o-list mycopy.w3x war3map.w3u
python tools\w3legacy.py w3o-get  mycopy.w3x war3map.w3u h000
python tools\w3legacy.py w3o-set  mycopy.w3x war3map.w3u h000 uhpm 500

# 7) MPQ 层：列出 / 取出 / 替换（请只对副本操作）
python tools\w3legacy.py cat     mycopy.w3x war3map.w3i out\war3map.w3i
python tools\w3legacy.py replace mycopy.w3x war3map.w3i out\war3map.w3i
python tools\w3legacy.py extract mycopy.w3x out\_unpacked
python tools\w3mpq.py list     mycopy.w3x
python tools\w3mpq.py info     mycopy.w3x
python tools\w3mpq.py selftest
```

完整命令列表：`python tools\w3legacy.py -h`（每个子命令都有各自的 `-h`）。

## 支持范围（实测）

| 文件 | 能力 | 备注 |
| --- | --- | --- |
| `war3map.w3i` | 读 + 改 name / author / desc / players | 解析 v25（经典 1.27a）。只保证 v25 往返；wc3-mcp 的 `info_edit` 只认 v31/v33/v39，v25 会报 `unsupported_version` |
| `war3map.wts` | 读 + 改（按 id 或按原文，`--all` 全量替换） | UTF-8 / GBK 自动解码 |
| `war3map.w3u` `w3t` `w3b` `w3d` `w3q` `w3a` `w3h` | 解析 + 重建，列/查/改字段 | TFT 对象数据版本 2（custom + original）。**SLK 图**（数据在 `UnitData.slk` 等）不在这个工具的处理范围 |
| `war3mapUnits.doo` | **只读**：逐单位解析 | TFT v8 / subversion 11，每单位最小 111 字节；实测样本 127/127 字节完整消费。字段：id、variation、坐标/朝向/缩放、flags、player、unit_flags、health、mana、item_table、item_sets（掉落组）、gold、acquire、hero_level、str/agi/int、inventory、modified abilities、is_random（3 种随机载荷）、custom_color、waygate、creation number。布局依据 HiveWE wiki 的 war3mapUnits.doo 页 |
| `war3map.doo` | **只读**：装饰物 + 掉落 + 特殊项 | |
| `war3map.w3e` | 只读文件头（尺寸、tileset、tile 字节数） | 地形编辑不在本工具范围 |
| `war3map.j` / `war3map.lua` | 只统计字节/行/函数 | JASS 修改与编译请走编辑器 / JassHelper / pjass |
| `war3map.wtg` / `war3map.wct` | 只报存在与大小，不解析触发器树 | 触发器改动用 WE 或 T 转 J 后改 JASS |

## 已知限制

- **只写「做过的格式」**：`war3mapUnits.doo` 目前没有写回接口（只读）；点单位/改单位坐标、血量等请用编辑器或等后续版本。
- **地图是 MPQ 包，写入由 StormLib 完成**；不要对原件操作。先复制 `foo.w3x` 到独立工作目录再改，改完在游戏/编辑器里打开副本验证。
- **改 `war3map.w3i` 的字符串字段不会自动改 `war3map.wts` 里的引用**；说明文字若原本走 wts，要么同步改 wts，要么改完在编辑器里确认。
- 工具保留文件里其他非文本资源原样；资源完整性仍以游戏加载结果为准。
- `war3mpq.py` 的 `build` 会把目录打成 MPQ，不保证和原图一样的 property 列表；优先用 `replace` 做原位替换。

## 自测覆盖

`python tools\w3legacy.py selftest` 会生成 `tmp_selftest\selftest.w3x` 并断言：

- `w3i` v25 读写：改名前后的 name/desc、玩家槽位名都保持；
- `wts` 往返；
- `w3u` 对象表读、改、写回；
- 合成 `war3mapUnits.doo`（1 个 `sloc` 单位、127 字节）解析正确；
- MPQ 写入 / 重新打开 / 读取一致。

`python tools\w3mpq.py selftest` 单独测 MPQ 层（创建、读取、替换、删除、压缩）。

## 实测输出样例（1.27a 测试副本，2026-12-20）

```text
mpq       : 17 entries
w3i       : v25 (map v2, editor 6052)
name      : 只是另外一张魔兽争霸的地图
author    : 未知
desc      : 没有说明
players   : 任何 | player slots: 1 | forces: 1
map size  : 468x468 tiles, tileset A, flags 0xDC14
w3e       : 481x481 tiles, tileset A, 8 ground / 2 cliff tilesets
script    : war3map.j, 5495 bytes, 145 lines, 18 functions (endfunction 18)
wts       : 2 strings
objects   : none
placed    : units=1 doodads=0

validate: OK (0 errors, 0 warnings)

== war3mapUnits.doo : 1 units (v8/11, 127/127 bytes parsed) ==
  sloc pos=(15360.0, -19072.0, 0.0) facing=270.0° player=0 hp=0 mana=0 lvl=0 items=0 abils=0 rand=0
```
