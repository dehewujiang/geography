# -*- coding: utf-8 -*-
r"""
render_diaoyu_test.py — 钓鱼城试渲（Blender 后台，一帧竖屏小样）
[INPUT]: 系统临时区 diaoyu_dem.tif（钓鱼城 0.5×0.5 度裁剪，400×400）+ 母版钓鱼城坐标
[OUTPUT]: test_11_5s/diaoyu_dem_test.png（540×960 竖屏试渲帧，只看形状对不对，不看美）
[POS]: 项目根目录试渲脚本；首跑 step3 振作版的前哨——链路通了才谈飞和美
[PROTOCOL]: 真实比例（米制，不夸张）； sun 斜射看浮雕；相机正射微俯；标记点=母版钓鱼城坐标
用法：
    "/d/blender/blender-5.2.2-windows-x64/blender.exe" --background --python render_diaoyu_test.py
"""
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DEM = r"C:\Users\24812\AppData\Local\Temp\diaoyu_dem_u16.png"
# 灰度 0~65535 对应 170~950 米（备料时定死），相对高差 780 米；形状照真，整体下沉170米 Mixing 无妨
DEM_BASE, DEM_RANGE = 170.0, 780.0
OUT = os.path.join(BASE, "test_11_5s", "diaoyu_dem_test.png")

# 裁剪窗（与备料一致）：西106.1 东106.6 南29.7 北30.2
W, S = 106.1, 29.7
LON_SPAN, LAT_SPAN = 0.5, 0.5
# 钓鱼城母版坐标
DIAOYU = (106.36, 29.96)

try:
    import bpy
except ImportError:
    print("须在 blender --background --python 下跑")
    sys.exit(9)

os.makedirs(os.path.dirname(OUT), exist_ok=True)

# 干净场
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# 地形网（米制真实比例）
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

# 老 displacement 起伏（贴图灰度 0~1 × 780 米 = 相对高差，形状照真）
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

# 素灰材质看浮雕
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


mat = flat_mat("clay", (0.55, 0.52, 0.48, 1.0))
ground.data.materials.append(mat)

# 钓鱼城标记（红球，悬在点位上空）
mx = (DIAOYU[0] - W) / LON_SPAN * XW - XW / 2.0
my = (DIAOYU[1] - S) / LAT_SPAN * YW - YW / 2.0
bpy.ops.mesh.primitive_uv_sphere_add(radius=2500.0, location=(mx, my, (479.0 - DEM_BASE) + 6000.0))
mark = bpy.context.active_object
mark.name = "diaoyu_mark"
mmat = flat_mat("markred", (0.9, 0.08, 0.05, 1.0), emission=2.0)
mark.data.materials.append(mmat)

# 斜射太阳（傍晚西边来，与项目调性一致）
bpy.ops.object.light_add(type="SUN", location=(0, 0, 50000))
sun = bpy.context.active_object
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(50.0), 0.0, math.radians(60.0))

# 相机：高空微俯看全块
bpy.ops.object.camera_add(location=(0, -YW * 0.35, 95000.0))
cam = bpy.context.active_object
cam.name = "test_cam"
cam.rotation_euler = (0.0, 0.0, 0.0)
# 朝向地块中心微调
direction = math.atan2(YW * 0.35, 95000.0)
cam.rotation_euler.x = direction * 0.35
cam.data.lens = 35.0
cam.data.clip_start = 100.0
cam.data.clip_end = 500000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.cycles.device = "CPU"
scene.render.resolution_x = 540
scene.render.resolution_y = 960
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
scene.world.color = (0.75, 0.77, 0.80)
scene.render.filepath = OUT
scene.render.image_settings.file_format = "PNG"

bpy.ops.render.render(write_still=True)
print("[试渲] 落袋：%s" % OUT)
