"""BRep node chain contract tests; requires build123d."""
import importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from biosoft_brep_nodes import boundary,extrude,offset_node,source

HAS_BUILD123D=importlib.util.find_spec("build123d") is not None
CORE=Path(__file__).resolve().parents[1]

@unittest.skipUnless(HAS_BUILD123D,"build123d not installed (lightweight QA)")
class BrepNodeTests(unittest.TestCase):
    def test_box_chain(self):
        src=source({"source":"box","size_mm":[20,20,5]}, {})
        off=offset_node({"amount_mm":2},{"shape":src})
        face=boundary({},{"shape":off})
        solid=extrude({"height_mm":10},{"face":face})
        self.assertGreater(off.volume,src.volume)
        self.assertGreater(face.area,0)
        self.assertGreater(solid.volume,0)
        self.assertGreaterEqual(len(solid.solids()),1)
    def test_outline_source(self):
        src=source({"source":"outline","points":[[0,0],[40,0],[40,20],[0,20]],"thickness_mm":5}, {})
        self.assertAlmostEqual(src.volume,4000,places=6)
    def test_rejections(self):
        with self.assertRaises(ValueError):source({"source":"torus"}, {})
        with self.assertRaises(ValueError):source({"source":"box","size_mm":[1,2]}, {})
        with self.assertRaises(ValueError):offset_node({"amount_mm":0},{"shape":source({"source":"box","size_mm":[1,1,1]}, {})})
        with self.assertRaises(ValueError):extrude({"height_mm":-1},{"face":None})
        from build123d import Sphere
        with self.assertRaises(ValueError):boundary({},{"shape":Sphere(2)})
    def test_graph_executes(self):
        from biosoft_graph_document import validate_graph
        from biosoft_design_graph import evaluate
        from biosoft_operations import OPERATIONS
        doc={"nodes":[
            {"id":"source_1","op":"brep_source","inputs":{},"parameters":{"source":"box","size_mm":[20,20,5]}},
            {"id":"offset_1","op":"brep_offset","inputs":{"shape":"source_1"},"parameters":{"amount_mm":2}},
            {"id":"boundary_1","op":"brep_boundary","inputs":{"shape":"offset_1"},"parameters":{}},
            {"id":"extrude_1","op":"brep_extrude","inputs":{"face":"boundary_1"},"parameters":{"height_mm":10}}]}
        validate_graph(doc)
        values,_=evaluate(doc["nodes"],OPERATIONS)
        self.assertGreater(values["extrude_1"].volume,0)
    def test_design_cli_exports_chain(self):
        doc={"nodes":[
            {"id":"source_1","op":"brep_source","inputs":{},"parameters":{"source":"box","size_mm":[20,20,5]}},
            {"id":"offset_1","op":"brep_offset","inputs":{"shape":"source_1"},"parameters":{"amount_mm":2}},
            {"id":"boundary_1","op":"brep_boundary","inputs":{"shape":"offset_1"},"parameters":{}},
            {"id":"extrude_1","op":"brep_extrude","inputs":{"face":"boundary_1"},"parameters":{"height_mm":10}}]}
        with tempfile.TemporaryDirectory() as tmp:
            graph=Path(tmp)/"graph.json";graph.write_text(json.dumps(doc),encoding="utf-8")
            out=Path(tmp)/"out"
            done=subprocess.run([sys.executable,str(CORE/"tools/design_cli.py"),str(graph),"--output",str(out)],cwd=CORE,capture_output=True,text=True)
            self.assertEqual(done.returncode,0,done.stderr)
            manifest=json.loads((out/"manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"],"generated")
            self.assertTrue((out/"source_1"/"brep_source.step").is_file())
            self.assertTrue((out/"extrude_1"/"brep_extrude.step").is_file())
            report=json.loads((out/"boundary_1"/"result.json").read_text(encoding="utf-8"))
            self.assertGreater(report["area_mm2"],0)

if __name__=="__main__":unittest.main()
