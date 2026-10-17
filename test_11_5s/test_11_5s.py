# 11终章5秒试单 v4：竖屏 1080x1920，钩子头两句验链路
# 跑法：blender.exe --background --python test_11_5s.py --render-anim
#   或单帧看构图：blender.exe --background --python test_11_5s.py --render-frame 75
# 输出：同目录 frames/ 下 150 张竖屏 PNG（30帧/秒 x 5秒，达芬奇直接吃序列）
# 注：本机 Blender 压片零件缺线，只出序列不压 mp4，不下载任何东西
# v4 改动：字不挂镜头，摆在第1帧镜头正前方的世界坐标里（v1 证过这路能显示）；
#         机位再后撤抬高；山不动
import bpy
import os
from mathutils import Vector

OUT_DIR = r"D:\00_Project\geography\test_11_5s"
FRAMES_DIR = os.path.join(OUT_DIR, "frames")
os.makedirs(FRAMES_DIR, exist_ok=True)

# --- 渲染设置：竖屏 PNG 序列 ---
scene = bpy.context.scene
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'

# --- 清空默认场景 ---
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
scene.render.filepath = os.path.join(FRAMES_DIR, "f_")
scene.frame_start = 1
scene.frame_end = 150  # 30fps x 5秒
scene.render.fps = 30

# --- 世界背景：暗色（抄参照片的暗调底） ---
world = bpy.context.scene.world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.03, 0.05, 0.09, 1.0)
    bg.inputs[1].default_value = 1.0

# --- 地面：大平面当天空底 ---
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -1))
ground = bpy.context.active_object
mat = bpy.data.materials.new("GroundMat")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.08, 0.14, 0.22, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.9
ground.data.materials.append(mat)

# --- 山形示意（占位，真地形等粮入库） ---
for i, (x, y, h, r) in enumerate([(-3.5, 4, 3.5, 2.2), (2.8, 2, 4.5, 2.6), (0, 7, 2.5, 1.8)]):
    bpy.ops.mesh.primitive_cone_add(radius1=r, depth=h, location=(x, y, -1 + h / 2))
    hill = bpy.context.active_object
    hill.name = f"Hill_{i}"
    m = bpy.data.materials.new(f"HillMat_{i}")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (0.16, 0.24, 0.32, 1.0)
        b.inputs["Roughness"].default_value = 1.0
    hill.data.materials.append(m)

# --- 相机：竖屏机位，南下视角，5秒往前推（v7：推进加大三倍，动感看得见） ---
CAM_START = (0, -22, 12.0)
CAM_END = (0, -11, 6.0)
bpy.ops.object.camera_add(location=CAM_START, rotation=(1.05, 0, 0))
cam = bpy.context.active_object
scene.camera = cam
cam.data.lens = 50
cam.location = CAM_START
cam.keyframe_insert(data_path="location", frame=1)
cam.location = CAM_END
cam.keyframe_insert(data_path="location", frame=150)
# 插值改线性，匀速（5.x 新动作接口拿不到曲线就随它，贝塞尔也顺）
try:
    act = cam.animation_data.action
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
except Exception:
    pass

# --- 灯：太阳光 + 一盏补光（v2 已调暗，沿用） ---
bpy.ops.object.light_add(type='SUN', location=(5, -5, 10))
sun = bpy.context.active_object
sun.data.energy = 1.2
bpy.ops.object.light_add(type='AREA', location=(0, -6, 4))
area = bpy.context.active_object
area.data.energy = 50
area.data.size = 4

# --- 字：钩子两句压图（找系统黑体，Blender自带字缺中文会变框） ---
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]
font = None
for p in FONT_CANDIDATES:
    if os.path.exists(p):
        try:
            font = bpy.data.fonts.load(p)
            break
        except Exception:
            continue

# v7：跳到终点，按终点镜头位置算字摆哪（开头小、结尾大，往前冲）；摆完回第1帧
scene.frame_set(150)
bpy.context.view_layer.update()

def make_text(name, body, ahead, up, size):
    world_loc = cam.matrix_world @ Vector((0, up, -ahead))
    bpy.ops.object.text_add(location=world_loc)
    t = bpy.context.active_object
    t.name = name
    t.data.body = body
    t.data.size = size
    t.data.align_x = 'CENTER'
    t.data.align_y = 'CENTER'
    if font:
        t.data.font = font
    m = bpy.data.materials.new(f"TextMat_{name}")
    m.use_nodes = True
    # v5：字用纯发光，不吃灯光，保证亮白
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (1, 1, 1, 1)
    emit.inputs["Strength"].default_value = 2.0
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    t.data.materials.append(m)
    t.rotation_euler = cam.rotation_euler
    return t

# v5：5 米外，大小 0.3，两行挪到天上干净处（v6：再下挪 0.2 留头顶；v7：按终点摆）
t1 = make_text("Hook1", "大汗之死", 5.0, 1.0, 0.3)
t2 = make_text("Hook2", "帝国转向", 5.0, 0.35, 0.3)
scene.frame_set(1)

print("SCENE_READY frames=1..150 dir=" + FRAMES_DIR)
print("T1_WORLD=", tuple(round(v, 2) for v in t1.matrix_world.translation))
print("T2_WORLD=", tuple(round(v, 2) for v in t2.matrix_world.translation))
