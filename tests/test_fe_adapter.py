import unittest,xml.etree.ElementTree as ET
from biosoft_tet_mesh import box_mesh
from biosoft_fe_problem import traction_problem
from biosoft_febio import build_deck,compare_displacements
from biosoft_tet_solver import solve_traction

class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.mesh=box_mesh([100,20,10],[2,2,1])
        self.mat={"id":"benchmark","revision":"1","model":"linear_elastic","parameters":{"young_pa":1e6,"poisson":.3,"density_kg_m3":1000},"source":"synthetic","qualification":"research_only"}
        self.p=traction_problem(self.mesh,self.mat,1000)
    def test_shared_load(self):
        self.assertAlmostEqual(sum(v[0] for v in self.p["nodal_forces_n"]),.2)
        self.assertEqual(len(self.p["fixed_dofs"]),9)
    def test_deck(self):
        x=ET.fromstring(build_deck(self.p))
        self.assertEqual(len(x.findall("./Mesh/Nodes/node")),18)
        self.assertEqual(len(x.findall("./Mesh/Elements/elem")),24)
        self.assertAlmostEqual(sum(float(v.text) for v in x.findall("./Loads/nodal_load/scale")),.2)
        self.assertEqual(float(x.find("./Material/material/E").text),1)
        self.assertAlmostEqual(float(x.find("./Material/material/density").text),1e-9)
        self.assertEqual(len(x.findall("./Boundary/bc")),3)
    def test_febio_413_control(self):
        control=ET.fromstring(build_deck(self.p)).find("Control")
        self.assertEqual(control.findtext("analysis"),"STATIC")
        self.assertAlmostEqual(int(control.findtext("time_steps"))*float(control.findtext("step_size")),1.0)
        solver=control.find("solver")
        self.assertIsNotNone(solver)
        self.assertEqual(solver.get("type"),"solid")
        self.assertEqual(solver.findtext("max_refs"),"15")
        self.assertEqual(solver.find("qn_method").get("type"),"BFGS")
    def test_internal_comparison(self):
        r=solve_traction(self.mesh,self.mat,1000)
        self.assertEqual(compare_displacements(self.p,r["displacements_mm"])["status"],"PASS")
        self.assertEqual(compare_displacements(self.p,[[0,0,0]]*18)["status"],"FAIL")
    def test_reject(self):
        with self.assertRaises(ValueError):build_deck(traction_problem(self.mesh,self.mat,10000))
        self.p["fixed_dofs"]=[]
        with self.assertRaises(ValueError):build_deck(self.p)
        with self.assertRaises(ValueError):compare_displacements(self.p,[])
