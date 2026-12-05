import unittest
from biosoft_coupon_solver import solve_coupon

class CouponTests(unittest.TestCase):
    def test_reference(self):
        r=solve_coupon(100,100,25000,[1,2])["results"]
        self.assertEqual(r[0]["force_n"],0)
        self.assertAlmostEqual(r[1]["force_n"],4.375)
        self.assertAlmostEqual(r[1]["displacement_mm"],100)
    def test_invalid(self):
        with self.assertRaises(ValueError):solve_coupon(0,100,25000,[1])
