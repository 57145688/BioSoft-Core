import unittest,json,tempfile,subprocess,sys
from pathlib import Path
from biosoft_design_graph import evaluate
from biosoft_graph_document import validate_graph
from biosoft_operations import OPERATIONS
ROOT=Path(__file__).resolve().parents[1]

class ActuationPipelineTests(unittest.TestCase):
    def test_graph(self):
        doc=json.loads((ROOT/"examples/actuation_demo.json").read_text())
        validate_graph(doc)
        v,h=evaluate(doc["nodes"],OPERATIONS)
        self.assertEqual(len(v),8)
        self.assertEqual(len(h),8)
        self.assertAlmostEqual(v["coupon"]["reaction_n"],2.638888888888889)
        self.assertAlmostEqual(v["tendon_drum"]["rotation_rad"],.4)
        self.assertAlmostEqual(v["rotary_load"]["screening_torque_nm"],1.875)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/"result"
            subprocess.run([sys.executable,str(ROOT/"tools/design_cli.py"),str(ROOT/"examples/actuation_demo.json"),"--output",str(out)],cwd=ROOT,check=True,capture_output=True)
            manifest=json.loads((out/"manifest.json").read_text())
            self.assertEqual(len(manifest["nodes"]),8)
            for node in manifest["nodes"].values():
                self.assertTrue((out/node["result"]).is_file())
