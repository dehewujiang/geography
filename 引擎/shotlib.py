# -*- coding: utf-8 -*-
r"""
shotlib.py — Blender 管线复用的纯几何/时间函数

[INPUT]: 经纬度点、母版 KML 路径
[OUTPUT]: 方位角、里程、时间分配、局部米制坐标
[POS]: 引擎/；从 make_video_assets.py 摘出并参数化，供 build_scene.py 使用。
[PROTOCOL]: 与 make_video_assets.py 的同名函数保持逐值一致（见 test_shotlib.py）；
            坐标约定：正北=0°，顺时针；局部坐标 +Y=北、+X=东；1 BU=1m。
"""
import math
import re


def bearing(c1, c2):
    """罗盘方位角（度）：正北=0°，顺时针；经度差按两点中点纬度做球面缩短。"""
    mid_lat = math.radians((c1[1] + c2[1]) / 2.0)
    dx = (c2[0] - c1[0]) * math.cos(mid_lat)
    dy = c2[1] - c1[1]
    return math.degrees(math.atan2(dx, dy)) % 360.0


def unfold(seq):
    """相邻方位角差收敛到 ±180° 内，保证插值走最短弧；结果可能略越出 [0,360]。"""
    out = []
    for value in seq:
        if out:
            while value - out[-1] > 180.0:
                value -= 360.0
            while out[-1] - value > 180.0:
                value += 360.0
        out.append(value)
    return out


def leg_dist(c1, c2):
    """两路点地面距离（km，等距圆柱近似，仅用于时间分配相对比例）。"""
    mid_lat = math.radians((c1[1] + c2[1]) / 2.0)
    dx = (c2[0] - c1[0]) * math.cos(mid_lat) * 111.32
    dy = (c2[1] - c1[1]) * 110.57
    return math.hypot(dx, dy)


def sample_times(cam, dur, hold=0.0):
    """按里程分配关键帧时间：长路段占时多；hold>0 时首点原地静止。"""
    legs = [leg_dist(cam[i], cam[i + 1]) for i in range(len(cam) - 1)]
    total = sum(legs)
    hold_frac = min(hold / dur, 0.5) if hold else 0.0
    times = [0.0]
    cum = 0.0
    for dist in legs:
        cum += dist
        span = (cum / total) if total > 0 else 0.0
        times.append(hold_frac + span * (1.0 - hold_frac))
    return times


def clip_alts(clip, n):
    """逐点高度数组（米）；兼容旧版单值 alt 字段。"""
    return clip.get("alts") or [clip["alt"]] * n


def clip_tilts(clip, n):
    """逐点俯仰数组（度，0=垂直俯瞰，90=平视）；兼容旧版单值 tilt 字段。"""
    return clip.get("tilts") or [clip["tilt"]] * n


def parse_master(path):
    """解析母版 KML；返回 {name: {coords, text}}，坐标只取经纬度。"""
    with open(path, encoding="utf-8") as f:
        xml = f.read()
    places = {}
    for match in re.finditer(r"<Placemark>.*?</Placemark>", xml, re.S):
        block = match.group(0)
        name_match = re.search(r"<name>(.*?)</name>", block, re.S)
        name = name_match.group(1).strip() if name_match else ""
        coord_match = re.search(r"<coordinates>(.*?)</coordinates>", block, re.S)
        coords = []
        if coord_match:
            coords = [
                tuple(map(float, line.strip().split(",")[:2]))
                for line in coord_match.group(1).strip().splitlines()
                if line.strip()
            ]
        places[name] = {"coords": coords, "text": block}
    return places


def pm(places, keyword):
    """按关键字找母版里的地标；找不到抛 KeyError。"""
    for name, place in places.items():
        if keyword in name:
            return place
    raise KeyError(f"母版中找不到含「{keyword}」的地标")


def local_xy(lon, lat, lon0, lat0):
    """经纬度 -> 局部米制坐标：+X=东，+Y=北；以 (lon0, lat0) 为原点。"""
    x = (lon - lon0) * 111320.0 * math.cos(math.radians(lat0))
    y = (lat - lat0) * 110540.0
    return x, y


def heading_sequence(cam):
    """逐点航向：当前点指向下一点；末点沿用前一段；用 unfold 防翻转。"""
    if len(cam) < 2:
        return [0.0] * len(cam)
    heads = [bearing(cam[i], cam[i + 1]) for i in range(len(cam) - 1)]
    heads.append(heads[-1])
    return unfold(heads)
