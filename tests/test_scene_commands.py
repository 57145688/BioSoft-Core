import json,unittest
from pathlib import Path
from biosoft_scene import Scene,validate_command
from tools.scene_cli import replay
ROOT=Path(__file__).resolve().parents[1]
class CommandTests(unittest.TestCase):
    def setUp(self):
        self.graph=json.loads((ROOT/"examples/tet_visual_demo.json").read_text())
        self.scene=Scene(graph=self.graph)
    def test_invalid_envelopes(self):
        before=self.scene.snapshot()
        for command in ([],{},{"op":[]},{"op":"undo","extra":1},
                        {"op":"set_parameter","id":"tet_box","name":"size_mm"},
                        {"op":"select","id":3},{"op":"layer_state","name":"Default","property":"visible","value":1},
                        {"op":"node_add","node":[]},{"op":"calculate","extra":True}):
            with self.subTest(command=command):
                with self.assertRaises(ValueError):self.scene.apply(command)
                self.assertEqual(self.scene.snapshot(),before)
        self.assertFalse(self.scene.undo())
    def test_shared_calculation(self):
        with self.assertRaises(ValueError):self.scene.apply({"op":"calculate"},allowed_ops={"tet_box"})
        self.assertFalse(self.scene.results())
        commands=[{"op":"set_parameter","id":"tet_box","name":"size_mm","value":[120,20,10]},{"op":"calculate"}]
        for c in commands:self.scene.apply(c)
        result=replay(self.graph,commands)
        self.assertEqual(result["results"],self.scene.results())
        self.assertAlmostEqual(result["results"]["tet_traction"]["loaded_face_mean_ux_mm"],1.2)
        self.assertEqual(result["stale"],[])
    def test_cli_error_index(self):
        with self.assertRaisesRegex(ValueError,"command 2 failed"):
            replay(self.graph,[{"op":"calculate"},{"op":"undo","extra":1}])
    def test_clear_selection(self):
        self.scene.apply({"op":"select","id":"tet_box"})
        self.scene.apply({"op":"select","id":None})
        self.assertIsNone(self.scene.selection)
