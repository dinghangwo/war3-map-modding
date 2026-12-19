---
name: war3-map-modding
description: 魔兽争霸3 地图改造与制图工作法——认图、解包 w3x/MPQ、读改对象数据与触发器、写 JASS/vJass、导入模型图标音效、SLK/加密图处理、改后实测与联机排查。用户提到魔兽争霸3/war3/w3x/w3m/w3u/w3t/w3a/mdx/blp/YDWE/触发器/JASS/改图/地图制作时加载。
---

# 魔兽争霸 3 地图改造（war3-map-modding）

改图的活，先认图、再解包、后动刀；动刀前备份，动刀后实测。本技能是工作法，不含教程原文；细节以手头的文档、工具帮助和实测为准，别凭记忆编。

> 配套工具：若环境里有 MCP 地图工具（如 [wc3-mcp](https://github.com/BenqsXd/wc3-mcp)、[wc3-forge](https://github.com/StephenSHorton/wc3-forge)、[w3proj-studio](https://github.com/koneu/w3proj-studio)、[wc3ctl](https://github.com/GodMephisto/wc3ctl)），可用它们做打开、读取、校验、保存；本技能负责工作法与判据。没有 MCP 工具时，按下面的编辑器/命令行路径操作。注意：wc3-mcp 1.17.0 需要 Reforged 3.x 的 `.build.info`/CASC 游戏数据；在仅有 1.27a 的环境里只有 `map_open`/`info_get`/`map_file_read`/`strings_get`/`map_snapshot` 等地图文件层工具可用，`triggers_tree`/`objdata_*`/`placed_*`/`terrain_*`/`map_validate`/`map_save` 会报 `no_install`，`info_edit` 对 v25 w3i 为只读（实测见 README）。

## 自带命令行工具（1.27a 经典版）

仓库的 `tools/` 附带了可直接跑的 Python 工具（需 Python 3.9+ 与 x64 UNICODE 版 `StormLib.dll`，用 `STORMLIB_DLL` 环境变量指定）：

- `tools/w3legacy.py`：`info`（一眼看完 w3i/w3e/wts/脚本/对象表/放置单位数）、`validate`（结构校验）、`w3i-set`（改地图名/作者/说明）、`wts-list` / `wts-set`（文本串）、`w3o-list` / `w3o-get` / `w3o-set`（w3u/w3t/w3b/w3d/w3q/w3a/w3h 对象表）、`doo-list [--units|--doodads]`（放置单位与装饰物只读）、`cat` / `replace` / `extract`、`selftest`。
- `tools/w3mpq.py`：StormLib MPQ 桥（`list` / `extract` / `cat` / `replace` / `remove` / `compact` / `build` / `info` / `selftest`）。

先跑自检，再对**副本**用 `info` / `validate` 确认基线，改完务必进游戏或编辑器实测。完整的命令、支持范围与已知限制见 [references/legacy-toolkit.md](references/legacy-toolkit.md)。

## 资料库（自备，不随本仓库分发）

本仓库只发布工作方法，不打包第三方教程、电子书或镜像。若你本地已有资料库，可按这些类别查阅：

- 总入口 / 学习路线 README（主题速查与硬规则）
- 操作手册（从解包到出图的分步检查点）
- 教学摘录（按主题分目录的教学正文）
- 电子书与工具文档（触发器、JASS、模型/图标工具说明）
- 索引 / MANIFEST（逐项登记）

第三方资料受各自版权条款约束，请通过合法来源获取；没有资料库时，优先查对应工具或社区文档，并在回答里标明出处。

## 工作法（六步）

1. **认图**：看扩展名与内部结构。`w3x` / `w3m` 是 MPQ 包；内部常见文件有 `war3map.j`（脚本）、`war3map.w3u/w3t/w3b/w3a/w3d/w3q`（单位/物品/可破坏物/技能/装饰/升级对象数据）、`war3mapunits.doo`（放置单位）、`war3map.wpm`（路径）、`war3map.shd`（阴影）。地图名在 MPQ 头后的 `HM3W` 块，玩家数在其后 4 字节。
2. **解包**：优先用 MPQEditor / StormLib / mpqcli 等成熟工具；遇到加密图先判断是否为 JSR（`_sec` 结尾）或反 WE 加密（缺 wtg/w3c/w3s/w3r）。解到独立工作目录，原件保持只读。
3. **定位改动点**：先在 JASS 里搜关键词（技能 ID、单位 ID、文字串），确认逻辑在触发器还是对象表；对象表优先用 w3x2lni / YDWE 转成可读文本（slk+txt）比对。
4. **改**：对象数据改表（w3u/w3a 等）；逻辑改 JASS（改完编译回 `war3map.j`）；资源导入走 `war3mapImported\`，mdx 与其贴图放同目录、不改名。
5. **验**：进游戏实测（先单机再联机），尤其改过技能、光环、刷兵之后；检查帧率、掉线、报错、图标绿格子。
6. **登记**：把改动写进自己的改动台账（踩坑、验证计划）；出图保留版本（如 `_v2` 或日期后缀），素材按类别归档，并在自己的索引里登记。

## 硬规则

- **只增不改**：原件不动；同名不同内容另存新版本（如 `_v2`）。
- **不跑未知安装器**；工具优先从现成可信目录或官方渠道获取。
- **加密图只能从原图改**，别用世界编辑器直接打开已加密图再保存（会毁图）。
- **备份**：改前复制原图；改后保留上一版，直到实测通过。
- **数值口径**：角色等级（上限 100 等）不等于「升级」科技等级（食物档位按地图设定）；两栏分开记。
- **排泄**：点、单位组、特效、玩家组用完销毁；`Move` 两步会生成两个点；循环内不要 `Wait`。
- **联机**：`GetLocalPlayer` 只做本地表现；随机数、`Wait` 精度、循环内 `Wait` 都可能掉线。
- **MPQ 满**：先删赘余资源（多余模型/贴图/音效），再考虑外置模型库。
- **模型**：mdx 不改名换路径；贴图放同目录；blp↔tga 可用 BLPConv；3dsMax 导入用 `MDLImporter.mse`（Import MDL 不勾骨骼动画）。

## 速查

| 现象 | 先查 |
| --- | --- |
| 地图打不开 / 编辑器报错 | MPQ 头是否被改；是否 JSR / 反 WE 加密；是否 SLK 图（数据在 slk） |
| 技能改了没效果 | 是否 SLK 图（数据在 slk，w3a 被忽略）；冷却 / 耗蓝 / 需求科技；触发器是否另有逻辑 |
| 模型不显示 / 白模 | mdx 路径与贴图路径是否一致；贴图有没有导入 `war3mapImported\`；blp 格式对不对 |
| 图标绿格子 | 图标 blp 缺 alpha / 尺寸非 64 的倍数 / 未设 DISBTN |
| 联机掉线 | 本地玩家、`Wait` 精度、循环内 `Wait`、随机数、触发死循环 |
| MPQ 满了 | 删赘余资源；外置模型；优化器压缩 |
| 触发器改完不生效 | T 转 J 后是否编译；`udg_` 变量名是否正确；触发注册时机（InitTrig） |

## 常用 ID 与结构

- 单位 ID 示例：`hfoo` 步兵、`hpea` 农民、`ogru` 兽族步兵。**ID 一律以「物编→查看→使用原始数据」当场查到的为准，别背。**
- 触发器 J 结构：`function Trig_xxx_Actions takes nothing returns nothing ... endfunction` + `InitTrig_xxx` 里 `CreateTrigger/TriggerAddAction`。
- 函数前缀：`bj_*`（Blizzard.j 封装，常用）、`cj_*`（common.j 原生）、`udg_*`（GUI 全局变量）。
- SLK 对象数据：`UnitData/UnitBalance/UnitWeapons/AbilityData/UpgradeData/ItemData/DestructableData/UnitAbilities/CliffTypes/Doodads` 等；字段以实际 slk 文件和手头文本教程为准。

## 学习路线（系统性学习时走）

认图解包（半天）→ WE / 触发器（1–2 天）→ JASS / Lua（2–3 天）→ 模型 / 图标 / 音效（2–3 天）→ 优化 / 加密 / 联机 / 出图（1–2 天）。每段的必读 / 选读以自己资料库里的攻略为准。

## 回答与交付口径

- 讲事实要标来源：文档 / 帖子写文件名或链接；本机实测标「【实测】」；没核过的写「没核过」。
- 给步骤要可执行：工具名 + 菜单路径或命令 + 产物路径 + 怎么验证。
- 别把教程里的旧截图当现状；不确定就回原始文档或权威资料查证。
