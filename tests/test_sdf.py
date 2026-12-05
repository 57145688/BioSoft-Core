import unittest
from biosoft_sdf import compile_sdf
class SDFTests(unittest.TestCase):
    def setUp(self):
        self.s={"op":"sphere","center":[0,0,0],"radius":10}
    def test_sphere(self):
        f=compile_sdf(self.s)
        for p,d in [([0,0,0],-10),([10,0,0],0),([15,0,0],5)]:
            self.assertAlmostEqual(f(p),d)
    def test_box(self):
        f=compile_sdf({"op":"box","center":[0,0,0],"half_size":[2,3,4]})
        self.assertEqual(f([0,0,0]),-2)
        self.assertAlmostEqual(f([5,7,4]),5)
    def test_difference(self):
        f=compile_sdf({"op":"difference","a":self.s,"b":dict(self.s,radius=4)})
        self.assertGreater(f([0,0,0]),0)
        self.assertLess(f([6,0,0]),0)
        self.assertGreater(f([12,0,0]),0)
    def test_offset(self):
        f=compile_sdf({"op":"offset","child":self.s,"distance":2})
        self.assertAlmostEqual(f([12,0,0]),0)
    def test_invalid(self):
        with self.assertRaises(ValueError):compile_sdf(dict(self.s,radius=0))
