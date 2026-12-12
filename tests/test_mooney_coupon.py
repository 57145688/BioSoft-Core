import math
import unittest

from biosoft_mooney_coupon import K, benchmark_cases, energy, free_lateral, state


class MooneyCouponTests(unittest.TestCase):
    def test_identity_and_hydrostatic(self):
        self.assertEqual(state((1, 1, 1))["cauchy_kpa"], (0, 0, 0))
        result = state((1.02,) * 3)
        j = 1.02 ** 3
        for stress in result["cauchy_kpa"]:
            self.assertAlmostEqual(stress, K * math.log(j) / j, places=9)

    def test_axial_force_and_free_lateral_condition(self):
        for axial, force in ((0.7, -0.730345), (1.5, 0.446174)):
            r = state(free_lateral(axial))
            self.assertAlmostEqual(r["x_plate_force_n"], force, places=6)
            self.assertLess(max(map(abs, r["cauchy_kpa"][1:])), 1e-8)

    def test_nominal_components_are_energy_derivative(self):
        h = 1e-6
        for stretches in benchmark_cases().values():
            result = state(stretches)
            for axis in range(3):
                lo, hi = list(stretches), list(stretches)
                lo[axis] -= h
                hi[axis] += h
                self.assertAlmostEqual((energy(hi) - energy(lo)) / (2 * h),
                                       result["nominal_kpa"][axis], delta=2e-6)

    def test_reject_nonphysical_stretches(self):
        for stretch in ((0, 1, 1), (float("nan"), 1, 1), (1, 2)):
            with self.assertRaises(ValueError):
                state(stretch)
