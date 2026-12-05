import unittest,json
from pathlib import Path
from biosoft_scene import Scene
ROOT=Path(__file__).resolve().parents[1]
class DisplayGeometryTests(unittest.TestCase):
    def test_brep(self):
        s=Scene(graph=json.loads((ROOT/"examples/design_graph_demo.json").read_text()))
        s.calculate()
        records=s.display_geometry()
        self.assertTrue(any(r["representation"].startswith("BRep") for _,r in records))
        self.assertTrue(all(r["edges"] for _,r in records))
    def test_sdf(self):
        s=Scene(graph=json.loads((ROOT/"examples/implicit_shell_demo.json").read_text()))
        s.calculate()
        r=next(r for _,r in s.display_geometry() if r["representation"]=="SDF sampled mesh")
        self.assertAlmostEqual(max(p[0] for p in r["points_mm"]),20,places=3)
        self.assertTrue(r["edges"])
