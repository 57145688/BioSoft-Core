import math
import unittest
from biosoft_coupon_solver import solve_compressible_coupon, solve_displacement_coupon

class CouponTests(unittest.TestCase):
    def test_reference(self):
        r=solve_displacement_coupon(100,100,25000,100)
        self.assertAlmostEqual(r["reaction_n"],4.375)
        self.assertAlmostEqual(r["current_length_mm"],200)
        self.assertAlmostEqual(r["current_area_mm2"],50)
        self.assertAlmostEqual(r["strain_energy_j"],0.25)
    def test_zero(self):
        self.assertEqual(solve_displacement_coupon(100,100,25000,0)["reaction_n"],0)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            solve_displacement_coupon(0,100,25000,1)


class CompressibleCouponTests(unittest.TestCase):
    def test_zero_and_small_strain_tangent(self):
        for lateral in ("free", "fixed"):
            r = solve_compressible_coupon(10, 4, 200000, 0.3, 0, lateral=lateral)
            self.assertEqual(r["volume_ratio"], 1)
            self.assertEqual(r["reaction_n"], 0)
            self.assertEqual(r["strain_energy_j"], 0)
        eps = 1e-6
        r = solve_compressible_coupon(10, 4, 200000, 0.3, 10 * eps)
        self.assertAlmostEqual(r["nominal_stress_pa"] / eps / 200000, 1, places=5)
        self.assertAlmostEqual((r["lateral_stretch"] - 1) / eps, -0.3, places=5)

    def test_fixed_lateral_against_closed_form(self):
        r = solve_compressible_coupon(10, 4, 200000, 0.3, 5, lateral="fixed")
        self.assertAlmostEqual(r["lateral_stretch"], 1)
        self.assertAlmostEqual(r["volume_ratio"], 1.5)
        self.assertAlmostEqual(r["reaction_n"], 0.3811687512, places=8)
        self.assertGreater(r["lateral_cauchy_stress_pa"], 0)

    def test_free_lateral_equilibrium_and_incompressible_limit(self):
        for dx in (-3, 5, 10):
            r = solve_compressible_coupon(10, 4, 200000, 0.49, dx)
            b, j = r["lateral_stretch"], r["volume_ratio"]
            lateral_tau = r["mu_pa"] * (b**2 - 1) + r["lame_lambda_pa"] * math.log(j)
            self.assertAlmostEqual(lateral_tau, 0, places=7)
            self.assertAlmostEqual(r["cauchy_stress_pa"] * r["current_area_mm2"] * 1e-6,
                                   r["reaction_n"], places=12)
        r = solve_compressible_coupon(10, 4, 75000, 0.4999999, 10)
        inc = solve_displacement_coupon(10, 4, 25000, 10)
        self.assertAlmostEqual(r["reaction_n"], inc["reaction_n"], places=6)

    def test_energy_derivative_equals_reaction(self):
        h = 1e-4
        for lateral in ("free", "fixed"):
            for dx in (-3, 5, 10):
                def coupon(value):
                    return solve_compressible_coupon(10, 4, 200000, 0.3, value,
                                                     lateral=lateral)
                slope = (coupon(dx + h)["strain_energy_j"] -
                         coupon(dx - h)["strain_energy_j"]) / (2 * h * 1e-3)
                self.assertAlmostEqual(slope, coupon(dx)["reaction_n"], places=8)

    def test_invalid(self):
        for args in ((0, 4, 200000, 0.3, 0), (10, 4, 200000, 0.5, 0),
                     (10, 4, 200000, 0.3, float("nan")), (10, 4, 200000, 0.3, -9)):
            with self.assertRaises(ValueError):
                solve_compressible_coupon(*args)
        with self.assertRaises(ValueError):
            solve_compressible_coupon(10, 4, 200000, 0.3, 0, lateral="grip")
