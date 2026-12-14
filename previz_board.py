# -*- coding: utf-8 -*-
r"""
previz_board.py — 11终章预演板（6 帧示意，不进 3D，秒级）
[INPUT]: 母版KML（路线＋钓鱼城点）+ scout.elev（剖面取高）+ 配方草案 5 拍
[OUTPUT]: 分集/11_终章/预演板.html（6 帧 SVG＋每拍一句话＋标题3选1＋锁版栏）
[POS]: 项目根目录工具脚本；design-loop 第3步——只看构图选，不讨论参数
[PROTOCOL]: 纯标准库 + scout 取高；示意不写实（河线/卫星底图待补）；北在上；字用系统默认黑体
用法：
    python previz_board.py
"""
import math
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import scout as S

THEME_DIR = os.path.join(BASE, "主题", os.environ.get("GEO_THEME", "中央帝国的军事密码"))
MASTER = os.path.join(THEME_DIR, "母版.kml")
OUTDIR = os.path.join(THEME_DIR, "分集", "11_终章")
DIAOYU = (106.36, 29.96)


def proj(lon, lat, box, w=540, h=600):
    x = (lon - box[0]) / (box[1] - box[0]) * w
    y = (box[3] - lat) / (box[3] - box[2]) * h
    return x, y


def path_d(pts, box, w=540, h=600):
    return "M" + " L".join("%.1f,%.1f" % proj(lon, lat, box, w, h) for lon, lat in pts)


def routes():
    txt = open(MASTER, encoding="utf-8").read()
    out = []
    for pm in re.findall(r"<Placemark>(.*?)</Placemark>", txt, re.S):
        nm = re.search(r"<name>(.*?)</name>", pm).group(1)
        b = re.search(r"<coordinates>(.*?)</coordinates>", pm, re.S)
        pts = [(float(p.split(",")[0]), float(p.split(",")[1]))
               for p in b.group(1).strip().split()]
        out.append((nm, "<LineString>" in pm, pts))
    return out


def svg_open(title):
    return ('<svg viewBox="0 0 540 640" xmlns="http://www.w3.org/2000/svg">'
            '<rect width="540" height="640" fill="#101418"/>'
            '<text x="16" y="28" fill="#fff" font-size="20">%s</text>' % title)


def north():
    return ('<g transform="translate(500,60)" stroke="#fff" fill="#fff">'
            '<circle r="14" fill="none"/><path d="M0,10 L0,-10 M-5,-3 L0,-10 L5,-3" fill="none"/>'
            '<text y="32" font-size="14" text-anchor="middle">北</text></g>')


def frame_full(rs):
    box = (98, 118, 20, 36)
    s = [svg_open("① 定场：全走廊＋落点钓鱼城")]
    for nm, is_line, pts in rs:
        if not is_line:
            continue
        s.append('<polyline points="%s" fill="none" stroke="#3a6ea5" stroke-width="1.5"/>' %
                 " ".join("%.1f,%.1f" % proj(lon, lat, box) for lon, lat in pts))
    x, y = proj(*DIAOYU, box)
    s.append('<circle cx="%.1f" cy="%.1f" r="8" fill="#e2483a"/>' % (x, y))
    s.append('<text x="%.1f" y="%.1f" fill="#fff" font-size="16">钓鱼城</text>' % (x + 12, y + 5))
    s.append(north() + "</svg>")
    return "".join(s)


def frame_zoom():
    box = (105.3, 107.3, 29.0, 30.9)
    s = [svg_open("② 倒下：贴近山城（1259蒙哥倒城下·死因不写）")]
    x, y = proj(*DIAOYU, box)
    s.append('<circle cx="%.1f" cy="%.1f" r="10" fill="#e2483a"/>' % (x, y))
    s.append('<text x="%.1f" y="%.1f" fill="#fff" font-size="16">钓鱼城 479m</text>' % (x - 120, y - 16))
    s.append('<text x="16" y="620" fill="#9aa4ad" font-size="14">仰视贴城南壁·俯冲档（起点12万米）</text>')
    s.append(north() + "</svg>")
    return "".join(s)


def frame_profile():
    lo, la = 106.1, 29.7
    N = 40
    xs = [lo + 0.5 * i / (N - 1) for i in range(N)]
    es = [S.elev(x, 29.96) or 0 for x in xs]
    mx = max(es) or 1
    pts = " ".join("%d,%d" % (20 + i * 500 // (N - 1), 560 - int(e / mx * 380)) for i, e in enumerate(es))
    s = [svg_open("③ 剖面：山城正交侧视（城不破则四川不降）")]
    s.append('<polyline points="%s" fill="none" stroke="#e8b64c" stroke-width="2.5"/>' % pts)
    s.append('<text x="20" y="600" fill="#9aa4ad" font-size="14">嘉陵江→钓鱼城→合川，最高945m（示意比例）</text>')
    s.append("</svg>")
    return "".join(s)


def frame_link(rs):
    box = (98, 118, 20, 36)
    s = [svg_open("④ 连锁：三线北返（帝国转向）")]
    for nm, is_line, pts in rs:
        if not is_line:
            continue
        s.append('<polyline points="%s" fill="none" stroke="#3a6ea5" stroke-width="1.5" stroke-dasharray="6,4"/>' %
                 " ".join("%.1f,%.1f" % proj(lon, lat, box) for lon, lat in pts))
    s.append('<text x="16" y="600" fill="#fff" font-size="15">鄂州北返 · 潭州北返 · 西征东返（F-04/F-12）</text>')
    s.append('<text x="16" y="620" fill="#9aa4ad" font-size="14">路线只增不减·箭头朝北</text>')
    s.append(north() + "</svg>")
    return "".join(s)


def frame_close():
    box = (98, 118, 20, 36)
    s = [svg_open("⑤ 收束：拉升＋数字卡20年（终章不留问）")]
    x, y = proj(*DIAOYU, box)
    s.append('<circle cx="%.1f" cy="%.1f" r="8" fill="#e2483a"/>' % (x, y))
    s.append('<rect x="150" y="420" width="240" height="90" fill="#000" stroke="#e8b64c" stroke-width="2"/>')
    s.append('<text x="270" y="478" fill="#e8b64c" font-size="40" text-anchor="middle">＋20年</text>')
    s.append(north() + "</svg>")
    return "".join(s)


def frame_title():
    s = [svg_open("⑥ 标题3选1＋锁版（请圈一个）")]
    opts = ["一座小城，让帝国转身", "1259，钓鱼城下", "南宋多活的二十年，从这里开始"]
    y = 200
    for i, t in enumerate(opts, 1):
        s.append('<rect x="60" y="%d" width="420" height="70" fill="none" stroke="#fff" stroke-width="1.5"/>' % y)
        s.append('<text x="270" y="%d" fill="#fff" font-size="22" text-anchor="middle">%d. %s</text>' % (y + 45, i, t))
        y += 110
    s.append('<text x="60" y="600" fill="#9aa4ad" font-size="15">锁版签名：＿＿＿＿ 日期：＿＿＿＿（签了才许渲染）</text>')
    s.append("</svg>")
    return "".join(s)


CAPTIONS = [
    "① 定场 0~2s：先知道在哪——全走廊落一城，静默起。",
    "② 倒下 2~5s：悬念是倒下不是怎么死的，死因红线不碰。",
    "③ 剖面 5~7s：难要看得见，A仰视→B剖面连续摇切。",
    "④ 连锁 7~9s：小城之死连到帝国转向，三线只增不减。",
    "⑤ 收束 9~11s：数字卡落定，终章不留问。",
    "⑥ 请拍板：标题圈一个＋签名，签了才许渲染。",
]


def main():
    rs = routes()
    frames = [frame_full(rs), frame_zoom(), frame_profile(),
              frame_link(rs), frame_close(), frame_title()]
    os.makedirs(OUTDIR, exist_ok=True)
    page = ["<html><head><meta charset='utf-8'><title>11终章预演板</title></head><body style='background:#222;color:#fff'>",
            "<h2>11终章预演板（6帧·只看构图选·不讨论参数）</h2>"]
    for i, (fr, cap) in enumerate(zip(frames, CAPTIONS), 1):
        page.append("<div style='display:inline-block;margin:8px;text-align:center'>%s<br>%s</div>" % (fr, cap))
    page.append("</body></html>")
    p = os.path.join(OUTDIR, "预演板.html")
    open(p, "w", encoding="utf-8").write("\n".join(page))
    print("[预演板] 落袋：%s" % p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
