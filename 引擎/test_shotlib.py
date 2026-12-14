# -*- coding: utf-8 -*-
"""test_shotlib.py — 校验 shotlib 与 make_video_assets.py 的同名函数逐值一致。"""
import math
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "引擎"))

import make_video_assets as mva  # noqa: E402
import shotlib  # noqa: E402

CAM = [(107.80, 33.30), (106.90, 31.50), (106.36, 29.96)]
CLIP = {"alts": [280000, 200000, 360000], "tilts": [35, 35, 18], "dur": 330}


class ShotlibConsistency(unittest.TestCase):
    def test_bearing(self):
        pairs = [(CAM[0], CAM[1]), (CAM[1], CAM[2]), ((103.5, 34.0), (100.16, 25.69))]
        for a, b in pairs:
            self.assertAlmostEqual(shotlib.bearing(a, b), mva.bearing(a, b), places=9)

    def test_unfold(self):
        seq = [350.0, 10.0, 170.0, -170.0, 0.0]
        self.assertEqual(shotlib.unfold(seq), mva.unfold(seq))

    def test_leg_dist(self):
        for a, b in [(CAM[0], CAM[1]), (CAM[1], CAM[2])]:
            self.assertAlmostEqual(shotlib.leg_dist(a, b), mva.leg_dist(a, b), places=9)

    def test_sample_times(self):
        for hold in (0.0, 1.5):
            self.assertEqual(
                shotlib.sample_times(CAM, CLIP["dur"], hold),
                mva.sample_times(CAM, CLIP["dur"], hold),
            )

    def test_clip_alts_tilts(self):
        self.assertEqual(shotlib.clip_alts(CLIP, 3), mva.clip_alts(CLIP, 3))
        self.assertEqual(shotlib.clip_tilts(CLIP, 3), mva.clip_tilts(CLIP, 3))

    def test_parse_master(self):
        theme_dir = os.path.join(BASE, "主题", os.environ.get("GEO_THEME", "中央帝国的军事密码"))
        ours = shotlib.parse_master(os.path.join(theme_dir, "母版.kml"))
        theirs = mva.parse_master()
        self.assertEqual(set(ours), set(theirs))
        self.assertEqual(len(ours), 17)
        for name in ours:
            self.assertEqual(ours[name]["coords"], theirs[name]["coords"], name)

    def test_local_xy(self):
        x, y = shotlib.local_xy(106.36, 29.96, 106.36, 29.96)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, 0.0)
        x, y = shotlib.local_xy(107.36, 29.96, 106.36, 29.96)
        self.assertAlmostEqual(x, 111320.0 * math.cos(math.radians(29.96)), places=3)
        self.assertAlmostEqual(y, 0.0)
        x, y = shotlib.local_xy(106.36, 30.96, 106.36, 29.96)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, 110540.0, places=3)

    def test_heading_sequence(self):
        north = shotlib.heading_sequence([(105.0, 30.0), (105.0, 31.0), (105.0, 32.0)])
        self.assertAlmostEqual(north[0], 0.0)
        self.assertAlmostEqual(north[1], 0.0)
        self.assertAlmostEqual(north[2], 0.0)
        east = shotlib.heading_sequence([(105.0, 30.0), (106.0, 30.0)])
        self.assertAlmostEqual(east[0], 90.0)
        self.assertAlmostEqual(east[1], 90.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
