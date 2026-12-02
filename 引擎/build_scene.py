# -*- coding: utf-8 -*-
r"""
build_scene.py — Blender 10 秒竖屏试片：场景构建 + 渲染

[INPUT]: --config 引擎/shot_11.json；--stage synthetic|dem；--heightmap（dem 时必填）；
         --frames 1,150,300（预览单帧）；--render（全量动画）；--out 输出目录；--scale 预览缩放
[OUTPUT]: <out>/preview/preview_XXXX.png 或 <out>/frames/frame_XXXX.png
[POS]: 目标机 Blender 内运行：
        blender -b -P 引擎/build_scene.py -- --config 引擎/shot_11.json --stage synthetic --out D:\...\11_终章_试片
[PROTOCOL]:
  - 坐标：以首相机点为原点，+X=东、+Y=北；1 BU=1m；高程夸张 2.5。
  - GES tilt：0=垂直俯瞰，90=平视；Blender 相机 rotation_euler=(radians(tilt), 0, radians(-heading))。
  - 相机 clip_end 必须放大（默认 1000 会裁掉地形）。
  - 合成地形只用 Clouds+Displace，不逐点写 fBm；真 DEM 走 --stage dem + QGIS 导出的 16-bit PNG。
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


def create_route_objects(scene, cfg, places, terrain_obj):
    highlight = cfg["route"]["highlight"]
    lon0, lat0 = cfg["cam"][0]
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
    cam_data.lens = cfg["camera"]["lens_mm"]
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = cfg["camera"]["sensor_mm"]
    cam_data.clip_start = cfg["camera"]["clip_start"]
    cam_data.clip_end = cfg["camera"]["clip_end"]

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
    places = shotlib.parse_master(os.path.join(project_root, "蒙古大迂回_三路路线.kml"))
    extent, center = terrain_extent(cfg)
    if args.stage == "dem":
        terrain = create_dem_terrain(scene, cfg, args.heightmap, extent, center)
    else:
        terrain = create_synthetic_terrain(scene, cfg, extent, center)
    create_route_objects(scene, cfg, places, terrain)
    create_marker(scene, cfg, terrain)
    create_camera(scene, cfg, terrain)
    clear_terrain_cache()

    if args.frames:
        frames = [int(value) for value in args.frames.split(",") if value.strip()]
        render_stills(scene, frames, os.path.join(args.out, "preview"))
    if args.render:
        render_animation(scene, args.out)
    print(f"OK stage={args.stage} extent={extent:.0f}m center=({center[0]:.0f},{center[1]:.0f})")


if __name__ == "__main__":
    main()
