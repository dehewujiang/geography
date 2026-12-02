# -*- coding: utf-8 -*-
r"""
verify_slice.py — 校验 10 秒竖屏试片规格

[INPUT]: --video 11_终章_10s.mp4；可选 --json-out 保存 ffprobe 原始结果
[OUTPUT]: 控制台 PASS/FAIL；退出码 0=全过
[POS]: 目标机或本机均可（需 ffprobe 在 PATH）。
"""
import argparse
import json
import subprocess
import sys


def ffprobe_stream(path):
    command = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries",
        "stream=width,height,r_frame_rate,nb_frames,duration,codec_name,pix_fmt",
        "-of", "json", path,
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SystemExit(f"ffprobe 失败：{result.stderr.strip()}")
    streams = json.loads(result.stdout).get("streams", [])
    if not streams:
        raise SystemExit("ffprobe 没有返回视频流")
    return streams[0]


def main():
    parser = argparse.ArgumentParser(description="校验 1080x1920 / 30fps / 10s / 300 帧")
    parser.add_argument("--video", required=True)
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--expect-frames", type=int, default=300)
    parser.add_argument("--expect-seconds", type=float, default=10.0)
    parser.add_argument("--expect-codec", default="h264")
    parser.add_argument("--expect-pix-fmt", default="yuv420p")
    args = parser.parse_args()

    stream = ffprobe_stream(args.video)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(stream, f, ensure_ascii=False, indent=2)

    try:
        frames = int(stream.get("nb_frames", 0))
    except (TypeError, ValueError):
        frames = 0
    try:
        duration = float(stream.get("duration", 0.0))
    except (TypeError, ValueError):
        duration = 0.0

    checks = [
        ("宽度 1080", stream.get("width") == 1080),
        ("高度 1920", stream.get("height") == 1920),
        ("帧率 30/1", stream.get("r_frame_rate") == "30/1"),
        ("帧数 %d" % args.expect_frames, frames == args.expect_frames),
        ("时长 %.2fs" % args.expect_seconds, abs(duration - args.expect_seconds) <= 0.1),
        ("编码 %s" % args.expect_codec, stream.get("codec_name") == args.expect_codec),
        ("像素格式 %s" % args.expect_pix_fmt, stream.get("pix_fmt") == args.expect_pix_fmt),
    ]

    print(f"video: {args.video}")
    print(f"actual: {stream}")
    all_pass = True
    for label, passed in checks:
        print(("PASS" if passed else "FAIL"), label)
        all_pass = all_pass and passed
    print("RESULT:", "PASS" if all_pass else "FAIL")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
