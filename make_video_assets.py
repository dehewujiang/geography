# -*- coding: utf-8 -*-
r"""
make_video_assets.py — 《蒙古大迂回》GES 视频素材生成器 v2（镜头朝向修正版）
[INPUT]: 蒙古大迂回_三路路线.kml（只读，取"东路/中路/西路"三条路线坐标）；CLIPS 表（镜头参数：cam 逐点坐标 + alts/tilts 逐点数组 + hold 开场静止秒）
[OUTPUT]: 视频制作\XX_*.esp 共 12 个相机动画工程文件（11 组 + 03_东路_高版对照，generate 重写）；XX_*.kml 共 12 个路线图层（generate-kml 从母版重剪，逐字节复刻既有成品）
[POS]: 项目根目录工具脚本；v1（2026-09-28 初版）的修正版——v1 用了 GES 不认的私有数值编码（按自定义
        min/max 归一化、缺 maxValueRange、水平转向为负值），导致导入 GES 后镜头方向错乱/反向。
        2026-09-29 并入 .kml 重剪（generate-kml；规则迁自首版临时工具，重剪结果与既有 11 份逐字节一致）。
[PROTOCOL]: 数值编码规范（改动前必读）——
        GES modelVersion 17 关键帧值 = (实际值 - 区间下限) / (区间上限 - 区间下限)，区间一律用标准区间：
          经度 [-180,180]  纬度 [-89.9999,89.9999]  高度 [-500,65117481]（米）
          水平转向 rotationX [0,360]（罗盘方位角：正北=0°，顺时针，90°=正东）
          俯仰   rotationY [0,180]（0=垂直俯瞰，90=平视）
        缓动（2026-10-12 查证）：无 easing 字段；缓动 = 关键帧上的 transitionIn/transitionOut 对象
          {"x","y","influence","type"}，type ∈ auto|linear|custom（依据真实导出样本 modelVersion 15/17，
          见 Stanford-NavLab/nerfstudio Transamerica.json 模板与 gist 8665504665ca8f622bd7753c3b50f910）。
          本片组只在整段首尾 Keyframe 加 auto/influence=0.5 的缓动，中段线性——挨个加会造成每路点停顿。
        阴影：.esp 无阴影字段（真实样例 sunGroup 仅 sunVisibility + worldTime）；阴影随 Time-of-Day 光照自动生效。
        节奏化（2026-10-12）：alts/tilts 与 cam 逐点对应；时间轴 = 已飞里程/总里程（sample_times）；
          hold 秒数=开场原地静止（读图/定场用）；高度地板 = 沿线地形最高点+30km（地形已实测炊入 CLIPS，
          2026-10-12 open-meteo elevation API 752 点，路段地板 30~36 万米）。俯仰约定：数值越大越平视，
          贴地跟拍用 25~35°（60~70° 会贴着大气层看，雾感重——v2.1 曾犯此错已纠正）。
        依据：GES 原生导出样例（modelVersion 16）、jayin92/GES-utils 实测管线（NeRF 训练逆向验证）、
        Google Maps 相机 bearing/tilt 官方定义。修改本文件后必须重跑 verify 并让用户重测 02。
用法：
    python make_video_assets.py generate      # 重新生成 11 个 .esp 到 视频制作/
    python make_video_assets.py generate-kml [目录]  # 从母版重剪 11 个 .kml（含开场集结线特例；11_终章=母版整份）
    python make_video_assets.py verify [目录]  # 校验解码正确性，默认校验 视频制作/
"""
import json
import math
import os
import re
import shutil
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "视频制作")
MASTER = os.path.join(BASE, "蒙古大迂回_三路路线.kml")

LON = (-180.0, 180.0)
LAT = (-89.9999, 89.9999)
ALT = (-500.0, 65117481.0)
PAN = (0.0, 360.0)
TILT = (0.0, 180.0)

# ---- 镜头设计表 ----
# cam=[(经度,纬度)...] 按飞行顺序；alts/tilts 与 cam 逐点对应（节奏化高度/俯仰，单位米/度）；
# hold=开场静止秒数（画面不动给观众读图）；地板线规则：高度 >= 沿线地形最高点+30km 余量
# （地形采样 2026-10-12 open-meteo elevation API，752 点，全段地板 30~36 万米，均低于基准高度）
# kml=.kml 剪取规格（None=母版整份）
CLIPS = [
    dict(base="01a_开场静止",
         # 纯静止定场：北朝上、1.5 秒；与 01b 硬切，避免开场航向从北转到俯冲方向。
         cam=[(105.00, 35.00), (105.00, 35.001)],
         alts=[7000000, 7000000], tilts=[0, 0], hold=0, dur=45,
         kml=["开场集结线", "临洮", "达拉沟"]),
    dict(base="01b_开场俯冲",
         # 俯冲段加 6° 小俯角保留地形立体感；末点停在分兵点前 30km、13°，分兵点居中。
         cam=[(105.00, 35.00), (103.857, 35.376), (103.569, 34.265)],
         alts=[7000000, 130000, 130000], tilts=[0, 6, 13], hold=0, dur=195,
         kml=["开场集结线", "临洮", "达拉沟"]),
    dict(base="02_三路全景", cam=[(103.50, 34.00), (102.00, 30.00), (100.16, 25.69)],
         alts=[1500000, 900000, 400000], tilts=[8, 15, 25], dur=300,
         kml=["东路", "中路", "西路", "分兵点", "中转"]),
    dict(base="03_东路", cam="东路", dur=600,
         alts=[128000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 104000],
         tilts=[30, 30, 30, 30, 30, 30, 30, 30, 30],
         kml=["东路", "分兵点", "中转"]),
    dict(base="03_东路_高版", cam="东路", dur=600,
         alts=[220000, 160000, 160000, 160000, 160000, 160000, 160000, 160000, 200000],
         tilts=[30, 30, 30, 30, 30, 30, 30, 30, 30],
         kml=["东路", "分兵点", "中转"]),  # 对照版(2026-10-12晕动试点)：唯一变量=高度翻倍，其余与03一致；胜出后删败者
    dict(base="04_中路", cam="中路", dur=600,
         alts=[128000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 104000],
         tilts=[30] * 13,
         kml=["中路", "分兵点", "中转"]),
    dict(base="05_西路", cam="西路", dur=600,
         alts=[128000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 80000, 104000],
         tilts=[30] * 11,
         kml=["西路", "分兵点", "中转"]),
    dict(base="06_大理会师", cam=[(102.26, 27.88), (101.51, 27.42), (100.85, 27.28), (100.16, 25.69)],
         alts=[140000, 100000, 100000, 160000], tilts=[30, 30, 30, 20], dur=270,
         kml=["东路", "中路", "西路", "分兵点", "中转"]),  # 末点拉起看大理全景
    dict(base="07_四川战场", cam=[(107.02, 33.07), (105.84, 32.43), (105.57, 32.28), (106.36, 29.96)],
         alts=[180000, 120000, 120000, 204000], tilts=[30, 30, 30, 20], dur=480,
         kml=["金牛道", "米仓道", "四川南线", "结局"]),  # 末点拉起看钓鱼城
    dict(base="08_两湖北线", cam=[(117.39, 32.91), (117.22, 31.82), (114.30, 30.55)],
         alts=[150000, 100000, 115000], tilts=[30, 30, 30], dur=300,
         kml=["湖北北线", "武昌"]),
    dict(base="09_两湖南线", cam=[(102.71, 25.04), (108.36, 22.81), (110.28, 25.27), (110.00, 27.57), (112.93, 28.22)],
         alts=[168000, 120000, 120000, 120000, 156000], tilts=[30, 30, 30, 30, 25], dur=480,
         kml=["湖南南线", "长沙"]),
    dict(base="10_安南", cam=[(102.71, 25.04), (103.97, 22.51), (105.85, 21.02)],
         alts=[150000, 100000, 120000], tilts=[30, 30, 25], dur=300,
         kml=["安南线", "河内"]),
    dict(base="11_终章", cam=[(107.80, 33.30), (106.90, 31.50), (106.36, 29.96)],
         alts=[280000, 200000, 360000], tilts=[35, 35, 18], dur=330,
         kml=None),  # 终点大幅拉起收全景
]


# 开场集结线：母版中没有这条线（临洮 -> 达拉沟），仅 01_开场 的 .kml 追加使用
OPENING_LINE = """  <Placemark>
    <name>集结·临洮至达拉沟</name>
    <description>1253年8月，忽必烈在临洮集结后，翻越迭山、岷山前往达拉沟分兵点。</description>
    <styleUrl>#southStyle</styleUrl>
    <LineString><tessellate>1</tessellate><coordinates>
      103.857,35.376,0
      103.50,34.00,0
    </coordinates></LineString>
  </Placemark>"""


def norm(value, rng):
    lo, hi = rng
    return (value - lo) / (hi - lo)


def denorm(value, rng):
    lo, hi = rng
    return lo + value * (hi - lo)


def bearing(c1, c2):
    """罗盘方位角（度）：正北=0°，顺时针；经度差按两点中点纬度做球面缩短"""
    mid_lat = math.radians((c1[1] + c2[1]) / 2.0)
    dx = (c2[0] - c1[0]) * math.cos(mid_lat)
    dy = c2[1] - c1[1]
    return math.degrees(math.atan2(dx, dy)) % 360.0


def unfold(seq):
    """相邻方位角差收敛到 ±180° 内，保证 GES 插值走最短弧；结果可能略越出 [0,360]，方向等价"""
    out = []
    for v in seq:
        if out:
            while v - out[-1] > 180.0:
                v -= 360.0
            while out[-1] - v > 180.0:
                v += 360.0
        out.append(v)
    return out


def leg_dist(c1, c2):
    """两路点地面距离（km，等距圆柱近似，仅用于时间分配相对比例）"""
    mid_lat = math.radians((c1[1] + c2[1]) / 2.0)
    dx = (c2[0] - c1[0]) * math.cos(mid_lat) * 111.32
    dy = (c2[1] - c1[1]) * 110.57
    return math.hypot(dx, dy)


def sample_times(cam, dur, hold=0.0):
    """按里程分配关键帧时间：长路段占时多，消镜头忽快忽慢；
    hold>0 时首点原地静止（读图时间），静止段占用该比例的时长后退进里程分配"""
    legs = [leg_dist(cam[i], cam[i + 1]) for i in range(len(cam) - 1)]
    total = sum(legs)
    hold_frac = min(hold / dur, 0.5) if hold else 0.0
    times = [0.0]
    cum = 0.0
    for d in legs:
        cum += d
        span = (cum / total) if total > 0 else 0.0
        times.append(hold_frac + span * (1.0 - hold_frac))
    return times


def clip_alts(clip, n):
    """逐点高度数组（米）；旧版单值 alt 字段仍兼容"""
    return clip.get("alts") or [clip["alt"]] * n


def clip_tilts(clip, n):
    """逐点俯仰数组（度，0=垂直俯瞰，90=平视）；旧版单值 tilt 字段仍兼容"""
    return clip.get("tilts") or [clip["tilt"]] * n


def keyframes(vals, times=None):
    """vals -> GES 关键帧列表；times 缺省时均匀铺满（旧行为）"""
    n = len(vals)
    if times is None:
        times = [i / (n - 1) for i in range(n)] if n > 1 else [0.0]
    return [{"time": t, "value": v} for t, v in zip(times, vals)]


AUTO_EASE_OUT = {"x": 0.066, "y": 0.0, "influence": 0.5, "type": "auto"}
AUTO_EASE_IN = {"x": -0.066, "y": 0.0, "influence": 0.5, "type": "auto"}


def apply_ease(kfs):
    """仅对整段首尾叠加缓入缓出（transitionIn/transitionOut，v17 真实导出编码）；
    中间关键帧保持线性——挨个加缓动会造成每个路点都减速一次的停顿感"""
    if len(kfs) <= 1:
        return kfs
    out = [dict(k) for k in kfs]
    out[0]["transitionOut"] = dict(AUTO_EASE_OUT)
    out[-1]["transitionIn"] = dict(AUTO_EASE_IN)
    return out


def block(label, rng, actuals, times=None, extra=None, ease=False):
    """按标准区间归一化，生成 GES 关键帧块（times 缺省=均匀铺满；ease=True 仅首尾缓动）"""
    lo, hi = rng
    vals = [norm(a, rng) for a in actuals]
    value = {"minValueRange": lo, "maxValueRange": hi, "relative": vals[0]}
    if extra:
        value.update(extra)
    kfs = keyframes(vals, times)
    if ease:
        kfs = apply_ease(kfs)
    return {"type": label, "value": value, "keyframes": kfs, "intimeline": True}


def parse_master():
    xml = open(MASTER, encoding="utf-8").read()
    places = {}
    for m in re.finditer(r"<Placemark>.*?</Placemark>", xml, re.S):
        blk = m.group(0)  # 保留 Placemark 原文块，供 .kml 重剪时整块搬运
        nm = re.search(r"<name>(.*?)</name>", blk, re.S)
        name = nm.group(1).strip() if nm else ""
        cm = re.search(r"<coordinates>(.*?)</coordinates>", blk, re.S)
        coords = []
        if cm:
            coords = [tuple(map(float, ln.strip().split(",")[:2]))
                      for ln in cm.group(1).strip().splitlines() if ln.strip()]
        places[name] = {"coords": coords, "text": blk}
    assert len(places) == 17, f"母版 KML 应含 17 个地标，实际 {len(places)}"
    return places


def pm(places, keyword):
    """按关键字找母版里的地标（返回 {coords, text}）"""
    for name, place in places.items():
        if keyword in name:
            return place
    raise KeyError(f"母版中找不到含「{keyword}」的地标")


def build_esp(clip, cam):
    """把一个片段编译成完整 .esp 数据结构"""
    n = len(cam)
    pans = unfold([bearing(cam[i], cam[i + 1]) for i in range(n - 1)])
    times = sample_times(cam, clip["dur"], clip.get("hold", 0.0))  # 按里程分配 + 开场静止段
    return {
        "modelVersion": 17,
        "settings": {"name": clip["base"], "frameRate": 30,
                     "dimensions": {"width": 1920, "height": 1080},
                     "duration": clip["dur"], "timeFormat": "frames"},
        "scenes": [{
            "world": {"kmls": []},
            "animationModel": {"roving": True, "logarithmic": False, "groupedPosition": True},
            "duration": clip["dur"],
            "attributes": [
                {"type": "cameraGroup", "inTimeline": True, "attributes": [
                    {"type": "cameraPositionGroup", "inTimeline": True, "attributes": [
                        block("longitude", LON, [c[0] for c in cam], times, ease=True),
                        block("latitude", LAT, [c[1] for c in cam], times, ease=True),
                        block("altitude", ALT, clip_alts(clip, n), times, extra={"logarithmic": False}),
                    ]},
                    {"type": "cameraTargetEffect", "attributes": [
                        {"type": "enabled", "value": {}},
                        {"type": "poi", "attributes": [
                            {"type": "longitudePOI", "value": {}},
                            {"type": "latitudePOI", "value": {}},
                            {"type": "altitudePOI", "value": {"logarithmic": False}},
                        ]},
                        {"type": "influence", "value": {}},
                    ]},
                    {"type": "cameraRotationGroup", "inTimeline": True, "attributes": [
                        block("rotationX", PAN, pans, times[:-1], ease=True),  # 方位角 = 每段飞向，与路点对齐
                        block("rotationY", TILT, clip_tilts(clip, n), times),
                        {"type": "rotationZ", "value": {}},
                    ]},
                    {"type": "cameraLensGroup", "attributes": [
                        {"type": "fov", "value": {}},
                        {"type": "exposure", "value": {}},
                        {"type": "aperture", "value": {}},
                        {"type": "minFocusLength", "value": {}},
                    ]},
                ]},
                {"type": "environmentGroup", "attributes": [
                    {"type": "sunGroup", "attributes": [
                        {"type": "sunVisibility", "value": {}},
                        {"type": "worldTime", "value": {"relative": 0.8}}]},  # 0.8≈地球时19:12，低角度斜射光
                    {"type": "cloudGroup", "attributes": [
                        {"type": "cloudVisibility", "value": {}},
                        {"type": "cloudopacity", "value": {}},
                        {"type": "cloudheight", "value": {}},
                        {"type": "clouddate", "value": {"relative": 0.9545454545454546}}]},
                    {"type": "starsPlanetsGroup", "attributes": [
                        {"type": "starsEnabled", "value": {}}]},
                    {"type": "seawaterGroup", "attributes": [
                        {"type": "seawater", "value": {}},
                        {"type": "influence", "value": {"relative": 1}}]},
                    {"type": "buildingsEnabled", "value": {}},
                ]},
            ],
            "cameraExport": {"logarithmic": False, "modelVersion": 2},
        }],
        "playbackManager": {"range": {"start": 0, "end": clip["dur"]}},
    }


# ---------------- 生成 ----------------

def resolve_cams():
    places = parse_master()
    out = []
    for clip in CLIPS:
        cam = pm(places, clip["cam"])["coords"] if isinstance(clip["cam"], str) else clip["cam"]
        out.append((clip, cam))
    return out


def generate():
    for clip, cam in resolve_cams():
        esp = build_esp(clip, cam)
        path = os.path.join(OUT_DIR, clip["base"] + ".esp")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(esp, f, ensure_ascii=False, indent=4)
        pans = unfold([bearing(cam[i], cam[i + 1]) for i in range(len(cam) - 1)])
        dirs = " ".join(f"{p:.1f}°" for p in pans)
        npts = len(cam)
        print(f"OK {clip['base']}: {npts}点 方位[{dirs}] "
              f"alt={clip_alts(clip, npts)}m tilt={clip_tilts(clip, npts)}° dur={clip['dur']}f")
    print(f"\n已重写 {len(CLIPS)} 个 .esp -> {OUT_DIR}")


# -------- .kml 重剪（剪取规则 2026-09-29 自首版临时工具并入；与既有成品逐字节一致） --------

def kml_styles(xml):
    """母版中 Placemark 之前的样式定义段（沿用首版工具同一剪法）"""
    return xml[xml.rfind("\n", 0, xml.index("<Style id=")) + 1: xml.index("<Placemark>")].rstrip() + "\n\n"


def kml_wrap(title, styles, body_blocks):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2">\n'
        "<Document>\n"
        f"  <name>{title}</name>\n"
        + styles
        + "\n\n".join(body_blocks)
        + "\n\n</Document>\n</kml>\n"
    )


def kml_blocks_for(places, specs):
    """规格 -> 正文块：'开场集结线' 用追加块，其余取母版原文"""
    return [OPENING_LINE if spec == "开场集结线" else pm(places, spec)["text"] for spec in specs]


def generate_kmls(target=OUT_DIR):
    xml = open(MASTER, encoding="utf-8").read()
    places = parse_master()
    styles = kml_styles(xml)
    for clip in CLIPS:
        path = os.path.join(target, clip["base"] + ".kml")
        if clip["kml"] is None:
            shutil.copyfile(MASTER, path)  # 11_终章：母版整份复制
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(kml_wrap(clip["base"], styles, kml_blocks_for(places, clip["kml"])))
        print(f"OK {clip['base']}.kml")
    print(f"\n已重剪 {len(CLIPS)} 个 .kml -> {target}")
    return 0


# ---------------- 校验 ----------------

def decode_declared(blk, default_range):
    """GES 解码模型A：实际值 = min + 值×(max-min)；块内字段缺失时按标准区间回退（最宽容口径）"""
    lo = blk["value"].get("minValueRange", default_range[0])
    hi = blk["value"].get("maxValueRange", default_range[1])
    return [denorm(kf["value"], (lo, hi)) for kf in blk["keyframes"]]


def decode_fixed(blk, fixed):
    """GES 解码模型B：区间忽略声明、按固定标准区间，值直接线性映射"""
    return [denorm(kf["value"], fixed) for kf in blk["keyframes"]]


def wrap180(v):
    return (v + 180.0) % 360.0 - 180.0


def find_esp_attr(node, attr_type):
    """递归找 esp 属性树里 type == attr_type 且带关键帧的第一个属性块"""
    if isinstance(node, dict):
        if node.get("type") == attr_type and "keyframes" in node:
            return node
        for v in node.values():
            found = find_esp_attr(v, attr_type)
            if found is not None:
                return found
    elif isinstance(node, list):
        for item in node:
            found = find_esp_attr(item, attr_type)
            if found is not None:
                return found
    return None


def verify_dir(path):
    clips = resolve_cams()
    failures = []
    checked = []
    for clip, cam in clips:
        fname = os.path.join(path, clip["base"] + ".esp")
        tag = clip["base"]
        if not os.path.exists(fname):
            failures.append(f"{tag}: 文件不存在 {fname}")
            continue
        esp = json.load(open(fname, encoding="utf-8"))
        lon_b = find_esp_attr(esp, "longitude")
        lat_b = find_esp_attr(esp, "latitude")
        alt_b = find_esp_attr(esp, "altitude")
        rot_b = find_esp_attr(esp, "rotationX")
        tlt_b = find_esp_attr(esp, "rotationY")
        missing = [name for name, blk in (("longitude", lon_b), ("latitude", lat_b), ("altitude", alt_b),
                                          ("rotationX", rot_b), ("rotationY", tlt_b)) if blk is None]
        if missing:
            failures.append(f"{tag}: esp 结构缺关键属性块 {missing}")
            continue
        assert lon_b is not None and lat_b is not None and alt_b is not None and rot_b is not None and tlt_b is not None

        n = len(cam)
        exp_pans = unfold([bearing(cam[i], cam[i + 1]) for i in range(n - 1)])
        exp_alts = clip_alts(clip, n)
        exp_tilts = clip_tilts(clip, n)

        # 两份解码都验：A=声明区间  B=固定标准区间（v2 编码下两者应一致）
        for model in ("A", "B"):
            if model == "A":
                dl, da, dh = (decode_declared(lon_b, LON), decode_declared(lat_b, LAT), decode_declared(alt_b, ALT))
                dp, dt = decode_declared(rot_b, PAN), decode_declared(tlt_b, TILT)
            else:
                dl, da, dh = (decode_fixed(lon_b, LON), decode_fixed(lat_b, LAT), decode_fixed(alt_b, ALT))
                dp, dt = decode_fixed(rot_b, PAN), decode_fixed(tlt_b, TILT)

            for i, c in enumerate(cam):
                if abs(dl[i] - c[0]) > 1e-6 or abs(da[i] - c[1]) > 1e-6:
                    failures.append(f"{tag}[模型{model}]: 位置KF{i+1} 解码为 ({dl[i]:.5f},{da[i]:.5f})，应为 ({c[0]:.5f},{c[1]:.5f})")
                if abs(dh[i] - exp_alts[i]) > 1.0:
                    failures.append(f"{tag}[模型{model}]: 高度KF{i+1} 解码为 {dh[i]:.1f}m，应为 {exp_alts[i]}m")
            for i, p in enumerate(exp_pans):
                if abs(wrap180(dp[i] - p)) > 1e-6:
                    failures.append(f"{tag}[模型{model}]: 转向KF{i+1} 解码为 {dp[i]:.3f}°，应为 {p:.3f}°")
            for i, t in enumerate(dt):
                if abs(t - exp_tilts[i]) > 1e-6:
                    failures.append(f"{tag}[模型{model}]: 俯仰KF{i+1} 解码为 {t:.3f}°，应为 {exp_tilts[i]:.3f}°")
            if len(dt) != n:
                failures.append(f"{tag}[模型{model}]: 俯仰关键帧数 {len(dt)} != 路点数 {n}")

        # 安全下限检查：一切关键帧高度 ≥3 万米（地形地板已炊入 alts 数组本身）
        for i, a in enumerate(exp_alts):
            if a < 30000:
                failures.append(f"{tag}: KF{i+1} 高度 {a}m 低于安全下限 30000m")

        # 其它结构检查
        times = [kf["time"] for kf in lon_b["keyframes"]]
        if times != sorted(times) or abs(times[0]) > 1e-12 or abs(times[-1] - 1.0) > 1e-12:
            failures.append(f"{tag}: 时间轴异常 {times}")
        strict = all(b > a for a, b in zip(times, times[1:]))
        if not strict:
            failures.append(f"{tag}: 时间轴有重复点（GES 不接受同刻关键帧）{times}")
        if len(lon_b["keyframes"]) != n:
            failures.append(f"{tag}: 位置关键帧数 {len(lon_b['keyframes'])} != {n}")

        checked.append(f"{tag}: {n}点 方位[{', '.join(f'{p:.1f}°' for p in exp_pans)}] "
                       f"alt={exp_alts}m tilt={exp_tilts}°")

    print(f"== 校验目录: {path} ==")
    for line in checked:
        print("  " + line)
    if failures:
        print(f"\n结果: FAIL（{len(failures)} 处问题，前 12 条）")
        for f_ in failures[:12]:
            print("  x " + f_)
        return 1
    print(f"\n结果: PASS（{len(checked)} 个片段，位置/方位/俯仰/时间轴全部一致）")
    return 0


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "generate":
        generate()
        return 0
    if len(sys.argv) >= 2 and sys.argv[1] == "generate-kml":
        target = sys.argv[2] if len(sys.argv) >= 3 else OUT_DIR
        return generate_kmls(target)
    if len(sys.argv) >= 2 and sys.argv[1] == "verify":
        target = sys.argv[2] if len(sys.argv) >= 3 else OUT_DIR
        return verify_dir(target)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
