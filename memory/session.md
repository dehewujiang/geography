# 最近一次工作记录

## 交接
- 上次做到：社区项目全量对比 + 分层计划已批；4 份系统文档、草稿配置、渲染基准脚本已落；`test_shotlib` 8/8 过；分集复制对已同步。
- 下一步：目标机跑 `preflight` + `引擎\benchmark.ps1`，回传 `evidence\render_benchmark.json`；再按已批计划做 GES 两个 1 天试跑（建立镜头/单条路线）。
- 悬着：目标机 Blender/ffmpeg 未验；GES 需用户登录并保持标签页；baocut 已于 ADR-012 退场，只有用户点名才复测；原版 03 删除仍等一句话。

## 会话 2026-12-02（社区项目分层 + 系统文档）
### 做了什么
- 全量对比 JimLiu 仓库、BlenderGIS、blender-mcp、GES 生态；结论：核心研究 + Blender 不换，社区项目只做参考接口/边缘适配器（ADR-016）。
- 新增 `引擎/风格卡.md`、`引擎/风格圣经.md`、`输出/11_终章_竖屏测试/反馈.md`；`分集/CLAUDE.md` 增“一集合同”（已同步 `分集/AGENTS.md`）。
- 新增 `引擎/shot_11_draft.json`（4 采样/256 网格）与 `引擎/benchmark.ps1`（草稿 1 帧/正式 1 帧/正式 10 帧/草稿 300 帧）；`引擎/README.md` 增“渲染基准”。
- 验证：`python 引擎/test_shotlib.py` 8/8 通过；草稿 JSON 与正式仅差 `samples`/`subdiv`（外加 `_note`）；`benchmark.ps1` 语法通过。
### 用户状态
- 已确认：最终产品=系统；优势=选题考据；节奏=及格线+双周；GES 两个 1 天都试（建立镜头/单条路线）；可登录并保持标签页。
- 待用户：目标机跑 preflight+benchmark；给 GES 试跑时间；是否试 BlenderGIS/baocut（baocut 需先推翻 ADR-012 才复测）。
### 给下一个 AI
- 先读交接 + TODO；不要直接装社区工具；核心层不动，边缘层走适配器。
- 渲染先分草稿/正式两档；测试只渲 3 帧，不整片重来。
- GES 无官方 API/无头；必须人在场；保留 Google Earth 署名 + `ImagerySources`。
- 相关：`引擎/README.md` / `引擎/风格卡.md` / `引擎/风格圣经.md` / `输出/11_终章_竖屏测试/反馈.md` / `memory/decisions.md` ADR-016
