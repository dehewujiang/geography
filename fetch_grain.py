# -*- coding: utf-8 -*-
r"""
fetch_grain.py — 粮库单件下载小工具（公开直链，原名入库）
[INPUT]: --url 直链 + --dest 粮库内目标文件夹 + --name 落名（默认取链接尾巴）；
         --version 版本字 + --source 来源字 + --attribution 标注原文 + --coverage 覆盖范围
[OUTPUT]: 目标文件夹下的原文件（断点续传：已存在跳过）；标准输出打印 manifest 账本草稿一行
[POS]: 项目根目录工具脚本；fetch_dem 管高程单块、fetch_aws_dem 管高程批量，本脚本管其他单件（地名/水系/字体）
[PROTOCOL]: 纯标准库；默认只计划不下载（不加 --fetch 不碰网）；原名不动；失败重试 3 次，纯海 404 类照直说
用法：
    python fetch_grain.py --url "http://.../CN.zip" --dest "D:/数字资产/粮库_军事密码/GeoNames_中国" --dry-run
    python fetch_grain.py --url "http://.../CN.zip" --dest ".../GeoNames_中国" --version "..." --source "..." --attribution "..." --coverage "..." --fetch
"""
import argparse
import datetime
import os
import sys
import urllib.error
import urllib.request

DEFAULT_GRAIN_ROOT = r"D:\数字资产\粮库_军事密码"


def main(argv=None):
    ap = argparse.ArgumentParser(description="粮库单件下载（默认只计划不下载）")
    ap.add_argument("--url", required=True)
    ap.add_argument("--dest", required=True, help="粮库内目标文件夹")
    ap.add_argument("--name", default=None)
    ap.add_argument("--version", default="")
    ap.add_argument("--source", default="")
    ap.add_argument("--attribution", default="")
    ap.add_argument("--coverage", default="")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    name = args.name or args.url.rstrip("/").split("/")[-1].split("?")[0]
    path = os.path.join(args.dest, name)
    today = datetime.date.today().isoformat()
    draft = "%s｜%s｜%s｜%s｜%s｜%s｜单件" % (
        name, args.version, today, args.source, args.attribution, args.coverage)
    print("[计划] 落点：%s" % path)
    print("[计划] 账本草稿：%s" % draft)
    if not args.fetch:
        print("[计划] 未下载（要真下请加 --fetch）")
        return 0
    if os.path.exists(path):
        print("已存在不重下：%s" % path)
        return 0
    os.makedirs(args.dest, exist_ok=True)
    tmp = path + ".part"
    last = None
    for _ in range(3):
        try:
            req = urllib.request.Request(
                args.url, headers={"User-Agent": "geography-fetch-grain/1.0"})
            with urllib.request.urlopen(req, timeout=180) as resp:
                want = resp.getheader("Content-Length")
                want = int(want) if want and want.isdigit() else None
                got = 0
                with open(tmp, "wb") as fw:
                    while True:
                        chunk = resp.read(1024 * 256)
                        if not chunk:
                            break
                        fw.write(chunk)
                        got += len(chunk)
                if want is not None and got != want:
                    raise IOError("半截包：要 %d 实 %d" % (want, got))
            os.replace(tmp, path)
            print("落袋：%s（%d 字节%s）" % (
                path, os.path.getsize(path),
                "，对上" if want is None or os.path.getsize(path) == want else ""))
            print(draft)
            return 0
        except Exception as e:  # noqa: BLE001 - 记下原因，重试或认栽
            last = e
    try:
        if os.path.exists(tmp):
            os.remove(tmp)
    except OSError:
        pass
    print("下载失败：%s" % last, file=sys.stderr)
    return 4


if __name__ == "__main__":
    sys.exit(main())
