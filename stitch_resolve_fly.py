# -*- coding: utf-8 -*-
r"""
stitch_resolve_fly.py — DaVinci 拼 60 帧（首跑 step4 首单预演）
[INPUT]: test_11_5s/fly/frame_0001~0060.png（540×960 序列帧）
[OUTPUT]: test_11_5s/fly_diaoyu_resolve.*（达芬奇 Deliver 出来的小片；格式看当前预设，mov/mp4 均可，能播就行）
[POS]: 项目根目录试渲脚本；后期 DaVinci 路线的第一单——通了以后出厂都走这里
[PROTOCOL]: 只读帧、新建独立工程（geo_fly_test_日期），不动用户现有工程；渲染完报路径，不自动删帧
用法（Resolve 先开着）：
    set RESOLVE_SCRIPT_LIB=D:\ZZ_Davic\fusionscript.dll
    set PYTHONPATH=%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules;...Examples
    python stitch_resolve_fly.py
"""
import os
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(BASE, "test_11_5s", "fly")
OUTDIR = os.path.join(BASE, "test_11_5s")

SDK_EX = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Examples"
SDK_MOD = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules"
for p in (SDK_EX, SDK_MOD):
    if p not in sys.path:
        sys.path.insert(0, p)

from python_get_resolve import GetResolve  # noqa: E402

resolve = GetResolve()
if not resolve:
    print("没连上 Resolve（先把达芬奇打开）")
    sys.exit(7)

pm = resolve.GetProjectManager()
name = "geo_fly_test"
project = pm.CreateProject(name)
if not project:
    project = pm.LoadProject(name)
if not project:
    project = pm.GetCurrentProject()
if not project:
    print("工程建不开也载不上，先停")
    sys.exit(8)

project.SetSetting("timelineFrameRate", "24")
project.SetSetting("timelineResolutionWidth", "540")
project.SetSetting("timelineResolutionHeight", "960")

mp = project.GetMediaPool()
clips = resolve.GetMediaStorage().AddItemListToMediaPool(FRAMES)
print("[拼片] 入库：%d 段" % (len(clips) if clips else 0))
if not clips:
    print("帧没进去，先停")
    sys.exit(9)
clips = sorted(clips, key=lambda c: c.GetClipProperty("File Name"))
timeline = mp.CreateEmptyTimeline("fly1")
for clip in clips:
    mp.AppendToTimeline(clip)
project.SetCurrentTimeline(timeline)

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
print("[拼片] 下单：%s" % job)
project.StartRendering(job)
waited = 0
while project.IsRenderingInProgress():
    time.sleep(5)
    waited += 5
    if waited % 60 == 0:
        print("[拼片] 还在渲…%d 秒" % waited)
    if waited > 1800:
        print("渲超时，先停（工程留在达芬奇里）")
        sys.exit(10)
print("[拼片] 出来了，看 %s 下面 fly_diaoyu_resolve.*"
      % OUTDIR)
