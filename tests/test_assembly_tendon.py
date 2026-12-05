import unittest,math
from biosoft_assembly import frame,transform,compose,inverse,revolute_chain
from biosoft_tendon import path_length_mm,drum_motion
class AssemblyTests(unittest.TestCase):
    def test_frame(self):
        f=frame((2,3,0),(0,0,1),math.pi/2)
        for actual,want in zip(transform(f,(1,0,0)),(2,4,0)):self.assertAlmostEqual(actual,want)
    def test_inverse(self):
        f=frame((2,3,4),(1,2,3),1.2)
        for a,b in zip(transform(inverse(f),transform(f,(1,2,3))),(1,2,3)):self.assertAlmostEqual(a,b)
    def test_chain(self):
        j=[{"id":k,"offset_mm":o,"axis":[0,0,1],"limits_rad":[-2,2]} for k,o in [("a",[0,0,0]),("b",[10,0,0])]]
        f=revolute_chain(j,[math.pi/2,0])["b"]
        for a,b in zip(transform(f,(0,0,0)),(0,10,0)):self.assertAlmostEqual(a,b)
        with self.assertRaises(ValueError):revolute_chain(j,[3,0])
class TendonTests(unittest.TestCase):
    def test_length(self):
        self.assertAlmostEqual(path_length_mm([(0,0,0),(3,4,0),(3,4,12)]),17)
    def test_drum(self):
        r=drum_motion(100,110,5,20)
        self.assertAlmostEqual(r["rotation_rad"],2)
        self.assertAlmostEqual(r["ideal_drum_torque_nm"],.1)
    def test_invalid(self):
        with self.assertRaises(ValueError):drum_motion(1,1,0,1)
