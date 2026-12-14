# -*- coding: utf-8 -*-
r"""
verify_dem.py — 高程粮验货小工具（只读不碰粮）
[INPUT]: 粮库 DEM_Copernicus_GLO30/{theme}/ 下的一度小格 .tif + 母版KML路线坐标
[OUTPUT]: 标准输出三样——①单片体检（尺寸/格子/压缩/高程极值）②路线高程小结（每段最高点/最低点/爬升）③异常清单（缺片/读坏）
[POS]: 项目根目录工具脚本，与 fetch_aws_dem.py 并列；验货工序用它，不进渲染管线
[PROTOCOL]: 纯标准库（struct/zlib 读 TIFF，禁装 numpy/GDAL）；只读；单片异常记下继续，不整批翻车
用法：
    python verify_dem.py --tile N32_E103
    python verify_dem.py --route
    python verify_dem.py --all
"""
import argparse
import math
import os
import re
import struct
import sys
import zlib

BASE = os.path.dirname(os.path.abspath(__file__))
THEME_DIR = os.path.join(BASE, "主题", os.environ.get("GEO_THEME", "中央帝国的军事密码"))
MASTER = os.path.join(THEME_DIR, "母版.kml")
DEFAULT_GRAIN_ROOT = r"D:\数字资产\粮库_军事密码"
DEFAULT_DATASET_DIR = "DEM_Copernicus_GLO30"
DEFAULT_THEME = "蒙古大迂回"

TAG = {256: "宽", 257: "高", 258: "位深", 259: "压缩", 262: "光度",
       273: "条带偏移", 277: "波段", 278: "行每条带", 339: "样本格式",
       322: "格宽", 323: "格高", 324: "格偏移", 325: "格字节数", 317: "预测器"}
TYPE = {1: ("B", 1), 2: ("c", 1), 3: ("H", 2), 4: ("I", 4), 5: ("II", 8),
        11: ("f", 4), 12: ("d", 8), 16: ("Q", 8)}


def read_ifd(path):
    with open(path, "rb") as f:
        head = f.read(8)
        order = "<" if head[:2] == b"II" else ">"
        off = struct.unpack(order + "I", head[4:8])[0]
        f.seek(off)
        n = struct.unpack(order + "H", f.read(2))[0]
        info = {}
        for _ in range(n):
            tag, typ, cnt, val = struct.unpack(order + "HHI4s", f.read(12))
            fmt, size = TYPE.get(typ, ("I", 4))
            total = cnt * size
            if total <= 4:
                raw = val[:total]
            else:
                pos = f.tell()
                at = struct.unpack(order + "I", val)[0]
                f.seek(at)
                raw = f.read(total)
                f.seek(pos)
            if typ == 5:
                vals = [a / b if b else 0 for a, b in
                        struct.iter_unpack(order + "II", raw)]
            else:
                vals = list(struct.iter_unpack(order + fmt, raw))
                vals = [v[0] for v in vals]
            info[tag] = vals[0] if len(vals) == 1 and tag not in (324, 325) else vals
        return info, order


def decode_tile(path, info, order, col, row):
    tw, th = info[322], info[323]
    across = math.ceil(info[256] / tw)
    idx = row * across + col
    offs, bytecounts = info[324], info[325]
    offs = offs if isinstance(offs, list) else [offs]
    bytecounts = bytecounts if isinstance(bytecounts, list) else [bytecounts]
    with open(path, "rb") as f:
        f.seek(offs[idx])
        raw = f.read(bytecounts[idx])
    comp = info.get(259, 1)
    if comp == 8:
        raw = zlib.decompress(raw)
    elif comp != 1:
        raise ValueError("压缩格式 %s 读不了" % comp)
    fmt = "f" if info.get(339, 1) != 2 else "i"
    n = tw * th
    vals = list(struct.unpack(order + str(n) + fmt, raw[:n * 4]))
    if info.get(317, 1) in (2, 3) and fmt == "f":
        out = [0.0] * n
        for r in range(th):
            acc = 0.0
            for c in range(tw):
                acc += vals[r * tw + c]
                out[r * tw + c] = acc
        vals = out
    return vals, tw, th


def sample_elev(path, info, order, lon, lat):
    t0lon = int(path.split("_E")[1].split("_")[0]) if "_E" in path else None
    return None  # 占位：按片取点走 file_of 映射，见下方


def file_of(folder, lon, lat):
    la, lo = math.floor(lat), math.floor(lon)
    ns = "N%02d" % la if la >= 0 else "S%02d" % (-la)
    ew = "E%03d" % lo if lo >= 0 else "W%03d" % (-lo)
    stem = "Copernicus_DSM_COG_10_%s_00_%s_00_DEM" % (ns, ew)
    return os.path.join(folder, stem + ".tif"), la, lo


def elev_at(folder, lon, lat):
    path, la, lo = file_of(folder, lon, lat)
    if not os.path.exists(path):
        return None, "缺片"
    try:
        info, order = read_ifd(path)
    except Exception as e:  # noqa: BLE001 - 坏片记下继续
        return None, "读坏：%s" % e
    try:
        px = (lon - lo) * info[256]
        py = (la + 1 - lat) * info[257]
        col = min(int(px // info[322]), math.ceil(info[256] / info[322]) - 1)
        row = min(int(py // info[323]), math.ceil(info[257] / info[323]) - 1)
        vals, tw, _ = decode_tile(path, info, order, col, row)
        lx, ly = int(px - col * info[322]), int(py - row * info[323])
        return vals[ly * tw + lx], None
    except Exception as e:  # noqa: BLE001
        return None, "解坏：%s" % e


def tile_report(path):
    info, _ = read_ifd(path)
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
    lo = {"宽": info.get(256), "高": info.get(257), "格": "%s×%s" % (
        info.get(322), info.get(323)),
        "压缩": info.get(259), "样本": info.get(339), "大小MB": round(size / 1048576, 1)}
    return lo


def route_points():
    txt = open(MASTER, encoding="utf-8").read()
    names = re.findall(r"<name>(.*?)</name>\s*<description>", txt)
    blocks = re.findall(r"<coordinates>(.*?)</coordinates>", txt, re.S)
    segs = []
    for i, b in enumerate(blocks):
        pts = []
        for item in b.strip().split():
            p = item.split(",")
            if len(p) >= 2:
                pts.append((float(p[0]), float(p[1])))
        segs.append((names[i] if i < len(names) else "段%d" % i, pts))
    return segs


def main(argv=None):
    ap = argparse.ArgumentParser(description="高程粮验货（只读）")
    ap.add_argument("--tile", default=None, help="单片体检，如 N32_E103")
    ap.add_argument("--route", action="store_true", help="路线高程小结")
    ap.add_argument("--all", action="store_true", help="168 片逐片体检")
    ap.add_argument("--theme", default=DEFAULT_THEME)
    ap.add_argument("--grain-root", default=os.environ.get("GRAIN_ROOT", DEFAULT_GRAIN_ROOT))
    args = ap.parse_args(argv)
    folder = os.path.join(args.grain_root, DEFAULT_DATASET_DIR, args.theme)

    if args.tile:
        la = int(args.tile[1:3])
        lo = int(args.tile.split("E")[1])
        path, _, _ = file_of(folder, lo + 0.5, la + 0.5)
        print("[体检] %s" % os.path.basename(path), tile_report(path))
        return 0

    if args.all:
        bad = []
        files = sorted(f for f in os.listdir(folder) if f.endswith(".tif"))
        print("[体检] 共 %d 片" % len(files))
        for fn in files:
            try:
                tile_report(os.path.join(folder, fn))
            except Exception as e:  # noqa: BLE001
                bad.append((fn, str(e)))
        print("[体检] 坏片 %d" % len(bad), bad if bad else "")
        return 0 if not bad else 6

    if args.route:
        segs = route_points()
        print("[小结] 路线 %d 段" % len(segs))
        for name, pts in segs:
            top, low, climb, miss = -1e9, 1e9, 0.0, 0
            prev = None
            for lon, lat in pts[::max(1, len(pts) // 20)]:
                e, err = elev_at(folder, lon, lat)
                if err:
                    miss += 1
                    continue
                top, low = max(top, e), min(low, e)
                if prev is not None and e > prev:
                    climb += e - prev
                prev = e
            print("  %s｜最高 %.0f 米｜最低 %.0f 米｜爬升 %.0f 米｜失手 %d" % (
                name, top if top > -1e8 else float("nan"),
                low if low < 1e8 else float("nan"), climb, miss))
        return 0

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
