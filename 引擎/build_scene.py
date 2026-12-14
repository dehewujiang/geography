# -*- coding: utf-8 -*-
r"""
build_scene.py — Blender 10 秒竖屏试片：场景构建 + 渲染

[INPUT]: --config 引擎/shot_11.json；--stage synthetic|dem；--heightmap（dem 时必填）；
         --frames 1,150,300（预览单帧）；--render（全量动画）；--out 输出目录；--scale 预览缩放
         可选新字段（向后兼容，缺省=旧行为）：
         cfg.camera.projection = "perspective"（默认）| "ortho"；
         cfg.camera.ortho_scale（ortho 时可选，缺省按 terrain_extent 自动估算）；
         cfg.route.grow = {"<母版地标关键字>": {"start_frame": int, "end_frame": int}}（缺省不生长，整条常显）。
[OUTPUT]: <out>/preview/preview_XXXX.png 或 <out>/frames/frame_XXXX.png
[POS]: 目标机 Blender 内运行：
        blender -b -P 引擎/build_scene.py -- --config 引擎/shot_11.json --stage synthetic --out D:\...\11_终章_试片
[PROTOCOL]:
  - 坐标：以首相机点为原点，+X=东、+Y=北；1 BU=1m；高程夸张 2.5。
  - GES tilt：0=垂直俯瞰，90=平视；Blender 相机 rotation_euler=(radians(tilt), 0, radians(-heading))。
  - 相机 clip_end 必须放大（默认 1000 会裁掉地形）。
  - 合成地形只用 Clouds+Displace，不逐点写 fBm；真 DEM 走 --stage dem + QGIS 导出的 16-bit PNG。
  - 剖面（ADR-013）：camera.projection="ortho" 时 cam_data.type=ORTHO，不再用 lens/sensor；
    tilt=90 给水平侧视，配合 ortho 即为"地形本体侧面"剖面，不需要从 DEM 二次推导轮廓。
  - 路线生长：用 Curve.bevel_factor_end 做 0→1 关键帧（Blender 内置机制，不装任何依赖）；
    bevel_factor_start 恒为 0，只动 end，所以线永远从起点往终点画，不会倒着长。
"""
import argparse
import json
import math
import os
import sys

try:
    import bpy
    from mathutils import Vector
except ImportError:  # pragma: no cover - only runs inside Blender
    raise SystemExit("build_scene.py 必须在 Blender 内运行：blender -b -P 引擎/build_scene.py -- ...")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shotlib  # noqa: E402

_TERRAIN_CACHE = {}


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Blender 竖屏试片场景")
    parser.add_argument("--config", required=True)
    parser.add_argument("--stage", default="synthetic", choices=["synthetic", "dem"])
    parser.add_argument("--heightmap", default=None)
    parser.add_argument("--frames", default=None, help="逗号分隔的预览帧，如 1,150,300")
    parser.add_argument("--render", action="store_true", help="渲染完整动画")
    parser.add_argument("--out", required=True)
    parser.add_argument("--scale", type=float, default=1.0, help="预览缩放，0.5=540x960")
    return parser.parse_args(argv)


def load_config(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def pick_engine(scene):
    ids = [item.identifier for item in
           bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH"):
        if name in ids:
            return name
    return ids[0] if ids else "BLENDER_WORKBENCH"


def setup_render(scene, cfg, scale):
    render = cfg["render"]
    scene.render.resolution_x = int(cfg["width"] * scale)
    scene.render.resolution_y = int(cfg["height"] * scale)
    scene.render.resolution_percentage = 100
    scene.render.fps = cfg["fps"]
    scene.frame_start = 1
    scene.frame_end = cfg["frames"]
    scene.render.image_settings.file_format = render.get("format", "PNG")
    scene.render.image_settings.color_mode = render.get("color_mode", "RGBA")
    scene.render.image_settings.color_depth = render.get("color_depth", "8")
    scene.render.image_settings.compression = render.get("compression", 15)
    scene.render.film_transparent = False
    engine = render.get("engine", "auto")
    scene.render.engine = pick_engine(scene) if engine == "auto" else engine
    if "EEVEE" in scene.render.engine:
        try:
            scene.eevee.taa_render_samples = render.get("samples", 16)
        except AttributeError:
            pass
    try:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
    except TypeError:
        pass


def set_input(node, names, value):
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return True
    return False


def emission_material(color, strength):
    mat = bpy.data.materials.new("Emission")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    set_input(bsdf, ["Base Color"], color)
    set_input(bsdf, ["Emission Color", "Emission"], color)
    set_input(bsdf, ["Emission Strength"], strength)
    tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def terrain_material(cfg, z_min, z_max):
    mat = bpy.data.materials.new("TerrainMat")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    set_input(bsdf, ["Roughness"], 0.95)
    geom = tree.nodes.new("ShaderNodeNewGeometry")
    sep = tree.nodes.new("ShaderNodeSeparateXYZ")
    mapping = tree.nodes.new("ShaderNodeMapRange")
    mapping.inputs["From Min"].default_value = z_min
    mapping.inputs["From Max"].default_value = max(z_max, z_min + 1.0)
    mapping.inputs["To Min"].default_value = 0.0
    mapping.inputs["To Max"].default_value = 1.0
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.04, 0.12, 0.06, 1.0)
    elements[1].position = 1.0
    elements[1].color = (0.72, 0.72, 0.68, 1.0)
    mid_a = elements.new(0.35)
    mid_a.color = (0.34, 0.23, 0.10, 1.0)
    mid_b = elements.new(0.70)
    mid_b.color = (0.45, 0.45, 0.42, 1.0)
    tree.links.new(geom.outputs["Position"], sep.inputs["Vector"])
    tree.links.new(sep.outputs["Z"], mapping.inputs["Value"])
    tree.links.new(mapping.outputs["Result"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def route_material(highlight):
    mat = bpy.data.materials.new("RouteHi" if highlight else "RouteLow")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
    if highlight:
        set_input(bsdf, ["Base Color"], (1.0, 0.08, 0.02, 1.0))
        set_input(bsdf, ["Emission Color", "Emission"], (1.0, 0.15, 0.02, 1.0))
        set_input(bsdf, ["Emission Strength"], 8.0)
    else:
        set_input(bsdf, ["Base Color"], (0.35, 0.35, 0.35, 1.0))
        set_input(bsdf, ["Alpha"], 0.35)
        set_input(bsdf, ["Roughness"], 0.8)
        try:
            mat.surface_render_method = "DITHERED"
        except AttributeError:
            try:
                mat.blend_method = "BLEND"
            except AttributeError:
                pass
    tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def terrain_extent(cfg):
    cam = cfg["cam"]
    lon0, lat0 = cam[0]
    points = [shotlib.local_xy(lon, lat, lon0, lat0) for lon, lat in cam]
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    center = ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    max_alt = max(cfg["alts"])
    max_tilt = max(cfg["tilts"])
    half_fov = math.atan((cfg["camera"]["sensor_mm"] / 2.0) / cfg["camera"]["lens_mm"])
    view = 2.0 * max_alt * math.tan(math.radians(max_tilt) + half_fov) + 50000.0
    extent = max(span * 1.5, view)
    return min(extent, 3000000.0), center


def _auto_ortho_scale(cfg):
    """未显式给 camera.ortho_scale 时的兜底：按 terrain_extent() 估算，留出边距避免剖面顶到画幅边缘。
    注意 perspective 专用的 terrain_extent() 里引用了 camera.sensor_mm/lens_mm 做视锥估算——
    ortho 配置仍需保留这两个字段（哪怕用不到渲染），否则这里会 KeyError。"""
    extent, _center = terrain_extent(cfg)
    return extent * 0.6


def create_synthetic_terrain(scene, cfg, extent, center):
    terrain_cfg = cfg["terrain"]
    bpy.ops.mesh.primitive_grid_add(
        x_subdivisions=terrain_cfg["subdiv"],
        y_subdivisions=terrain_cfg["subdiv"],
        size=extent,
        location=(center[0], center[1], 0.0),
    )
    obj = bpy.context.object
    obj.name = "Terrain"
    texture = bpy.data.textures.new("TerrainNoise", type="CLOUDS")
    texture.noise_scale = terrain_cfg["noise_scale"]
    texture.noise_depth = terrain_cfg["noise_depth"]
    modifier = obj.modifiers.new("Displace", "DISPLACE")
    modifier.texture = texture
    modifier.texture_coords = "GLOBAL"
    modifier.strength = terrain_cfg["displace_strength"]
    modifier.mid_level = 0.0
    obj.data.materials.append(
        terrain_material(cfg, 0.0, terrain_cfg["displace_strength"]))
    bpy.context.view_layer.update()
    return obj


def create_dem_terrain(scene, cfg, heightmap, extent, center):
    if not heightmap or not os.path.exists(heightmap):
        raise SystemExit(f"--stage dem 需要存在的 --heightmap：{heightmap}")
    image = bpy.data.images.load(heightmap, check_existing=False)
    subdiv = max(2, min(int(image.size[0]), 1024))
    bpy.ops.mesh.primitive_grid_add(
        x_subdivisions=subdiv,
        y_subdivisions=subdiv,
        size=extent,
        location=(center[0], center[1], 0.0),
    )
    obj = bpy.context.object
    obj.name = "Terrain"
    texture = bpy.data.textures.new("DEMHeight", type="IMAGE")
    texture.image = image
    texture.extension = "EXTEND"
    try:
        texture.use_flip_y = True
    except AttributeError:
        pass
    dem = cfg["dem"]
    modifier = obj.modifiers.new("Displace", "DISPLACE")
    modifier.texture = texture
    modifier.texture_coords = "UV"
    modifier.strength = (dem["max_m"] - dem["min_m"]) * cfg["exaggeration"]
    modifier.mid_level = 0.0
    obj.location.z = dem["min_m"] * cfg["exaggeration"]
    obj.data.materials.append(
        terrain_material(cfg, dem["min_m"] * cfg["exaggeration"],
                         dem["max_m"] * cfg["exaggeration"]))
    bpy.context.view_layer.update()
    return obj


def _terrain_eval(terrain_obj):
    key = terrain_obj.name
    if key not in _TERRAIN_CACHE:
        depsgraph = bpy.context.evaluated_depsgraph_get()
        evaluated = terrain_obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        _TERRAIN_CACHE[key] = (evaluated, mesh)
    return _TERRAIN_CACHE[key]


def terrain_height(scene, terrain_obj, x, y):
    evaluated, _ = _terrain_eval(terrain_obj)
    inverse = evaluated.matrix_world.inverted()
    origin = inverse @ Vector((x, y, 1.0e7))
    direction = (inverse.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    hit, location, _normal, _index = evaluated.ray_cast(origin, direction)
    if not hit:
        return 0.0
    return (evaluated.matrix_world @ location).z


def clear_terrain_cache():
    for evaluated, _mesh in _TERRAIN_CACHE.values():
        evaluated.to_mesh_clear()
    _TERRAIN_CACHE.clear()


def _match_grow_spec(grow_cfg, name):
    """按母版地标名里的关键字匹配 route.grow 配置；没配置或没命中都返回 None（不生长，整条常显，向后兼容旧 config）。"""
    if not grow_cfg:
        return None
    for keyword, spec in grow_cfg.items():
        if keyword in name:
            return spec
    return None


def _apply_route_growth(curve, spec, total_frames):
    """路线生长：用 Curve.bevel_factor_end 做 0→1 关键帧（Blender 内置曲线属性，零依赖）。
    bevel_factor_start 恒为 0，只动 end，保证线永远从起点往终点画，不会倒着长、也不会两头同时长。
    spec 可省略 start_frame/end_frame，缺省为整个片段时长内画完（第 1 帧到最后一帧）。"""
    start_frame = float(spec.get("start_frame", 1))
    end_frame = float(spec.get("end_frame", total_frames))
    curve.bevel_factor_mapping_start = "SPLINE"
    curve.bevel_factor_mapping_end = "SPLINE"
    curve.bevel_factor_start = 0.0
    curve.bevel_factor_end = 0.0
    curve.keyframe_insert(data_path="bevel_factor_end", frame=start_frame)
    curve.bevel_factor_end = 1.0
    curve.keyframe_insert(data_path="bevel_factor_end", frame=end_frame)
    if curve.animation_data and curve.animation_data.action:
        try:
            for fcurve in curve.animation_data.action.fcurves:
                for keyframe in fcurve.keyframe_points:
                    keyframe.interpolation = "LINEAR"
        except AttributeError:
            # Blender 4.4+ slotted actions：fcurves 可能不在这，默认插值即可。
            pass


def create_route_objects(scene, cfg, places, terrain_obj):
    highlight = cfg["route"]["highlight"]
    grow_cfg = cfg["route"].get("grow", {})
    lon0, lat0 = cfg["cam"][0]
    growth_report = []
    for name, place in places.items():
        coords = place["coords"]
        if len(coords) < 2:
            continue
        is_high = any(keyword in name for keyword in highlight)
        curve = bpy.data.curves.new(f"Route_{name}", type="CURVE")
        curve.dimensions = "3D"
        curve.resolution_u = 12
        curve.bevel_depth = cfg["route"]["bevel_depth"]
        curve.bevel_resolution = 2
        spline = curve.splines.new("POLY")
        spline.points.add(len(coords) - 1)
        for index, (lon, lat) in enumerate(coords):
            x, y = shotlib.local_xy(lon, lat, lon0, lat0)
            z = terrain_height(scene, terrain_obj, x, y) + cfg["route"]["z_offset"]
            spline.points[index].co = (x, y, z, 1.0)
        obj = bpy.data.objects.new(f"Route_{name}", curve)
        scene.collection.objects.link(obj)
        obj.data.materials.append(route_material(is_high))

        grow_spec = _match_grow_spec(grow_cfg, name)
        if grow_spec:
            _apply_route_growth(curve, grow_spec, cfg["frames"])
            growth_report.append({"name": name, "curve": curve,
                                   "start_frame": float(grow_spec.get("start_frame", 1)),
                                   "end_frame": float(grow_spec.get("end_frame", cfg["frames"]))})
    return growth_report


def create_marker(scene, cfg, terrain_obj):
    marker = cfg["marker"]
    x, y = shotlib.local_xy(marker["lon"], marker["lat"], cfg["cam"][0][0], cfg["cam"][0][1])
    base_z = terrain_height(scene, terrain_obj, x, y)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=16,
        radius=marker["radius"] * 0.15,
        depth=marker["pin_height"],
        location=(x, y, base_z + marker["pin_height"] / 2.0),
    )
    pin = bpy.context.object
    pin.name = "MarkerPin"
    pin.data.materials.append(emission_material((1.0, 0.35, 0.05, 1.0), 6.0))
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=24,
        ring_count=12,
        radius=marker["radius"],
        location=(x, y, base_z + marker["pin_height"]),
    )
    ball = bpy.context.object
    ball.name = "MarkerGlow"
    ball.data.materials.append(emission_material((1.0, 0.2, 0.02, 1.0), 12.0))


def create_camera(scene, cfg, terrain_obj):
    cam_data = bpy.data.cameras.new("Camera")
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    camera_cfg = cfg["camera"]
    projection = camera_cfg.get("projection", "perspective")
    if projection == "ortho":
        # ADR-013：剖面＝正交侧视。不设 lens/sensor，orthographic 用 ortho_scale 控制可视宽度；
        # 配合 shot_11.json 里的 tilts=90（水平）即为地形本体侧面，天然保真、不需要从 DEM 二次推导轮廓。
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = camera_cfg.get("ortho_scale") or _auto_ortho_scale(cfg)
    else:
        cam_data.lens = camera_cfg["lens_mm"]
        cam_data.sensor_fit = "VERTICAL"
        cam_data.sensor_height = camera_cfg["sensor_mm"]
    cam_data.clip_start = camera_cfg["clip_start"]
    cam_data.clip_end = camera_cfg["clip_end"]

    cam = cfg["cam"]
    alts = cfg["alts"]
    tilts = cfg["tilts"]
    lon0, lat0 = cam[0]
    heads = shotlib.heading_sequence(cam)
    times = shotlib.sample_times(cam, cfg["frames"])
    frames = cfg["frames"]
    cam_obj.rotation_mode = "XYZ"
    for index, (lon, lat) in enumerate(cam):
        x, y = shotlib.local_xy(lon, lat, lon0, lat0)
        z = terrain_height(scene, terrain_obj, x, y) + alts[index]
        frame = 1.0 + times[index] * (frames - 1)
        cam_obj.location = (x, y, z)
        cam_obj.rotation_euler = (
            math.radians(tilts[index]),
            0.0,
            math.radians(-heads[index]),
        )
        cam_obj.keyframe_insert(data_path="location", frame=frame)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=frame)
    if cam_obj.animation_data and cam_obj.animation_data.action:
        try:
            for fcurve in cam_obj.animation_data.action.fcurves:
                for keyframe in fcurve.keyframe_points:
                    keyframe.interpolation = "BEZIER"
                    keyframe.handle_left_type = "AUTO_CLAMPED"
                    keyframe.handle_right_type = "AUTO_CLAMPED"
        except AttributeError:
            # Blender 4.4+ slotted actions: fcurves may live elsewhere; default interpolation is fine.
            pass
    return cam_obj


def dump_geometry_check(scene, cfg, cam_obj, route_growth, out_dir):
    """几何自检导出（2026-12-03 新增，补"容器规格层→(真空)→语义呈现层"中间那段）。
    渲染前把场景实际的几何状态写成 sidecar JSON，供不依赖 bpy 的 verify_geometry.py 脱离 Blender 单独核对。
    只记录构建流程里已经确定的实际值，不在这里做判断——判断逻辑全部放在 verify_geometry.py，
    这样本函数改动不会影响 create_camera/create_route_objects 的既有行为（向后兼容）。"""
    camera_cfg = cfg["camera"]
    cam_data = cam_obj.data
    cam_keyframes = []
    cam_points = cfg["cam"]
    lon0, lat0 = cam_points[0]
    heads = shotlib.heading_sequence(cam_points)
    times = shotlib.sample_times(cam_points, cfg["frames"])
    for index in range(len(cam_points)):
        frame = 1.0 + times[index] * (cfg["frames"] - 1)
        scene.frame_set(round(frame))
        cam_keyframes.append({
            "frame": frame,
            "location": list(cam_obj.location),
            "rotation_euler_deg": [math.degrees(v) for v in cam_obj.rotation_euler],
            "expect_heading_deg": heads[index],
        })
    routes_grow = []
    for item in route_growth:
        scene.frame_set(round(item["start_frame"]))
        at_start = item["curve"].bevel_factor_end
        scene.frame_set(round(item["end_frame"]))
        at_end = item["curve"].bevel_factor_end
        routes_grow.append({
            "name": item["name"], "start_frame": item["start_frame"], "end_frame": item["end_frame"],
            "bevel_factor_end_at_start": at_start, "bevel_factor_end_at_end": at_end,
        })
    report = {
        "camera": {
            "projection": cam_data.type,  # 'ORTHO' or 'PERSP'
            "ortho_scale": getattr(cam_data, "ortho_scale", None) if cam_data.type == "ORTHO" else None,
            "lon0": lon0, "lat0": lat0,
            "keyframes": cam_keyframes,
        },
        "routes_grow": routes_grow,
    }
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "geometry_check.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"geometry check dumped -> {path}")
    return path


def setup_world(scene):
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.015, 0.02, 0.03, 1.0)
        background.inputs["Strength"].default_value = 1.0


def setup_sun(scene):
    light_data = bpy.data.lights.new("Sun", type="SUN")
    light_data.energy = 4.0
    light_data.angle = math.radians(0.5)
    light_obj = bpy.data.objects.new("Sun", light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = (math.radians(55.0), 0.0, math.radians(30.0))


def render_stills(scene, frames, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for frame in frames:
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(out_dir, f"preview_{frame:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered frame {frame} -> {scene.render.filepath}")


def render_animation(scene, out_dir):
    frames_dir = os.path.join(out_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    scene.render.filepath = os.path.join(frames_dir, "")
    bpy.ops.render.render(animation=True)
    print(f"rendered animation -> {frames_dir}")


def main():
    args = parse_args()
    cfg = load_config(args.config)
    scene = reset_scene()
    setup_render(scene, cfg, args.scale)
    setup_world(scene)
    setup_sun(scene)

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    theme_dir = os.path.join(project_root, "主题", os.environ.get("GEO_THEME", "中央帝国的军事密码"))
    places = shotlib.parse_master(os.path.join(theme_dir, "母版.kml"))
    extent, center = terrain_extent(cfg)
    if args.stage == "dem":
        terrain = create_dem_terrain(scene, cfg, args.heightmap, extent, center)
    else:
        terrain = create_synthetic_terrain(scene, cfg, extent, center)
    route_growth = create_route_objects(scene, cfg, places, terrain)
    create_marker(scene, cfg, terrain)
    cam_obj = create_camera(scene, cfg, terrain)
    dump_geometry_check(scene, cfg, cam_obj, route_growth, args.out)
    clear_terrain_cache()

    if args.frames:
        frames = [int(value) for value in args.frames.split(",") if value.strip()]
        render_stills(scene, frames, os.path.join(args.out, "preview"))
    if args.render:
        render_animation(scene, args.out)
    print(f"OK stage={args.stage} extent={extent:.0f}m center=({center[0]:.0f},{center[1]:.0f})")


if __name__ == "__main__":
    main()
