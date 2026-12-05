import unittest, math
from biosoft_pneumatic import sealed_chamber,chamber_response
from biosoft_drive import static_rotary_load,spring_joint
class PneumaticTests(unittest.TestCase):
    def test_sealed(self):
        r=sealed_chamber(101325,1e-5,2e-5)
        self.assertAlmostEqual(r["pressure_abs_pa"],50662.5)
        self.assertLess(r["pressure_gauge_pa"],0)
    def test_response(self):
        r=chamber_response(101325,121325,1e-5,1e-10,1,100)
        s=r["samples"]
        self.assertAlmostEqual(s[0]["pressure_abs_pa"],101325)
        self.assertTrue(all(a["pressure_abs_pa"]<=b["pressure_abs_pa"]<=121325 for a,b in zip(s,s[1:])))
        self.assertAlmostEqual(s[-1]["pressure_abs_pa"],121325-20000*math.exp(-1/r["time_constant_s"]))
    def test_discharge(self):
        r=chamber_response(121325,101325,1e-5,1e-10,1)
        self.assertLess(r["samples"][-1]["pressure_abs_pa"],121325)
    def test_invalid(self):
        with self.assertRaises(ValueError):sealed_chamber(0,1,1)
        with self.assertRaises(ValueError):chamber_response(1,2,1,1,1,0)
class DriveTests(unittest.TestCase):
    def test_rotary(self):
        r=static_rotary_load(20,50,math.pi/2,.8,1.5)
        self.assertAlmostEqual(r["load_torque_nm"],1)
        self.assertAlmostEqual(r["screening_torque_nm"],1.875)
    def test_spring(self):
        r=spring_joint(.5,0,2)
        self.assertAlmostEqual(r["restoring_torque_nm"],-1)
        self.assertAlmostEqual(r["stored_energy_j"],.25)
    def test_invalid(self):
        with self.assertRaises(ValueError):static_rotary_load(1,1,0,0)
        with self.assertRaises(ValueError):spring_joint(0,0,-1)
