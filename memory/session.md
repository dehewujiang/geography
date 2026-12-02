# 最近一次工作记录

## 交接
- 上次做到：目标机=本机跑通 preflight+benchmark（Blender 5.2.2/EEVEE/RTX 2050；草稿 300 帧 96.8s）；01 开场拆 `01a_静止`+`01b_俯冲` 并导出；重写 `分集/01_开场/分镜.md`；新增 `video-review` skill。
- 下一步：审 01 节拍/镜头单（10 拍/12 镜/240s）；补“开场示意图层”坐标；01 事实卡补 F-##；GES 试跑 B（07）未做。
- 悬着：01a/01b 待用户最终验收；旧 `视频制作/01_开场.esp` 已废弃未删；`视频制作/CLAUDE.md` 同步 12 组待核；本机缺独立 ffmpeg/ffprobe；旧版 03 删除仍等一句话。

## 会话 2026-12-02（目标机基准 + GES 01 拆段 + 分镜重写 + 验片 skill）
### 做了什么
- 目标机确认=本机；Blender 5.2.2 在 `D:\blender\blender-5.2.2-windows-x64\blender.exe`，引擎 `BLENDER_EEVEE`；preflight 出 `evidence/trackA_preflight.json`。
- 修 `引擎/benchmark.ps1`：UTF-8 BOM（PowerShell 5.1 中文路径乱码）+ `ErrorActionPreference=Continue` + Tee 后 `Out-Host`（不再把 Blender 警告塞进结果数组）；重跑出干净的 `evidence/render_benchmark.json`（4 阶段全 exit 0）。
- 基准数字：草稿 300 帧 96.8s（0.32s/帧）；正式 10 帧 14.3s（渲染约 0.8s/帧，外推全片 4~5 分钟）。
- GES 01 按用户拍板拆段：`01a_开场静止`（1.5s、北朝上、真静止）+ `01b_开场俯冲`（6.5s、6° 小俯角、末端分兵点居中）；`generate`+`generate-kml`+`verify` PASS（13 片段）。
- 用户导出到 `样片/`；抽帧确认：01a 真静止、01b 结尾分兵点居中；遗留：01b 开头两个长标签重叠、硬切方向跳变、结尾无停留。
- 对照 `分集/01_开场/文案.md` 发现根本问题：8 秒动画交代不清 420 字/约 2 分钟文案（缺东边已占区、2,200km 尺度、北上路线、迭山、三条老路、大理奇路）。
- 重写 `分集/01_开场/分镜.md`：节拍表 10 拍 + 镜头单 12 镜（合计 240s；口播约 110s，其余为地图停顿），并列出资产缺口与旧版差异。
- 新增 `.claude/skills/video-review/SKILL.md`（AI 验片：读五张纸→抽帧→四查→判层→复验），挂到 `video-pipeline` 第 4 步。

### 用户状态
- 已确认：目标机=本机；01 开场拆两段；俯冲加 5°~8° 小俯角；先做 skill。
- 待用户：审 01 节拍表/镜头单（240s 还是 120s）；01a/01b 最终验收；旧 01 文件是否删；GES 试跑 B 时间。

### 给下一个 AI
- 验片先读 `分集/XX/` 五张纸，按文案节拍对画面；不要只看画面好不好看。
- GES 的 pan 在路点上取“下一段航向”，静态 hold 会被带走；定场要拆段或显式航向。
- 01a/01b 只是 B-roll；整集按新分镜补示意图层/Blender 3D；母版不动。
- 相关：`evidence/render_benchmark.json` / `分集/01_开场/分镜.md` / `.claude/skills/video-review/SKILL.md` / `memory/decisions.md` ADR-017/018
