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
