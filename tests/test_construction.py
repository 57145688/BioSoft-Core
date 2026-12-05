import json,unittest,math,py_compile,tempfile
from pathlib import Path
from biosoft_scene import Scene
from biosoft_construction import WORLD,to_world,to_local,parse_point,command_from_text,nearest_snap
ROOT=Path(__file__).resolve().parents[1]
class ConstructionTests(unittest.TestCase):
    def setUp(self):
        self.s=Scene(graph={"nodes":[{"id":"base","op":"polyline","parameters":{"points_mm":[[0,0,0],[10,0,0]]}}]})
    def command(self,t,snap=None):
        return self.s.apply(command_from_text(t,self.s.snapshot(),snap))
    def test_plane(self):
        self.command("CPlane XZ 10,20,30")
        p=self.s.snapshot()["cplane"]
        self.assertEqual(to_world(p,[2,3,4]),[12,16,33])
        self.assertEqual(to_local(p,[12,16,33]),[2,3,4])
        self.assertEqual(parse_point("w:1,2,3",p),[1,2,3])
        self.command("Line arm 0,0 @5,2,0")
        self.s.calculate()
        self.assertEqual(self.s.results()["arm"]["points_mm"],[[10,20,30],[15,20,32]])
        self.assertAlmostEqual(self.s.results()["arm"]["length_mm"],math.sqrt(29))
        self.assertEqual(Scene(document=json.loads(json.dumps(self.s.snapshot()))).snapshot(),self.s.snapshot())
    def test_transform_undo(self):
        self.command("Move base 1,2,3")
        self.command("Rotate base 90 w:1,2,3")
        self.command("Scale base 2 w:1,2,3")
        self.s.calculate()
        v=self.s.results()["base"]
        self.assertAlmostEqual(v["length_mm"],20)
        for a,b in zip(v["points_mm"][1],[1,22,3]):self.assertAlmostEqual(a,b)
        self.s.undo();self.assertIn("base",self.s.stale)
        self.s.calculate();self.assertAlmostEqual(self.s.results()["base"]["length_mm"],10)
        self.s.redo();self.s.calculate();self.assertAlmostEqual(self.s.results()["base"]["length_mm"],20)
    def test_snap(self):
        self.s.calculate()
        hit=nearest_snap(self.s.display_geometry(),lambda p:p[:2],(5,0),"midpoint",1)
        self.assertEqual(hit["point_mm"],[5,0,0])
        self.command("Line snapped snap w:5,5,0",hit["point_mm"])
        self.s.calculate();self.assertAlmostEqual(self.s.results()["snapped"]["length_mm"],5)
        self.assertIsNone(nearest_snap(self.s.display_geometry(),lambda p:p[:2],(100,100),"endpoint",1))
    def test_invalid_and_locked(self):
        before=self.s.snapshot()
        for t in ("CPlane ZZ","Line bad 0,0 0,0","Line bad nan,0 1,0","Line bad @1,1 2,2"):
            with self.assertRaises(ValueError):self.command(t)
        self.assertEqual(self.s.snapshot(),before)
        self.s.apply({"op":"layer_state","name":"Default","property":"locked","value":True})
        with self.assertRaises(ValueError):self.command("Move base 1,0,0")
    def test_graph_apply(self):
        old=self.s.snapshot()["graph"];new=json.loads(json.dumps(old))
        new["nodes"][0]["parameters"]["points_mm"]=[[0,0,0],[20,0,0]]
        self.s.calculate()
        self.s.apply({"op":"replace_graph","expected_graph":old,"graph":new})
        self.assertEqual(self.s.stale,{"base"})
        self.s.calculate();self.assertEqual(self.s.results()["base"]["length_mm"],20)
        with self.assertRaises(ValueError):self.s.apply({"op":"replace_graph","expected_graph":old,"graph":old})
        self.s.undo();self.s.calculate();self.assertEqual(self.s.results()["base"]["length_mm"],10)
        self.s.apply({"op":"layer_state","name":"Default","property":"locked","value":True})
        with self.assertRaises(ValueError):self.s.apply({"op":"replace_graph","expected_graph":old,"graph":new})
    def test_sources_compile(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("cad_workbench","node_editor"):
                py_compile.compile(str(ROOT/"tools"/(name+".py")),cfile=str(Path(d)/(name+".pyc")),doraise=True)
