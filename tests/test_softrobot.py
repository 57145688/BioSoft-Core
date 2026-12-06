"""Soft-robot SOFA scene contract tests; requires build123d and gmsh."""
import importlib.util,json,tempfile,unittest
from pathlib import Path
from biosoft_softrobot import build_softrobot,hollow_box,_sorted_connectivity

HAS=all(importlib.util.find_spec(x) is not None for x in ("build123d","gmsh"))

@unittest.skipUnless(HAS,"build123d/gmsh not installed")
class SoftRobotTests(unittest.TestCase):
    def test_scene_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"scene"
            report=build_softrobot([40,20,10],[30,10,4],out,mesh_size_mm=3.0,pressure_kpa=20)
            self.assertEqual(report["status"],"SCENE_GENERATED")
            self.assertFalse(report["sofa_runtime_verified"])
            self.assertGreater(report["nodes"],0)
            self.assertGreater(report["tetrahedra"],0)
            self.assertGreater(report["cavity_triangles"],0)
            self.assertGreaterEqual(report["fixed_nodes"],3)
            self.assertAlmostEqual(report["volume_mm3"],6800,delta=6800*.05)
            scene=json.loads((out/"scene.json").read_text(encoding="utf-8"))
            nodes=len(scene["body"]["nodes_mm"])
            self.assertTrue(all(0<=n<nodes for tri in scene["cavity"]["triangles"] for n in tri))
            self.assertTrue(all(0<=n<nodes for n in scene["fixation"]["nodes"]))
            self.assertEqual(scene["cavity"]["pressure_kpa"],20)
            runner=(out/"run_sofa.py").read_text(encoding="utf-8")
            for name in ("SurfacePressureConstraint","TetrahedronFEMForceField","PartialFixedProjectiveConstraint"):
                self.assertIn(name,runner)
            for name in ("hollow_body.step","mesh.msh","mesh.json","scene.json","report.json"):
                self.assertTrue((out/name).is_file())
    def test_unsorted_node_tags(self):
        nodes,tets,tris=_sorted_connectivity(
            [40,10,70,20],[[0,0,1],[0,0,0],[1,0,0],[0,1,0]],
            [10,70,20,40],[10,20,70])
        self.assertEqual(nodes.tolist(),[[0,0,0],[0,1,0],[0,0,1],[1,0,0]])
        self.assertEqual(tets.tolist(),[[0,3,1,2]])
        self.assertEqual(tris.tolist(),[[0,1,3]])
        with self.assertRaises(ValueError):
            _sorted_connectivity([40,10,70,20],nodes,[10,70,20,99],[10,20,70])
    def test_wall_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                hollow_box([40,20,10],[39.02,10,4],tmp)
            body=hollow_box([40,20,10],[39,10,4],tmp)
            self.assertAlmostEqual(body["volume_mm3"],6440,places=5)
    def test_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):hollow_box([40,20,10],[40,10,4],tmp)
            with self.assertRaises(ValueError):hollow_box([40,20,10],[39.8,10,4],tmp)
            with self.assertRaises(ValueError):build_softrobot([40,20,10],[30,10,4],Path(tmp)/"bad",mesh_size_mm=.1)
            with self.assertRaises(ValueError):build_softrobot([40,20,10],[30,10,4],Path(tmp)/"bad2",pressure_kpa=-1)

if __name__=="__main__":unittest.main()
