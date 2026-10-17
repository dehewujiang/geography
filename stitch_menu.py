# -*- coding: utf-8 -*-
# DaVinci 菜单拼片（放 Fusion/Scripts/Utility 里，工作区→脚本→点它）
# 把 test_11_5s/fly/ 60 帧拼成小片，全程弹字报进度
import sys
import time

FRAMES = r"D:\00_Project\geography\test_11_5s\fly"
OUTDIR = r"D:\00_Project\geography\test_11_5s"

resolve = None
try:
    resolve = resolve  # 控制台里一般直接有
except NameError:
    pass
if resolve is None:
    try:
        resolve = bmd.scriptapp("Resolve")  # 菜单里一般直接有 bmd
    except NameError:
        pass
if resolve is None:
    sys.path.insert(0, r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Examples")
    sys.path.insert(0, r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules")
    from python_get_resolve import GetResolve
    resolve = GetResolve()
if resolve is None:
    print("没连上，先停")
    raise SystemExit(7)

pm = resolve.GetProjectManager()
name = "geo_fly_test"
project = pm.CreateProject(name) or pm.LoadProject(name) or pm.GetCurrentProject()
if not project:
    print("工程建不开，先停")
    raise SystemExit(8)

project.SetSetting("timelineFrameRate", "24")
project.SetSetting("timelineResolutionWidth", "540")
project.SetSetting("timelineResolutionHeight", "960")
mp = project.GetMediaPool()
clips = resolve.GetMediaStorage().AddItemListToMediaPool(FRAMES)
print("[拼片] 入库：%d 段" % (len(clips) if clips else 0))
if not clips:
    raise SystemExit(9)
clips = sorted(clips, key=lambda c: c.GetClipProperty("File Name"))
tl = mp.CreateEmptyTimeline("fly1")
for clip in clips:
    mp.AppendToTimeline(clip)
project.SetCurrentTimeline(tl)
project.SetRenderSettings({
    "SelectAllFrames": True,
    "TargetDir": OUTDIR,
    "CustomName": "fly_diaoyu_resolve",
    "ExportVideo": True,
    "ExportAudio": False,
    "FormatWidth": 540,
    "FormatHeight": 960,
})
job = project.AddRenderJob()
print("[拼片] 下单：" + str(job))
project.StartRendering(job)
n = 0
while project.IsRenderingInProgress():
    time.sleep(5)
    n += 5
    if n > 1800:
        print("渲超时，先停（工程留着）")
        raise SystemExit(10)
print("[拼片] 出来了，看 " + OUTDIR + " 下面 fly_diaoyu_resolve.*")
