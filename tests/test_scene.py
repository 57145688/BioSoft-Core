import json,unittest,copy,py_compile,tempfile
from pathlib import Path
from biosoft_scene import Scene
from biosoft_view_projection import project
ROOT=Path(__file__).resolve().parents[1]
class SceneTests(unittest.TestCase):
    def setUp(self):
        self.scene=Scene(graph=json.loads((ROOT/"examples/tet_visual_demo.json").read_text()))
        self.scene.calculate()
    def test_invalidation_and_undo(self):
        s=self.scene
        s.apply({"op":"set_parameter","id":"tet_box","name":"size_mm","value":[120,20,10]})
        self.assertEqual(s.stale,{"tet_box","tet_traction","visual"})
        self.assertEqual(set(s.results()),{"linear_material"})
        s.calculate()
        self.assertAlmostEqual(s.results()["tet_traction"]["loaded_face_mean_ux_mm"],1.2)
        s.undo();self.assertIn("visual",s.stale);s.calculate()
        self.assertAlmostEqual(s.results()["tet_traction"]["loaded_face_mean_ux_mm"],1)
        s.redo();s.calculate()
        self.assertAlmostEqual(s.results()["tet_traction"]["loaded_face_mean_ux_mm"],1.2)
    def test_layer_selection_and_lock(self):
        s=self.scene
        s.apply({"op":"layer_add","name":"Geometry"})
        s.apply({"op":"assign_layer","id":"tet_box","layer":"Geometry"})
        s.select("tet_box")
        s.apply({"op":"layer_state","name":"Geometry","property":"visible","value":False})
        self.assertIsNone(s.selection)
        with self.assertRaises(ValueError):s.select("tet_box")
        s.apply({"op":"layer_state","name":"Geometry","property":"locked","value":True})
        before=s.snapshot()
        with self.assertRaises(ValueError):s.apply({"op":"set_parameter","id":"tet_box","name":"size_mm","value":[1,2,3]})
        self.assertEqual(before,s.snapshot());self.assertFalse(s.stale)
        self.assertEqual(Scene(document=json.loads(json.dumps(before))).snapshot(),before)
    def test_atomic_and_failed_calculation(self):
        s=self.scene;before=s.snapshot()
        with self.assertRaises(ValueError):s.apply({"op":"layer_state","name":"Default","property":"visible","value":"false"})
        self.assertEqual(s.snapshot(),before)
        s.apply({"op":"set_parameter","id":"tet_box","name":"size_mm","value":[0,20,10]})
        with self.assertRaises(ValueError):s.calculate()
        self.assertIn("tet_box",s.stale)
        self.assertNotIn("tet_box",s.results())
        s.undo();s.calculate();self.assertFalse(s.stale)
    def test_projection(self):
        p=[[0,0,0],[10,20,30]]
        self.assertEqual(project(p,"Top",[0,0,0],40),[(0,0),(10,20)])
        self.assertEqual(project(p,"Front",[0,0,0],40),[(0,0),(10,30)])
        self.assertEqual(project(p,"Right",[0,0,0],40),[(0,0),(20,30)])
        a,b=project(p,"Perspective",[0,0,0],40)
        self.assertEqual(a,(0,0));self.assertNotEqual(b,(10,20))
    def test_desktop_source_compiles(self):
        with tempfile.TemporaryDirectory() as d:
            py_compile.compile(str(ROOT/"tools/cad_workbench.py"),cfile=str(Path(d)/"gui.pyc"),doraise=True)

    def test_incremental_execution_counts(self):
        from unittest.mock import patch
        from biosoft_operations import OPERATIONS
        calls=[]
        def wrap(name,fn):
            def run(p,i):
                calls.append(name)
                return fn(p,i)
            return run
        registry={k:(wrap(k,fn),rev) for k,(fn,rev) in OPERATIONS.items()}
        with patch("biosoft_scene.OPERATIONS",registry):
            s=self.scene
            s.calculate()
            self.assertEqual(calls,[])
            s.apply({"op":"set_parameter","id":"tet_box","name":"size_mm","value":[120,20,10]})
            s.calculate()
            self.assertCountEqual(calls,["tet_box","tet_traction","tet_visual"])
            self.assertAlmostEqual(s.results()["tet_traction"]["loaded_face_mean_ux_mm"],1.2)
            calls.clear()
            s.apply({"op":"layer_state","name":"Default","property":"visible","value":False})
            s.calculate()
            self.assertEqual(calls,[])
            s.apply({"op":"set_parameter","id":"tet_box","name":"size_mm","value":[0,20,10]})
            with self.assertRaises(ValueError):s.calculate()
            self.assertEqual(set(s.results()),{"linear_material"})
            self.assertEqual(s.stale,{"tet_box","tet_traction","visual"})

    def test_node_lifecycle(self):
        s=self.scene
        s.apply({"op":"node_add","node":{"id":"mesh2","op":"tet_box","parameters":{"size_mm":[120,20,10],"divisions":[2,2,1]}}})
        before=s.snapshot()
        with self.assertRaises(ValueError):
            s.apply({"op":"node_connect","id":"tet_traction","slot":"mesh","source":"linear_material"})
        self.assertEqual(s.snapshot(),before)
        s.apply({"op":"node_connect","id":"tet_traction","slot":"mesh","source":"mesh2"})
        # Visualization must follow the same mesh as the solution.
        s.apply({"op":"node_connect","id":"visual","slot":"mesh","source":"mesh2"})
        s.calculate()
        self.assertAlmostEqual(s.results()["tet_traction"]["loaded_face_mean_ux_mm"],1.2)
        with self.assertRaises(ValueError):s.apply({"op":"node_remove","id":"mesh2"})
        s.select("tet_box")
        s.apply({"op":"node_remove","id":"tet_box"})
        self.assertIsNone(s.selection)
        self.assertNotIn("tet_box",s.results())
        self.assertNotIn("tet_box",s.stale)
        s.undo()
        self.assertIn("tet_box",s.stale)
        s.calculate()
        s.redo()
        self.assertNotIn("tet_box",s.results())
        self.assertNotIn("tet_box",s.stale)
