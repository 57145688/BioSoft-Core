import unittest,json
from pathlib import Path
from biosoft_display_mesh import wireframe,display_records
from biosoft_view_projection import project,new_camera,navigate
from biosoft_scene import Scene
ROOT=Path(__file__).resolve().parents[1]
class DisplayTests(unittest.TestCase):
    def test_edges(self):
        p=[[0,0,0],[1,0,0],[0,1,0],[0,0,1]]
        r=wireframe(p,[[0,1,2,3]],"Tet4")
        self.assertEqual(len(r["edges"]),6)
        self.assertFalse(r["sampled"])
        self.assertTrue(wireframe(p,[[0,1,2,3]],"Tet4",2)["sampled"])
        with self.assertRaises(ValueError):wireframe(p,[[0,1,4]],"bad")
    def test_scene_display(self):
        s=Scene(graph=json.loads((ROOT/"examples/tet_visual_demo.json").read_text()))
        s.calculate()
        self.assertEqual({k for k,r in s.display_geometry()},{"tet_box","visual"})
        s.apply({"op":"set_parameter","id":"tet_box","name":"size_mm","value":[120,20,10]})
        self.assertEqual(s.display_geometry(),[])
        s.calculate()
        self.assertEqual(max(p[0] for k,r in s.display_geometry() if k=="tet_box" for p in r["points_mm"]),120)
        s.apply({"op":"layer_state","name":"Default","property":"visible","value":False})
        self.assertEqual(s.display_geometry(),[])
    def test_camera(self):
        c=new_camera()
        z=navigate(c,"zoom",100)
        self.assertGreater(z["zoom"],1)
        self.assertLessEqual(z["zoom"],20)
        self.assertEqual(c["zoom"],1)
        self.assertEqual(navigate(c,"pan",10,-20)["pan"],[10,-20])
        o=navigate(c,"orbit",50,500)
        self.assertEqual(o["elevation"],89)
        p=[[10,20,30]]
        self.assertNotEqual(project(p,"Perspective",[0,0,0],40),project(p,"Perspective",[0,0,0],40,o["azimuth"],o["elevation"]))
        self.assertEqual(project(p,"Top",[0,0,0],40,o["azimuth"],o["elevation"]),[(10,20)])
