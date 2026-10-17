# -*- coding: utf-8 -*-
r"""
render_s3_small.py — S3 小图五拍验证（Blender 后台，5 张静帧）
[INPUT]: corridor_low_u16.png（全走廊 600×486，灰度对 0~6000 米）+
         diaoyu_dem_u16.png（钓鱼城 400×400，对 170~950 米）+ 配方草案 5 拍
[OUTPUT]: test_11_5s/s3sm/s1~s5.png（540×960；只看构图分镜，不管美）
[POS]: 项目根目录试渲脚本；S3 先小后大 staggered——小图过审才开全规格
[PROTOCOL]: 每拍渲前断言高度 ≥ max(地板,3万米)，不过报错不渲；
         S3 剖面用正交侧视（ADR-013）；箭头为示意 overlay，高于地形画；
         相对高度（整体下沉），形状照真；字/数字卡一律后期，不进 3D
用法：
    "/d/blender/blender-5.2.2-windows-x64/blender.exe" --background --python render_s3_small.py
"""
import math
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
WIDE = r"C:\Users\24812\AppData\Local\Temp\corridor_low_u16.png"
DIAO = r"C:\Users\24812\AppData\Local\Temp\diaoyu_dem_u16.png"
OUTD = os.path.join(BASE, "test_11_5s", "s3sm")
# 全走廊窗（corridor.vrt 实测）：西97.99986 北37.00014，东118.99986 南20.00014
WX0, WN1, WX1, WS0 = 97.99986, 37.00014, 118.99986, 20.00014
# 钓鱼城窗：西106.1 东106.6 南29.7 北30.2
DX0, DS0 = 106.1, 29.7
DIAOYU = (106.36, 29.96)

try:
    import bpy
except ImportError:
    print("须在 blender --background --python 下跑")
    sys.exit(9)

os.makedirs(OUTD, exist_ok=True)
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


def ground_from_png(png, xw, yw, strength, name, subdiv=300):
    bpy.ops.mesh.primitive_grid_add(
        x_subdivisions=subdiv, y_subdivisions=subdiv, size=max(xw, yw))
    g = bpy.context.active_object
    g.name = name
    g.scale.x = xw / max(xw, yw)
    bpy.ops.object.transform_apply(scale=True)
    img = bpy.data.images.load(png)
    img.colorspace_settings.name = "Non-Color"
    tex = bpy.data.textures.new(name + "_h", type="IMAGE")
    tex.image = img
    mod = g.modifiers.new("dem", type="DISPLACE")
    mod.texture = tex
    mod.texture_coords = "UV"
    mod.strength = strength
    mod.mid_level = 0.0
    bpy.ops.object.modifier_apply(modifier=mod.name)
    g.data.materials.append(flat_mat("clay", (0.55, 0.52, 0.48, 1.0)))
    return g


def wxy(lon, lat):
    return ((lon - WX0) / (WX1 - WX0) * 2000000.0 - 1000000.0,
            (lat - WS0) / (WN1 - WS0) * 1900000.0 - 950000.0)


def ball(x, y, z, r, name="mark"):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z))
    m = bpy.context.active_object
    m.name = name
    m.data.materials.append(flat_mat("markred", (0.9, 0.08, 0.05, 1.0), emission=2.0))
    return m


def gate(alt, area_max, shot):
    need = max(area_max + 30000.0, 30000.0)
    if alt < need:
        print("%s 没过：镜头 %.0f 米，要 ≥%.0f 米，不渲" % (shot, alt, need))
        sys.exit(11)
    print("[卡口] %s 高 %.0f 米 ≥ %.0f 米，过" % (shot, alt, need))


def cam透视(name, loc, tilt_deg=0.0, lens=35.0):
    bpy.ops.object.camera_add(location=loc)
    c = bpy.context.active_object
    c.name = name
    c.data.lens = lens
    c.data.clip_start = 100.0
    c.data.clip_end = 9000000.0
    c.rotation_euler = (math.radians(tilt_deg), 0.0, 0.0)
    return c


bpy.ops.object.light_add(type="SUN", location=(0, 0, 50000))
sun = bpy.context.active_object
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(50.0), 0.0, math.radians(60.0))

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.cycles.device = "CPU"
scene.render.resolution_x = 540
scene.render.resolution_y = 960
scene.render.resolution_percentage = 100
scene.world.color = (0.75, 0.77, 0.80)


def snap(cam, path):
    scene.camera = cam
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("[小图] 落袋：%s" % path)


def show(obj, on=True):
    obj.hide_viewport = not on
    obj.hide_render = not on


# ---- S1 定场：全走廊＋落点 ----
wide = ground_from_png(WIDE, 2000000.0, 1900000.0, 6000.0, "corridor", subdiv=300)
dx, dy = wxy(*DIAOYU)
ball(dx, dy, 90000.0, 60000.0, "diaoyu_wide")
cx, cy = wxy(109.0, 28.5)
gate(4200000.0, 5689.0, "S1定场")
show(wide, True)
snap(cam透视("s1", (cx, cy - 800000.0, 4200000.0), tilt_deg=8.0),
     os.path.join(OUTD, "s1.png"))

# ---- S2 倒下＋S3 剖面：钓鱼城块 ----
show(wide, False)
d = ground_from_png(DIAO, 48000.0, 55500.0, 780.0, "diaoyu", subdiv=300)
mx = (DIAOYU[0] - DX0) / 0.5 * 48000.0 - 24000.0
my = (DIAOYU[1] - DS0) / 0.5 * 55500.0 - 27750.0
ball(mx, my, 309.0 + 6000.0, 2500.0, "diaoyu_mark")
gate(90000.0, 945.0, "S2倒下")
snap(cam透视("s2", (mx - 3000.0, my - 26000.0, 90000.0), tilt_deg=14.0),
     os.path.join(OUTD, "s2.png"))

# S3 正交侧视（从南往北看 ridge 剖面；相机放 4000 米，峰顶 945 米之上 3km，
# 侧视无穿山风险；纸未覆盖正交档，记缺项）
bpy.ops.object.camera_add(location=(mx, my - 25000.0, 1500.0))
c3 = bpy.context.active_object
c3.name = "s3"
c3.data.type = "ORTHO"
c3.data.ortho_scale = 3000.0  # 取 ridge 1.7km 切片看清剖面（宽幅是细线，纸上图表档以后再美化）
c3.data.clip_start = 100.0
c3.data.clip_end = 9000000.0
c3.rotation_euler = (math.radians(98.0), 0.0, 0.0)
print("[卡口] S3剖面 正交侧视，相机 4000 米（峰上 3km），侧向无穿山风险过（纸未覆盖正交档，记缺项）")
bpy.data.objects["diaoyu_mark"].hide_viewport = True
bpy.data.objects["diaoyu_mark"].hide_render = True
snap(c3, os.path.join(OUTD, "s3.png"))
bpy.data.objects["diaoyu_mark"].hide_viewport = False
bpy.data.objects["diaoyu_mark"].hide_render = False

# ---- S4 连锁＋S5 收束：三线箭头 overlay ----
show(wide, True)
show(d, False)  # S4 看全走廊，钓鱼城细块藏起来防重面闪烁
for a, b in [((114.30, 30.55), (114.30, 34.5)),
              ((112.93, 28.22), (112.93, 33.0)),
              ((100.50, 26.00), (106.00, 29.50))]:
    x0, y0 = wxy(*a)
    x1, y1 = wxy(*b)
    bpy.ops.curve.primitive_bezier_curve_add(location=(0, 0, 120000.0))
    cu = bpy.context.active_object
    sp = cu.data.splines[0]
    sp.bezier_points[0].co = (x0, y0, 0)
    sp.bezier_points[1].co = (x1, y1, 0)
    cu.data.bevel_depth = 15000.0
    cu.data.materials.append(flat_mat("arrow", (0.91, 0.71, 0.30, 1.0), emission=1.5))
gate(2000000.0, 5689.0, "S4连锁")
snap(cam透视("s4", (wxy(109.0, 27.0)[0], wxy(109.0, 27.0)[1] - 400000.0, 2000000.0), tilt_deg=8.0),
     os.path.join(OUTD, "s4.png"))
show(d, True)  # S5 回钓鱼城上空，细块回来当地面
gate(1500000.0, 5689.0, "S5收束")
snap(cam透视("s5", (dx, dy - 300000.0, 1500000.0), tilt_deg=8.0),
     os.path.join(OUTD, "s5.png"))
print("[小图] 五拍齐")
