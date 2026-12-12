import hashlib
import tempfile
import unittest
from pathlib import Path

from biosoft_coupon_solver import solve_compressible_coupon
from tools.measured_coupon_fit import fit_and_score, interpolate, read_curve


class MeasuredCouponFitTests(unittest.TestCase):
    def test_pinned_curve_parses_nominal_not_true_stress(self):
        raw = (
            b"metadata;no data\n"
            b"Time (s);True Strain;True Stress (MPa);Engineering Strain;Engineering Stress (MPa)\n"
            b"0;0;0;0;0\n1;0.05;0.09;0.05;0.04\n2;1.1;0.55;2;0.16\n"
        )
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "curve.csv"
            path.write_bytes(raw)
            points, _ = read_curve(path, blob)
            self.assertEqual(points, [(0, 0), (.05, 40), (2, 160)])
            path.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "source blob mismatch"):
                read_curve(path, blob)

    def test_interpolation_exact_and_interior_points(self):
        self.assertEqual(interpolate([(0, 0), (2, 4)], 0), 0)
        self.assertEqual(interpolate([(0, 0), (2, 4)], 2), 4)
        self.assertEqual(interpolate([(0, 0), (2, 4)], 1), 2)
        with self.assertRaisesRegex(ValueError, "outside measured"):
            interpolate([(0, 0), (2, 4)], 2.1)

    def test_known_modulus_and_separate_windows(self):
        nu, young_kpa = .49, 220
        points = [
            (i / 100, solve_compressible_coupon(1, 1, young_kpa * 1000, nu, i / 100)["nominal_stress_pa"] / 1000)
            for i in range(0, 201, 5)
        ]
        r = fit_and_score(points)
        match = next(x for x in r["sensitivity"] if x["nu_assumed"] == nu)
        self.assertEqual((r["training_count"], r["strain_holdout_count"], r["extrapolation_count"]),
                         (9, 10, 20))
        self.assertAlmostEqual(match["young_kpa"], young_kpa)
        self.assertAlmostEqual(match["strain_holdout_rmse_kpa"], 0)
        self.assertAlmostEqual(match["relative_error_200pct"], 0)


if __name__ == "__main__":
    unittest.main()
