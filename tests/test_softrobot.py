"""Soft-robot SOFA scene contract tests; requires build123d and gmsh."""
import importlib.util,json,tempfile,unittest
from pathlib import Path
from biosoft_softrobot import build_softrobot,hollow_box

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
    def test_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):hollow_box([40,20,10],[40,10,4],tmp)
            with self.assertRaises(ValueError):hollow_box([40,20,10],[39.8,10,4],tmp)
            with self.assertRaises(ValueError):build_softrobot([40,20,10],[30,10,4],Path(tmp)/"bad",mesh_size_mm=.1)
            with self.assertRaises(ValueError):build_softrobot([40,20,10],[30,10,4],Path(tmp)/"bad2",pressure_kpa=-1)

if __name__=="__main__":unittest.main()
