import unittest,math,json,subprocess,sys,tempfile
from pathlib import Path
from biosoft_tet_mesh import box_mesh,determinant
from biosoft_tet_solver import solve_traction
from biosoft_graph_document import validate_graph
from biosoft_design_graph import evaluate
from biosoft_operations import OPERATIONS
ROOT=Path(__file__).resolve().parents[1]

class TetTests(unittest.TestCase):
    def setUp(self):
        self.doc=json.loads((ROOT/"examples/tet_traction_demo.json").read_text())
        self.material=self.doc["nodes"][1]["parameters"]["record"]
    def test_mesh(self):
        m=box_mesh([100,20,10],[2,2,1])
        self.assertEqual(len(m["nodes_mm"]),18)
        self.assertEqual(len(m["elements"]),24)
        self.assertEqual(len(m["boundary_faces"]),32)
        self.assertAlmostEqual(m["volume_mm3"],20000)
        self.assertTrue(all(determinant([m["nodes_mm"][i] for i in t])>0 for t in m["elements"]))
    def test_traction(self):
        for d in ([1,1,1],[2,2,1],[3,2,2]):
            m=box_mesh([100,20,10],d)
            r=solve_traction(m,self.material,10000)
            self.assertAlmostEqual(r["loaded_face_mean_ux_mm"],1,places=8)
            self.assertLess(r["max_displacement_error_mm"],1e-8)
            self.assertAlmostEqual(r["applied_force_n"],2)
            self.assertAlmostEqual(r["support_reaction_x_n"],-2)
            self.assertLess(r["free_residual_max_n"],1e-8)
            self.assertAlmostEqual(r["strain_energy_j"],.001)
            for s in r["element_stress_pa"]:
                self.assertAlmostEqual(s[0],10000,places=6)
                self.assertTrue(all(abs(v)<1e-6 for v in s[1:]))
    def test_zero_and_compression(self):
        m=box_mesh([100,20,10],[1,1,1])
        self.assertAlmostEqual(solve_traction(m,self.material,0)["loaded_face_mean_ux_mm"],0)
        self.assertAlmostEqual(solve_traction(m,self.material,-10000)["loaded_face_mean_ux_mm"],-1)
    def test_reject(self):
        with self.assertRaises(ValueError):box_mesh([100,20,10],[0,1,1])
        m=box_mesh([100,20,10],[1,1,1])
        with self.assertRaises(ValueError):solve_traction(m,self.material,50000)
        m["elements"][0][0]=m["elements"][0][1]
        with self.assertRaises(ValueError):solve_traction(m,self.material,10000)
    def test_graph_and_cli(self):
        validate_graph(self.doc)
        v,_=evaluate(self.doc["nodes"],OPERATIONS)
        self.assertAlmostEqual(v["tet_traction"]["loaded_face_mean_ux_mm"],1)
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/"run"
            subprocess.run([sys.executable,str(ROOT/"tools/design_cli.py"),str(ROOT/"examples/tet_traction_demo.json"),"--output",str(out)],cwd=ROOT,check=True,capture_output=True)
            self.assertEqual(json.loads((out/"tet_traction/result.json").read_text()),v["tet_traction"])
            self.assertEqual(len(json.loads((out/"manifest.json").read_text())["nodes"]),3)
