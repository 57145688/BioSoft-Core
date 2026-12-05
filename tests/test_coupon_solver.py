import unittest
from biosoft_coupon_solver import solve_displacement_coupon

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
