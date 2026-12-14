# -*- coding: utf-8 -*-
r"""
fetch_aws_dem.py — Copernicus DEM 批量下载小工具（AWS 公开数据，免钥匙）
[INPUT]: 蒙古大迂回_三路路线.kml（只读，取全部路线坐标算走廊格子）+ --margin 走廊外扩度数
[OUTPUT]: 粮库真身 DEM_Copernicus_GLO30/{theme}/ 下的一度小格 .tif（原名不动，断点续传：已存在跳过）；
          标准输出打印 manifest 账本草稿（批量一节 + 格子总数），由 AI 记入正式账本
[POS]: 项目根目录工具脚本，与 fetch_dem.py 并列；fetch_dem 管单块试水（OpenTopography），本脚本管批量补齐（AWS 保底）
[PROTOCOL]: 纯标准库（禁装 numpy 等）；默认只计划不下载（不加 --fetch 不碰网）；
         公开桶无需钥匙；纯海格子 404=正常跳过；单格失败重试 3 次仍败就记下继续，不整批翻车
用法：
    python fetch_aws_dem.py --dry-run
    python fetch_aws_dem.py --fetch
    python fetch_aws_dem.py --fetch --margin 0.5
"""
import argparse
import datetime
import math
import os
import re
import sys
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
THEME_DIR = os.path.join(BASE, "主题", os.environ.get("GEO_THEME", "中央帝国的军事密码"))
MASTER = os.path.join(THEME_DIR, "母版.kml")
DEFAULT_GRAIN_ROOT = r"D:\数字资产\粮库_军事密码"
DEFAULT_DATASET_DIR = "DEM_Copernicus_GLO30"
DEFAULT_THEME = "蒙古大迂回"
ATTRIBUTION = "高程: Copernicus DEM GLO-30 (ESA)"
SOURCE = "copernicus-dem-30m.s3.amazonaws.com（AWS公开数据）"
VERSION = "copernicus-dem-30m 2021（AWS保底）"


def tile_name(lat, lon):
    ns = "N%02d" % lat if lat >= 0 else "S%02d" % (-lat)
    ew = "E%03d" % lon if lon >= 0 else "W%03d" % (-lon)
    stem = "Copernicus_DSM_COG_10_%s_00_%s_00_DEM" % (ns, ew)
    return stem + ".tif", stem


def tile_url(lat, lon):
    fname, stem = tile_name(lat, lon)
    return "https://copernicus-dem-30m.s3.amazonaws.com/%s/%s" % (stem, fname)


def hav_km(a, b):
    dlon = math.radians(b[0] - a[0])
    dlat = math.radians(b[1] - a[1])
    h = (math.sin(dlat / 2) ** 2 + math.cos(math.radians(a[1])) *
         math.cos(math.radians(b[1])) * math.sin(dlon / 2) ** 2)
    return 12742.0 * math.asin(math.sqrt(max(0.0, min(1.0, h))))


def corridor_tiles(kml_path, margin):
    with open(kml_path, "r", encoding="utf-8") as f:
        txt = f.read()
    pts = []
    for block in re.findall(r"<coordinates>(.*?)</coordinates>", txt, re.S):
        for item in block.strip().split():
            p = item.split(",")
            if len(p) >= 2:
                pts.append((float(p[0]), float(p[1])))
    if not pts:
        raise ValueError("母版里没读到坐标")
    # 先按约 5km 步长加密再算格子：直线长腿中间的格子不能漏（S1 空白补丁）
    dense = [pts[0]]
    for i in range(1, len(pts)):
        d = hav_km(pts[i - 1], pts[i])
        n = max(1, int(d // 5.0))
        for k in range(1, n + 1):
            t = k / (n + 1)
            dense.append((pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * t,
                          pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * t))
        dense.append(pts[i])
    pts = dense
    steps = int(math.ceil(margin)) + 1
    tiles = set()
    for lon, lat in pts:
        for dlon in range(-steps, steps + 1):
            for dlat in range(-steps, steps + 1):
                tlon = math.floor(lon + dlon * margin / steps)
                tlat = math.floor(lat + dlat * margin / steps)
                tiles.add((tlon, tlat))
    return sorted(tiles), pts


def download_one(url, path, timeout=180, tries=3):
    if os.path.exists(path):
        return "skip"
    tmp = path + ".part"
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "geography-fetch-aws-dem/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp, \
                    open(tmp, "wb") as fw:
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    fw.write(chunk)
            os.replace(tmp, path)
            return "ok"
        except urllib.error.HTTPError as e:
            if getattr(e, "code", None) == 404:
                return "sea"
            last = e
        except Exception as e:  # noqa: BLE001 - 超时断线都记下继续下一格
            last = e
    try:
        if os.path.exists(tmp):
            os.remove(tmp)
    except OSError:
        pass
    print("单格失败（已跳过）：%s｜%s" % (os.path.basename(path), last))
    return "fail"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Copernicus DEM 批量下载（默认只计划不下载）")
    ap.add_argument("--theme", default=DEFAULT_THEME)
    ap.add_argument("--margin", type=float, default=1.0,
                    help="走廊外扩度数，默认 1.0")
    ap.add_argument("--grain-root", default=os.environ.get("GRAIN_ROOT", DEFAULT_GRAIN_ROOT))
    ap.add_argument("--fetch", action="store_true", help="加了才真下载；不加=只打印计划")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划（默认行为）")
    args = ap.parse_args(argv)

    tiles, pts = corridor_tiles(MASTER, args.margin)
    folder = os.path.join(args.grain_root, DEFAULT_DATASET_DIR, args.theme)
    print("[计划] 路线点：%d｜走廊格：%d｜外扩：%s 度" % (len(pts), len(tiles), args.margin))
    print("[计划] 落点：%s" % folder)
    lons = [t[0] for t in tiles]
    lats = [t[1] for t in tiles]
    print("[计划] 经度 %d~%d｜纬度 %d~%d" % (min(lons), max(lons), min(lats), max(lats)))
    today = datetime.date.today().isoformat()
    print("[计划] 账本草稿：DEM批量%d片｜%s｜%s｜%s｜%s｜东西%d~%d南北%d~%d｜批量" % (
        len(tiles), VERSION, today, SOURCE, ATTRIBUTION,
        min(lons), max(lons), min(lats), max(lats)))
    if not args.fetch:
        print("[计划] 未下载（要真下请加 --fetch；公开桶无需钥匙）")
        return 0

    os.makedirs(folder, exist_ok=True)
    stat = {"ok": 0, "skip": 0, "sea": 0, "fail": 0}
    for i, (lon, lat) in enumerate(tiles, 1):
        fname, _ = tile_name(lat, lon)
        r = download_one(tile_url(lat, lon), os.path.join(folder, fname))
        stat[r] += 1
        if i % 10 == 0 or i == len(tiles):
            print("[进度] %d/%d｜新下 %d｜已有 %d｜纯海 %d｜失败 %d" % (
                i, len(tiles), stat["ok"], stat["skip"], stat["sea"], stat["fail"]))
    print("[收工] 新下 %d｜已有 %d｜纯海 %d｜失败 %d" % (
        stat["ok"], stat["skip"], stat["sea"], stat["fail"]))
    return 0 if stat["fail"] == 0 else 5


if __name__ == "__main__":
    sys.exit(main())
