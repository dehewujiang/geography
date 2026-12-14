# -*- coding: utf-8 -*-
r"""
verify_geometry.py — 校验 build_scene.py 的几何正确性（2026-12-03 新增）

[INPUT]: --config 引擎/shot_XX.json；--check 同目录下 build_scene.py 产出的 geometry_check.json
[OUTPUT]: 控制台 PASS/FAIL；退出码 0=全过
[POS]: 本机或目标机均可（纯标准库 + shotlib，不依赖 bpy，可脱离 Blender 单独运行）。
[定位]: 补"容器规格层（verify_slice.py）→(真空)→语义呈现层（video-review skill）"中间那段——
       检查渲染出的相机/路线几何是否真的对应 shot JSON 声明的坐标和参数，而不是只看视频容器对不对。
[边界]: 只核对 build_scene.py 已写出的几何字段（相机投影类型/ortho_scale/首尾帧位置朝向、
       路线生长关键帧走向）；不判断画面好不好看——那是 video-review skill 的职责，不在这里重复。
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shotlib  # noqa: E402

LOC_TOLERANCE_M = 1.0       # 局部坐标容差：浮点误差量级，不是测量误差
FRAME_TOLERANCE = 0.05      # 关键帧时间容差
HEADING_TOLERANCE_DEG = 0.1
BEVEL_TOLERANCE = 1e-4


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_camera(cfg, actual_camera, checks):
    camera_cfg = cfg["camera"]
    expect_projection = "ORTHO" if camera_cfg.get("projection", "perspective") == "ortho" else "PERSP"
    actual_projection = actual_camera.get("projection")
    checks.append((f"相机投影类型 = {expect_projection}", actual_projection == expect_projection))

    if expect_projection == "ORTHO":
        ortho_scale = actual_camera.get("ortho_scale")
        checks.append(("ortho_scale 已写入且 > 0", isinstance(ortho_scale, (int, float)) and ortho_scale > 0))

    cam_points = cfg["cam"]
    lon0, lat0 = cam_points[0]
    heads = shotlib.heading_sequence(cam_points)
    times = shotlib.sample_times(cam_points, cfg["frames"])
    actual_keyframes = actual_camera.get("keyframes", [])
    checks.append((f"相机关键帧数 = {len(cam_points)}", len(actual_keyframes) == len(cam_points)))

    for index, (lon, lat) in enumerate(cam_points):
        if index >= len(actual_keyframes):
            break
        expect_x, expect_y = shotlib.local_xy(lon, lat, lon0, lat0)
        expect_frame = 1.0 + times[index] * (cfg["frames"] - 1)
        actual = actual_keyframes[index]
        actual_loc = actual.get("location", [None, None, None])
        dx = abs(actual_loc[0] - expect_x) if actual_loc[0] is not None else float("inf")
        dy = abs(actual_loc[1] - expect_y) if actual_loc[1] is not None else float("inf")
        checks.append((f"相机点{index} 局部XY落在母版坐标换算范围内(±{LOC_TOLERANCE_M}m)",
                        dx <= LOC_TOLERANCE_M and dy <= LOC_TOLERANCE_M))
        checks.append((f"相机点{index} 关键帧时间匹配里程分配(±{FRAME_TOLERANCE}帧)",
                        abs(actual.get("frame", -999) - expect_frame) <= FRAME_TOLERANCE))
        expect_heading = heads[index]
        actual_heading = actual.get("expect_heading_deg")
        if actual_heading is not None:
            diff = abs((actual_heading - expect_heading + 180) % 360 - 180)
            checks.append((f"相机点{index} 朝向角与母版路径一致(±{HEADING_TOLERANCE_DEG}°)",
                            diff <= HEADING_TOLERANCE_DEG))


def check_routes_grow(cfg, actual_routes_grow, checks):
    grow_cfg = cfg.get("route", {}).get("grow", {})
    if not grow_cfg:
        checks.append(("route.grow 未配置时不应产出生长记录", len(actual_routes_grow) == 0))
        return
    for entry in actual_routes_grow:
        name = entry.get("name", "?")
        at_start = entry.get("bevel_factor_end_at_start")
        at_end = entry.get("bevel_factor_end_at_end")
        checks.append((f"路线「{name}」起始帧 bevel_factor_end ≈ 0", abs((at_start or 0) - 0.0) <= BEVEL_TOLERANCE))
        checks.append((f"路线「{name}」结束帧 bevel_factor_end ≈ 1", abs((at_end or 0) - 1.0) <= BEVEL_TOLERANCE))
        matched = any(keyword in name for keyword in grow_cfg)
        checks.append((f"路线「{name}」的生长配置能在 shot JSON 的 route.grow 中找到对应关键字", matched))


def main():
    parser = argparse.ArgumentParser(description="校验 build_scene.py 渲染出的几何是否对应 shot JSON 声明的坐标/参数")
    parser.add_argument("--config", required=True, help="shot_XX.json 路径（期望值来源）")
    parser.add_argument("--check", required=True, help="build_scene.py 产出的 geometry_check.json 路径（实际值）")
    args = parser.parse_args()

    cfg = load_json(args.config)
    actual = load_json(args.check)

    checks = []
    check_camera(cfg, actual.get("camera", {}), checks)
    check_routes_grow(cfg, actual.get("routes_grow", []), checks)

    print(f"config: {args.config}")
    print(f"check:  {args.check}")
    all_pass = True
    for label, passed in checks:
        print(("PASS" if passed else "FAIL"), label)
        all_pass = all_pass and passed
    print("RESULT:", "PASS" if all_pass else "FAIL")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
