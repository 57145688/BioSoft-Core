import unittest
from biosoft_sdf_mesh import grid_plan
class GridTests(unittest.TestCase):
    def test_spacing(self):
        _,_,n,s=grid_plan([0,0,0],[10,11,12],3)
        self.assertEqual(n,(5,5,5))
        self.assertEqual(s,(2.5,2.75,3))
    def test_limit(self):
        with self.assertRaises(ValueError):grid_plan([0,0,0],[100,100,100],1)
    def test_invalid(self):
        with self.assertRaises(ValueError):grid_plan([0,0,0],[1,1,1],0)
