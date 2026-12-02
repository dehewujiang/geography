# 引擎 — Blender 竖屏试片（第一关）

目标：用 `blender -b -P` 后台脚本，把 11 终章 0~11 秒剪成 10 秒、1080×1920 的竖屏片，验证“相机→地形→路线→渲染→封装”整条链路。

- 参数唯一来源仍是根目录 `make_video_assets.py` 的 `CLIPS` 表；`shot_11.json` 由 `工具箱/导出镜头参数.py` 只读导出。
- 本目录不碰母版 KML、`视频制作/` 下 GES 成品、社交账号。
- 第一版用**合成地形**；合成版只作技术证据，不对外。真 DEM 版需用户批准下载后另跑。

## 文件

| 文件 | 作用 |
|---|---|
| `preflight.ps1` | 目标机体检：Blender 版本/引擎、GPU、ffmpeg、磁盘、字体、QGIS |
| `shot_11.json` | 镜头参数（由导出器生成，不手改） |
| `shotlib.py` | 纯几何/时间函数（与 `make_video_assets.py` 逐值一致） |
| `test_shotlib.py` | 一致性测试：`python 引擎/test_shotlib.py` |
| `build_scene.py` | Blender 场景构建 + 渲染 |
| `verify_slice.py` | 用 ffprobe 校验 1080×1920 / 30fps / 10s / 300 帧 |
| `render_slice.ps1` | 目标机一键渲染封装 |

## 第一次跑（目标机）

在项目根目录执行：

```powershell
powershell -ExecutionPolicy Bypass -File 引擎\preflight.ps1
python 工具箱\导出镜头参数.py --out 引擎\shot_11.json
```

把 `evidence\trackA_preflight.json` 和 `引擎\shot_11.json` 发回。确认 Blender 版本、引擎 ID（`BLENDER_EEVEE_NEXT` / `BLENDER_EEVEE`）和 ffmpeg 是否可用。

## 三帧预演

```powershell
powershell -ExecutionPolicy Bypass -File 引擎\render_slice.ps1 `
  -Blender "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe" `
  -Out "D:\数字资产\粮库_军事密码\渲染产物\蒙古大迂回\11_终章_试片" `
  -Frames "1,150,300" -Scale 0.5
```

先看 `preview_0001.png`、`preview_0150.png`、`preview_0300.png`：
- 镜头朝向对不对（反了就改 `build_scene.py` 里 `rotation_euler` 的 `-heading` 符号）；
- 路线是否贴地、钓鱼城标记是否可见；
- 结尾拉起是否“松开”。

三帧不对，先别全量渲染。

## 全量渲染

```powershell
powershell -ExecutionPolicy Bypass -File 引擎\render_slice.ps1 `
  -Blender "C:\...\blender.exe" `
  -Out "D:\数字资产\粮库_军事密码\渲染产物\蒙古大迂回\11_终章_试片" `
  -Frames "" -Render -Scale 1.0
```

先跑 30 帧测速；推算 300 帧超过 4 小时就停，写 `evidence\停止说明.md`。

拼片与校验：

```powershell
ffmpeg -y -framerate 30 -i "D:\...\11_终章_试片\frames\frame_%04d.png" `
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -movflags +faststart `
  "D:\...\11_终章_试片\11_终章_10s.mp4"
python 引擎\verify_slice.py --video "D:\...\11_终章_10s.mp4" --json-out "evidence\trackA_ffprobe.json"
```

## 真 DEM（等用户批准）

1. 用户点头后，先跑 `fetch_dem.py` 计划模式看范围/体积，确认后才 `--fetch`。
2. 用 QGIS 把 DEM 裁到路线范围，导出 16-bit PNG 高度图（单波段、未压缩优先）。
3. 在 `shot_11.json` 的 `dem.min_m` / `dem.max_m` 填入该区域最低/最高海拔（米）。
4. 跑 `-Stage dem -Heightmap "…\dem_16bit.png"`。
5. 若地形上下颠倒，在 QGIS 里翻转 Y 后重导；若 3 次导入失败，回退合成版并记录。

注意：当前 DEM 映射假设高度图覆盖“以路线中心为中心、`terrain_extent()` 算出的方形范围”；QGIS 裁剪时请按同一范围裁，否则地形和路线会错位。

## 已知限制

- 合成地形不是真实地貌，只验证管线；观感判断要等真 DEM 版。
- 中文字体没有进 Blender；地名/字幕在后期 ASS 叠加。
- ADR-014 的 16-bit EXR / 2 倍超采样本阶段不做；全量渲染用 8-bit PNG 草稿规格。
- 本机无 Blender/DaVinci；所有 Blender 命令在目标机执行，日志回传。

## 文件输出位置

- 序列帧：`D:\数字资产\粮库_军事密码\渲染产物\蒙古大迂回\11_终章_试片\`（同步盘外）。
- 证据：`evidence\trackA_preflight.json`、`evidence\trackA_render.log`、`evidence\trackA_ffprobe.json`、三帧静帧、`evidence\用户验收.md`。
