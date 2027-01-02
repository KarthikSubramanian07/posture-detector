"""Run from this folder with: python -m unittest test_metrics

The models are replaced by fixed arrays, so neither torch nor a webcam is needed.
"""
import sys
import types
import unittest
from unittest import mock

import numpy as np

stub = types.ModuleType("get_depth")
stub.load_latest_frame = stub.get_depth = stub.get_features = None
with mock.patch.dict(sys.modules, {"get_depth": stub}):
    import get_metrics

H, W = 200, 200
FULL = np.ones((H, W), bool)
EMPTY = np.zeros((H, W), bool)


def plane(slope_x=0.0, slope_y=0.0, distance=200):
    y, x = np.mgrid[0:H, 0:W]
    return distance + slope_x * (x - W / 2) + slope_y * (y - H / 2)


def read_metrics(depth=None, face=FULL, neck=FULL, chest=FULL):
    with mock.patch.multiple(
        get_metrics,
        load_latest_frame=lambda: None,
        get_depth=lambda image: plane() if depth is None else depth,
        get_features=lambda image, features: [face, neck, chest],
    ):
        response = get_metrics.app.test_client().get("/api/get_metrics?id=1")
    return response.status_code, response.get_json()


class MetricsTest(unittest.TestCase):
    def test_roll_is_the_tilt_of_the_plane(self):
        for slope_x in np.linspace(-0.15, 0.15, 13):
            for slope_y in np.linspace(-0.15, 0.15, 13):
                roll, pitch = get_metrics.compute_rolls(plane(slope_x, slope_y), FULL)
                self.assertAlmostEqual(roll, np.degrees(np.arctan(abs(slope_x))), places=3)
                self.assertAlmostEqual(pitch, np.degrees(np.arctan(abs(slope_y))), places=3)

    def test_everything_visible(self):
        status, metrics = read_metrics()
        self.assertEqual((status, metrics["posture"]), (200, 1))

    def test_leaning_in_with_the_chest_out_of_frame_is_bad_posture(self):
        status, metrics = read_metrics(depth=plane(distance=20), neck=EMPTY, chest=EMPTY)
        self.assertEqual((status, metrics["posture"]), (200, 0))
        self.assertIsNone(metrics["chest_roll"])
        self.assertIsNone(metrics["neck_strain"])

    def test_hidden_neck_or_chest_alone_is_not_bad_posture(self):
        for hidden in ("neck", "chest"):
            status, metrics = read_metrics(**{hidden: EMPTY})
            self.assertEqual((status, metrics["posture"]), (200, 1), hidden)

    def test_no_face_is_neither_good_nor_bad(self):
        status, metrics = read_metrics(face=EMPTY)
        self.assertEqual(status, 200)
        self.assertIsNone(metrics["posture"])


if __name__ == "__main__":
    unittest.main()
