import unittest
from biosoft_field import scalar_field,sample_nearest
from biosoft_coupon_solver import solve_displacement_coupon

class FieldTests(unittest.TestCase):
    def test_nearest(self):
        field=scalar_field([(0,0,0),(10,0,0)],[2,4],"Pa")
        self.assertEqual(sample_nearest(field,(8,0,0))["value"],4)
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            scalar_field([(0,0,0),(0,0,0)],[2,4],"Pa")
class CouponTests(unittest.TestCase):
    def test_reference(self):
        r=solve_displacement_coupon(100,100,25000,0)
        self.assertAlmostEqual(r["reaction_n"],0)
        self.assertAlmostEqual(r["strain_energy_j"],0)
    def test_stretched(self):
        r=solve_displacement_coupon(100,100,25000,50)
        self.assertAlmostEqual(r["reaction_n"],2.638888888888889)
        self.assertAlmostEqual(r["current_area_mm2"]*r["current_length_mm"],10000)
    def test_range(self):
        with self.assertRaises(ValueError):
            solve_displacement_coupon(100,100,25000,-90)
