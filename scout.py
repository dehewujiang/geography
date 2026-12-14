# -*- coding: utf-8 -*-
r"""
scout.py — 勘景引擎 v2 + 地理摘要 v1（机器产，导演取舍）
[INPUT]: 母版KML（10 条路线）+ 粮库 DEM（168 片）+ HydroRIVERS 亚洲解包 + GeoNames CN.zip（峰名待接）
[OUTPUT]: 分集/11_终章/地理摘要.md（每段：距离/最高/最低/最陡/急弯/跨河）+
          分集/11_终章/勘景报告.md（候选景编号/险值四件/排名/可拍角度）
[POS]: 项目根目录工具脚本；design-loop 第0步的两页双产，LLM 只收货不插手
[PROTOCOL]: 纯标准库 + 本机 QGIS 的尺（gdallocationinfo/ogr2ogr 子进程；若换机器没装则停下报缺，不硬算）；
         取数只读；滑窗步进 1.5km；坡度=爬升/水平；险值=起伏×坡度%×陡长（离线贴线记0，off-route 山峰待 GeoNames 峰名接入后 v2）；
         天时注 ERA5 未接记待补；事实编号链人工链（机器硬链易错，留空不编）
用法：
    python scout.py --out "分集/11_终章"
"""
import argparse
import math
import os
import re
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
THEME_DIR = os.path.join(BASE, "主题", os.environ.get("GEO_THEME", "中央帝国的军事密码"))
MASTER = os.path.join(THEME_DIR, "母版.kml")
GRAIN = os.environ.get("GRAIN_ROOT", r"D:\数字资产\粮库_军事密码")
DEM_DIR = os.path.join(GRAIN, "DEM_Copernicus_GLO30", "蒙古大迂回")
RIVER_SHP = os.path.join(
    GRAIN, "HydroRIVERS", "HydroRIVERS_v10_as",
    "HydroRIVERS_v10_as_shp", "HydroRIVERS_v10_as.shp")
QBIN = r"C:\Program Files\QGIS 3.10\bin"
LI = os.path.join(QBIN, "gdallocationinfo.exe")
MERGE = os.path.join(QBIN, "ogr2ogr.exe")


def hav_km(a, b):
    from math import radians, sin, cos, asin, sqrt
    lo1, la1, lo2, la2 = map(radians, (a[0], a[1], b[0], b[1]))
    d = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 12742.0 * asin(sqrt(d))


def routes():
    txt = open(MASTER, encoding="utf-8").read()
    out = []
    for pm in re.findall(r"<Placemark>(.*?)</Placemark>", txt, re.S):
        nm = re.search(r"<name>(.*?)</name>", pm).group(1)
        b = re.search(r"<coordinates>(.*?)</coordinates>", pm, re.S)
        if "<LineString>" not in pm:
            continue
        pts = [(float(p.split(",")[0]), float(p.split(",")[1]))
               for p in b.group(1).strip().split()]
        out.append((nm, pts))
    return out


def tile_of(lon, lat):
    la, lo = math.floor(lat), math.floor(lon)
    ns = "N%02d" % la if la >= 0 else "S%02d" % (-la)
    ew = "E%03d" % lo if lo >= 0 else "W%03d" % (-lo)
    return os.path.join(
        DEM_DIR, "Copernicus_DSM_COG_10_%s_00_%s_00_DEM.tif" % (ns, ew))


def elev(lon, lat):
    for d in (0.0, 0.0003):
        try:
            r = subprocess.run(
                [LI, "-geoloc", "-valonly", tile_of(lon, lat + d),
                 repr(lon), repr(lat + d)],
                capture_output=True, timeout=120)
            v = float(r.stdout.decode().strip().split()[0])
            if v > -1000:
                return v
        except Exception:  # noqa: BLE001 - 单点失手记缺，继续走
            pass
    return None


def densify(pts, step_km=1.5):
    out = [pts[0]]
    for i in range(1, len(pts)):
        d = hav_km(pts[i - 1], pts[i])
        n = max(1, int(d // step_km))
        for k in range(1, n + 1):
            t = k / (n + 1)
            out.append((pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * t,
                        pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * t))
        out.append(pts[i])
    return out


def turn_deg(a, b, c):
    import math as m
    v1 = (b[0] - a[0], b[1] - a[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    n1 = m.hypot(*v1) or 1e-9
    n2 = m.hypot(*v2) or 1e-9
    cosv = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
    return m.degrees(m.acos(cosv))


def main(argv=None):
    ap = argparse.ArgumentParser(description="勘景引擎v2+地理摘要v1")
    ap.add_argument("--out", default=os.path.join(THEME_DIR, "分集", "11_终章"))
    args = ap.parse_args(argv)
    for tool in (LI, MERGE):
        if not os.path.exists(tool):
            print("缺尺：%s，先停" % tool)
            return 12

    segs = routes()
    print("[勘景] 路线 %d 段" % len(segs))
    summary, cands = [], []
    for name, pts in segs:
        ds = densify(pts)
        es = [elev(lon, lat) for lon, lat in ds]
        pairs = [(p, e) for p, e in zip(ds, es) if e is not None]
        if len(pairs) < 3:
            summary.append((name, 0, None, None, 0, 0, 0))
            continue
        dist = sum(hav_km(pairs[i][0], pairs[i + 1][0]) for i in range(len(pairs) - 1))
        top = max(e for _, e in pairs)
        low = min(e for _, e in pairs)
        steep, turn = 0.0, 0.0
        for i in range(1, len(pairs)):
            dd = hav_km(pairs[i - 1][0], pairs[i][0]) or 1e-6
            steep = max(steep, abs(pairs[i][1] - pairs[i - 1][1]) / (dd * 1000.0) * 100.0)
        for i in range(1, len(pairs) - 1):
            turn = max(turn, turn_deg(pairs[i - 1][0], pairs[i][0], pairs[i + 1][0]))
        # 滑窗 6km 找陡簇 → 候选景
        win, hot = [], []
        W = 4
        for i in range(len(pairs) - W):
            seg = pairs[i:i + W + 1]
            dd = sum(hav_km(seg[j][0], seg[j + 1][0]) for j in range(W)) or 1e-6
            rise = max(e for _, e in seg) - min(e for _, e in seg)
            grade = sum(max(0.0, seg[j + 1][1] - seg[j][1]) for j in range(W)) / (dd * 1000.0) * 100.0
            win.append((rise, grade, dd))
            if grade >= 8.0 and rise >= 300.0:
                hot.append(i)
        # 并簇
        clusters = []
        for i in hot:
            if clusters and i - clusters[-1][-1] <= 2:
                clusters[-1].append(i)
            else:
                clusters.append([i])
        for ci, cl in enumerate(clusters):
            seg = pairs[cl[0]:cl[-1] + W + 1]
            dd = sum(hav_km(seg[j][0], seg[j + 1][0]) for j in range(len(seg) - 1)) or 1e-6
            rise = max(e for _, e in seg) - min(e for _, e in seg)
            climb = sum(max(0.0, seg[j + 1][1] - seg[j][1]) for j in range(len(seg) - 1))
            grade = climb / (dd * 1000.0) * 100.0
            danger = rise * grade * dd  # 离线贴线记0（见头）
            mid = seg[len(seg) // 2][0]
            cands.append((danger, name, ci, mid, rise, grade, dd,
                          max(e for _, e in seg)))
        summary.append((name, dist, top, low, steep, turn, len(pairs)))
        print("[勘景] %s｜点%d｜最高%s" % (
            name, len(pairs), ("%.0f" % top) if top is not None else "无"))

    cands.sort(reverse=True)
    # 跨河：走廊裁出小河表再数相交（一次裁剪，多段复用）
    lons = [p[0] for _, pts in segs for p in pts]
    lats = [p[1] for _, pts in segs for p in pts]
    clip = os.path.join(os.environ.get("TEMP", BASE), "scout_rivers.shp")
    subprocess.run([MERGE, "-spat",
                    str(min(lons) - 0.5), str(min(lats) - 0.5),
                    str(max(lons) + 0.5), str(max(lats) + 0.5),
                    clip, RIVER_SHP],
                   capture_output=True, timeout=600)

    def seg_cross(name, pts):
        try:
            r = subprocess.run(
                [os.path.join(QBIN, "ogrinfo.exe"), "-al", "-so",
                 "-spat", str(min(p[0] for p in pts) - 0.1),
                 str(min(p[1] for p in pts) - 0.1),
                 str(max(p[0] for p in pts) + 0.1),
                 str(max(p[1] for p in pts) + 0.1), clip],
                capture_output=True, timeout=300)
            for line in r.stdout.decode(errors="ignore").splitlines():
                if "Feature Count" in line:
                    return int("".join(c for c in line if c.isdigit()))
        except Exception:  # noqa: BLE001
            pass
        return -1

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "地理摘要.md"), "w", encoding="utf-8") as f:
        f.write("# 地理摘要 v1（机器产，2026-10-17，源：母版KML＋粮库DEM＋HydroRIVERS亚洲片）\n\n")
        f.write("| 段 | 里程km | 最高m | 最低m | 最陡%% | 最急弯° | 跨河(走廊段数) |\n|---|---|---|---|---|---|---|\n")
        for name, pts in segs:
            s = [x for x in summary if x[0] == name][0]
            top = ("%.0f" % s[2]) if s[2] is not None else "无"
            low = ("%.0f" % s[3]) if s[3] is not None else "无"
            f.write("| %s | %.0f | %s | %s | %.1f | %.0f | %s |\n" % (
                name, s[1], top, low, s[4], s[5], seg_cross(name, pts)))
    with open(os.path.join(args.out, "勘景报告.md"), "w", encoding="utf-8") as f:
        f.write("# 勘景报告 v2（机器产，2026-10-17，险值=起伏×坡度%%×陡长，离线贴线记0）\n\n")
        f.write("取舍规矩（导演唯一人工现场）：全片只立 2~3 大坎；中段一坎＋末段一坎；开场不砸。\n\n")
        f.write("| 候选 | 所在段 | 位置(经,纬) | 险值构成四件 | 峰顶m | 可拍角度 | 天时注 | 事实链 |\n|---|---|---|---|---|---|---|---|\n")
        for rank, (danger, name, ci, mid, rise, grade, dd, peak) in enumerate(cands[:12], 1):
            cam = "A机位档(仰视+夸张) / B剖面截面位" if rise >= 800 else "B剖面截面位 / 领路跟随"
            f.write("| 景-%02d | %s#%d | %.2f,%.2f | 坡%.0f%% × 起伏%.0fm × 陡%.0fkm × 离线贴线 | %.0f | %s | 待补(ERA5未接) | 待人工链 |\n" % (
                rank, name, ci, mid[0], mid[1], grade, rise, dd, peak, cam))
    print("[勘景] 两页落袋：%s" % args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
