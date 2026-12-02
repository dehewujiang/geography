# -*- coding: utf-8 -*-
r"""
导出镜头参数.py — 从 make_video_assets.py 的 CLIPS 表导出 Blender 用的 shot_11.json

[INPUT]: ../make_video_assets.py 的 CLIPS（默认 11_终章）；母版 KML（仅当 cam 是路线名时）
[OUTPUT]: 引擎/shot_11.json
[POS]: 工具箱；参数唯一来源仍是 make_video_assets.py，本脚本只读导出，不改原表。
"""
import argparse
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import make_video_assets as mva  # noqa: E402


def find_clip(base_name):
    for clip in mva.CLIPS:
        if clip["base"] == base_name:
            return clip
    raise SystemExit(f"CLIPS 里没有 {base_name}")


def main():
    parser = argparse.ArgumentParser(description="导出 11_终章镜头参数给 Blender")
    parser.add_argument("--clip", default="11_终章")
    parser.add_argument("--out", default=os.path.join(BASE, "引擎", "shot_11.json"))
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--frames", type=int, default=300, help="10 秒 × 30fps")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    args = parser.parse_args()

    clip = find_clip(args.clip)
    if isinstance(clip["cam"], str):
        places = mva.parse_master()
        cam = mva.pm(places, clip["cam"])["coords"]
    else:
        cam = [list(p) for p in clip["cam"]]

    alts = mva.clip_alts(clip, len(cam))
    tilts = mva.clip_tilts(clip, len(cam))

    data = {
        "base": clip["base"],
        "cam": cam,
        "alts": alts,
        "tilts": tilts,
        "source_dur_frames": clip["dur"],
        "source_fps": 30,
        "fps": args.fps,
        "frames": args.frames,
        "width": args.width,
        "height": args.height,
        "exaggeration": 2.5,
        "terrain": {
            "mode": "synthetic",
            "subdiv": 512,
            "noise_scale": 200000.0,
            "noise_depth": 4,
            "displace_strength": 12000.0,
        },
        "dem": {
            "min_m": 0.0,
            "max_m": 8000.0,
        },
        "route": {
            "highlight": ["金牛道", "米仓道"],
            "bevel_depth": 350.0,
            "z_offset": 600.0,
        },
        "marker": {
            "name": "钓鱼城",
            "lon": 106.36,
            "lat": 29.96,
            "radius": 8000.0,
            "pin_height": 30000.0,
        },
        "camera": {
            "lens_mm": 35.0,
            "sensor_mm": 24.0,
            "clip_start": 1000.0,
            "clip_end": 5000000.0,
        },
        "render": {
            "engine": "auto",
            "samples": 16,
            "format": "PNG",
            "color_mode": "RGBA",
            "color_depth": "8",
            "compression": 15,
        },
    }

    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"OK {args.clip}: {len(cam)} 个相机点 -> {out}")


if __name__ == "__main__":
    main()
