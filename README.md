# war3-map-modding

魔兽争霸 3 地图改造与制图的 **Agent Skill**（工作法）。给正在改 `.w3x` / `.w3m` 地图、读改对象数据与触发器、写 JASS / vJass、导入模型图标音效、处理 SLK / 加密图、做改后实测与联机排查的 AI Agent 用。

本仓库只包含工作方法与判据（认图 → 解包 → 定位 → 改 → 验 → 登记＋硬规则＋速查表），**不含任何第三方教程原文、电子书或论坛镜像**。

## 安装

把整个目录放进你的 Agent 的技能目录即可（目录名保持 `war3-map-modding`）：

```text
<skills-dir>/war3-map-modding/SKILL.md
```

常见位置：

- **DeepSeek Harness**：技能根目录（默认 `~/.agents/skills/`，或你的 profile 配置的 skillRoot）
- **Claude Code**：`~/.claude/skills/` 或项目内 `.claude/skills/`
- 其它支持 `SKILL.md` + YAML frontmatter 的 Agent：放进它扫描技能的目录

装好后，提到 `魔兽争霸3` / `war3` / `w3x` / `w3m` / `JASS` / `YDWE` / `触发器` / `改图` 等关键词即可触发。

## 使用方式

它定位为**方法论层**：先判断问题类型（认图、解包、改表、改触发器、资源导入、联机排查），再按六步法推进，并遵守硬规则（只增不改、改前备份、改后实测、加密图从原图改等）。

如果环境里装了 MCP 地图工具，可以和技能配合使用：

- [BenqsXd/wc3-mcp](https://github.com/BenqsXd/wc3-mcp) — 操作世界编辑器与构建地图的 MCP server
- [StephenSHorton/wc3-forge](https://github.com/StephenSHorton/wc3-forge) — 内嵌 MCP 的 War3 地图编辑器
- [Chris1314520/War-III-map-MCP](https://github.com/Chris1314520/War-III-map-MCP) — 含多份地图工程 skill 的 MCP 项目
- [koneu/w3proj-studio](https://github.com/koneu/w3proj-studio) — Git 友好的地图工程编辑器
- [GodMephisto/wc3ctl](https://github.com/GodMephisto/wc3ctl) — 字节保真的地图工具/MCP

### 版本兼容性实测（2026-12-20，wc3-mcp 1.17.0）

- 环境：Windows 11，仅有 **Warcraft III 1.27a**（安装目录无 `.build.info`，数据为 MPQ 而非 CASC），测试地图为 1.27a/YDWE 图（`war3map.w3i` 版本 25，`editor_version 6052`），全程只操作副本。
- **能用**（地图文件层）：`map_open` / `map_status` / `info_get`（中文 UTF-8 正常）/ `map_file_read` / `strings_get` / `imports_edit`（列出）/ `map_snapshot create` / `elements_list(region)` / `map_close`。
- **不能用**（需游戏数据 Catalog）：`triggers_tree`、`objdata_list`、`placed_list`、`terrain_get`、`map_validate`、`data_search`、`terrain_render`、`map_save` 都报 `no_install`，即便 `WC3MCP_INSTALL` 指向真实存在的 1.27a 目录；源码 `server.py:_catalog()` 检查 `root/.build.info`，1.27a 没有该文件。`info_edit` 对 v25 的 `war3map.w3i` 报 `unsupported_version`（只写 v31/v33/v39）。
- 在 DeepSeek Harness 里可通过 `@deepseek-ai/dsh-mcp-client`（stdio，命令 `wc3-mcp`）接入，76 个工具能正常注册。
- 已向作者反馈：
  - 兼容性 issue：<https://github.com/BenqsXd/wc3-mcp/issues/5>
  - 原对接 issue 下的实测评论：<https://github.com/BenqsXd/wc3-mcp/issues/4#issuecomment-7872231914>
- 结论：1.27a 用户目前只能把 wc3-mcp 当「只读查看器 + 快照」用；要改对象/触发器/地形或保存，需要 Reforged 3.x 的游戏数据，或改用其它工具 + 编辑器。

## 目录

```text
war3-map-modding/
├─ SKILL.md              # 技能正文（给 Agent 读）
├─ README.md             # 本文件
├─ LICENSE               # MIT
├─ CONTRIBUTING.md       # 贡献方式
└─ .github/ISSUE_TEMPLATE/  # 问题反馈模板
```

## 贡献

欢迎提 issue 或 PR 补充 / 纠正工作法里的条目。详细规则见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## License

[MIT](LICENSE)
