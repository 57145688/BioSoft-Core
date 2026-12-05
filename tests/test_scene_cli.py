import json,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class SceneCLITests(unittest.TestCase):
    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);cmd=p/"commands.json";out=p/"result.json"
            commands=[{"op":"calculate"},{"op":"set_parameter","id":"tet_box","name":"size_mm","value":[120,20,10]},{"op":"calculate"}]
            cmd.write_text(json.dumps(commands))
            args=[sys.executable,str(ROOT/"tools/scene_cli.py"),str(ROOT/"examples/tet_visual_demo.json"),str(cmd),"--output",str(out)]
            subprocess.run(args,check=True,capture_output=True)
            data=json.loads(out.read_text())
            self.assertEqual(data["stale"],[])
            self.assertAlmostEqual(data["results"]["tet_traction"]["loaded_face_mean_ux_mm"],1.2)
            before=out.read_bytes()
            self.assertNotEqual(subprocess.run(args,capture_output=True).returncode,0)
            self.assertEqual(out.read_bytes(),before)
            out.unlink()
            commands.append({"op":"node_remove","id":"tet_box"})
            cmd.write_text(json.dumps(commands))
            failure=subprocess.run(args,capture_output=True,text=True)
            self.assertNotEqual(failure.returncode,0)
            self.assertIn("command 4 failed",failure.stderr)
            self.assertFalse(out.exists())
