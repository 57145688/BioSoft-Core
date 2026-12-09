import unittest

from tools.mr_tensile_screen import (
    Coefficients, axial_basis, biaxial_screen, biaxial_stress, biaxial_tangent, compare_models,
)


class MrTensileScreenTests(unittest.TestCase):
    def test_equibiaxial_derivative(self):
        k = Coefficients(280, -107)
        s, h = 1.2, 1e-6
        def energy(x):
            return k.c10_kpa * (2*x*x + x**-4 - 3) + k.c01_kpa * (x**4 + 2*x**-2 - 3)
        self.assertAlmostEqual((energy(s+h) - energy(s-h)) / (4*h),
                               biaxial_stress(k, s), delta=1e-6)
        self.assertAlmostEqual((biaxial_stress(k, s+h) - biaxial_stress(k, s-h)) / (2*h),
                               biaxial_tangent(k, s), delta=1e-6)

    def test_mixed_coefficients_are_assessed_by_finite_window(self):
        k = Coefficients(150, -50)
        self.assertEqual(biaxial_screen(k, .05)["status"], "NOT_REJECTED_BY_THIS_SCREEN")
        long = biaxial_screen(k)
        self.assertEqual(long["status"], "REJECT_FOR_WINDOW")
        self.assertIn("negative_biaxial_tension_in_window", long["reasons"])
        peak = long["first_interior_turnover_strain_pct_each_direction"]
        self.assertAlmostEqual(biaxial_tangent(k, 1 + peak/100), 0)
        # Reverse coefficient signs: onset, rather than high stretch, is decisive.
        self.assertEqual(biaxial_screen(Coefficients(-150, 50))["status"], "REJECT_FOR_WINDOW")

    def test_same_curve_can_hide_a_bad_path(self):
        k = Coefficients(150, -50)
        points = [(i / 100, sum(x*y for x, y in zip(axial_basis(i/100), (k.c10_kpa, k.c01_kpa))))
                  for i in range(10, 201, 10)]
        fits = compare_models(points, 1)["fits"]
        free = fits["unrestricted_mr"]
        self.assertAlmostEqual(free["c10_kpa"], k.c10_kpa)
        self.assertLess(free["same_curve_check_rmse_kpa"], 1e-9)
        self.assertEqual(free["biaxial_screen"]["status"], "REJECT_FOR_WINDOW")
        self.assertEqual(fits["nonnegative_mr"]["c01_kpa"], 0)
