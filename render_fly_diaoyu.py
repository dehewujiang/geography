# -*- coding: utf-8 -*-
r"""
render_fly_diaoyu.py — 钓鱼城飞一段（Blender 后台，60 帧竖屏小片）
[INPUT]: 系统临时区 diaoyu_dem_u16.png（灰度 0~65535 对应 170~950 米）+ 母版钓鱼城坐标
[OUTPUT]: test_11_5s/fly/frame_0001~0060.png（540×960 序列帧；拼片等 DaVinci 那步，不另装家伙）
[POS]: 项目根目录试渲脚本；render_diaoyu_test.py 的下一棒——静帧通了，试运镜稳不稳
[PROTOCOL]: 真实比例；相对高度（整体下沉170米，形状照真）；太阳傍晚斜射；相机全程盯标记点
用法：
    "/d/blender/blender-5.2.2-windows-x64/blender.exe" --background --python render_fly_diaoyu.py
"""
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DEM = r"C:\Users\24812\AppData\Local\Temp\diaoyu_dem_u16.png"
OUT = os.path.join(BASE, "test_11_5s", "fly")

W, S = 106.1, 29.7
LON_SPAN, LAT_SPAN = 0.5, 0.5
DEM_BASE, DEM_RANGE = 170.0, 780.0
# 地板线（纸上公式，数来自备料 gdalinfo 实测：裁剪块最高 945 米）
# 高度地板 = 沿线最高点 + 30 公里；巡航取 max(8万, 地板)；起点 = 巡航×1.5；安全下限 3万米
CROP_MAX = 945.0
FLOOR = CROP_MAX + 30000.0
CRUISE = max(80000.0, FLOOR)
DIVE_START = CRUISE * 1.5
HARD_MIN = 30000.0
DIAOYU = (106.36, 29.96)
FRAMES = 60

try:
    import bpy
except ImportError:
    print("须在 blender --background --python 下跑")
    sys.exit(9)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)


def flat_mat(name, color, emission=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new(type="ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 1.0
    if emission > 0.0:
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = emission
    return m


XW = LON_SPAN * 96500.0
YW = LAT_SPAN * 111000.0
bpy.ops.mesh.primitive_grid_add(x_subdivisions=400, y_subdivisions=400,
                                size=max(XW, YW))
ground = bpy.context.active_object
ground.name = "diaoyu_ground"
ground.scale.x = XW / max(XW, YW)
bpy.ops.object.transform_apply(scale=True)

img = bpy.data.images.load(DEM)
img.colorspace_settings.name = "Non-Color"
tex = bpy.data.textures.new("dem_h", type="IMAGE")
tex.image = img
mod = ground.modifiers.new("dem", type="DISPLACE")
mod.texture = tex
mod.texture_coords = "UV"
mod.strength = DEM_RANGE
mod.mid_level = 0.0
bpy.ops.object.modifier_apply(modifier=mod.name)
ground.data.materials.append(flat_mat("clay", (0.55, 0.52, 0.48, 1.0)))

mx = (DIAOYU[0] - W) / LON_SPAN * XW - XW / 2.0
my = (DIAOYU[1] - S) / LAT_SPAN * YW - YW / 2.0
mz = (479.0 - DEM_BASE)
bpy.ops.mesh.primitive_uv_sphere_add(radius=2500.0, location=(mx, my, mz + 6000.0))
mark = bpy.context.active_object
mark.data.materials.append(flat_mat("markred", (0.9, 0.08, 0.05, 1.0), emission=2.0))

bpy.ops.object.light_add(type="SUN", location=(0, 0, 50000))
sun = bpy.context.active_object
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(50.0), 0.0, math.radians(60.0))

# 盯梢点（镜头全程盯着它）
bpy.ops.object.empty_add(location=(mx, my, mz))
focus = bpy.context.active_object
focus.name = "diaoyu_focus"

# 相机：南边高空 → 目标上空，盯着飞
bpy.ops.object.camera_add()
cam = bpy.context.active_object
cam.name = "fly_cam"
cam.data.lens = 35.0
cam.data.clip_start = 100.0
cam.data.clip_end = 500000.0
trk = cam.constraints.new(type="TRACK_TO")
trk.target = focus
trk.track_axis = "TRACK_NEGATIVE_Z"
trk.up_axis = "UP_Y"

# 钥匙帧高度全按纸算，渲前断言：任一低于 max(地板, 3万) 就报错不渲
p0 = (mx - 5000.0, my - 42000.0, DIVE_START)
p1 = (mx + 3000.0, my - 14000.0, CRUISE)
_gate = min(p0[2], p1[2])
_need = max(FLOOR, HARD_MIN)
if _gate < _need:
    print("地板线没过：最低钥匙帧 %.0f 米，要 ≥%.0f 米（地板 %.0f/下限 %.0f），不渲" % (
        _gate, _need, FLOOR, HARD_MIN))
    sys.exit(11)
print("[卡口] 地板 %.0f 米｜巡航 %.0f 米｜起点 %.0f 米，全过" % (FLOOR, CRUISE, DIVE_START))
scene = bpy.context.scene
scene.camera = cam
for f in (1, FRAMES):
    t = (f - 1.0) / (FRAMES - 1.0)
    cam.location = (p0[0] + (p1[0] - p0[0]) * t,
                    p0[1] + (p1[1] - p0[1]) * t,
                    p0[2] + (p1[2] - p0[2]) * t)
    cam.keyframe_insert(data_path="location", frame=f)
scene.frame_start = 1
scene.frame_end = FRAMES

scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.cycles.device = "CPU"
scene.render.resolution_x = 540
scene.render.resolution_y = 960
scene.render.resolution_percentage = 100
scene.world.color = (0.75, 0.77, 0.80)
scene.render.filepath = os.path.join(OUT, "frame_")
scene.render.image_settings.file_format = "PNG"
scene.render.fps = 24

bpy.ops.render.render(animation=True)
print("[飞一段] 落袋：%s（frame_0001~%04d.png）" % (OUT, FRAMES))
