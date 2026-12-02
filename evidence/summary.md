# 摘要

- 改了什么：目标机基准跑通（`evidence/trackA_preflight.json`、`evidence/render_benchmark.json`）；修 `引擎/benchmark.ps1`（UTF-8 BOM + 错误处理）；`make_video_assets.py` 把 01 拆成 `01a_开场静止`+`01b_开场俯冲`；重写 `分集/01_开场/分镜.md`（10 拍/12 镜/240s）；新增 `.claude/skills/video-review/`。
- 怎么验：`python make_video_assets.py verify`（13 片段 PASS）；benchmark 4 阶段 exit 0；用户 GES 导出 01a/01b 并抽帧检查；分镜只写要求，未渲染整集。
- 结论：基准与素材生成通过；01a/01b 待用户最终验收；整集按新分镜补示意图层/Blender 3D。

## 验收单

- [ ] 1. 目标机 `preflight` 输出 `evidence/trackA_preflight.json`：Blender 5.2.2、`BLENDER_EEVEE`、RTX 2050 可见。
- [ ] 2. `evidence/render_benchmark.json` 四阶段全 exit 0：草稿 300 帧 ≤10 分钟；正式 10 帧记录在案。
- [ ] 3. `python make_video_assets.py verify` 退出码 0，13 个片段位置/方位/俯仰/时间轴一致。
- [ ] 4. GES 导出 `01a_开场静止`（1.5s 真静止、北朝上）与 `01b_开场俯冲`（6.5s、结尾分兵点居中）。
- [ ] 5. [反例] 用旧 `视频制作/01_开场.esp` 导入，应能看出与 01a/01b 不一致（旧版已废弃）；或用不存在的 clip 生成应报错。

相关：`evidence/render_benchmark.json` / `分集/01_开场/分镜.md` / `.claude/skills/video-review/SKILL.md`
