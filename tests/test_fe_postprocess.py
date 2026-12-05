import unittest,math,json,struct,tempfile,subprocess,sys
from pathlib import Path
from biosoft_tet_mesh import box_mesh,sub,cross,dot
from biosoft_tet_solver import solve_traction
from biosoft_fe_postprocess import postprocess,glb_bytes,vtk_text
from biosoft_graph_document import validate_graph
from biosoft_result_index import inventory
ROOT=Path(__file__).resolve().parents[1]
class FEPostprocessTests(unittest.TestCase):
    def setUp(self):
        self.doc=json.loads((ROOT/"examples/tet_visual_demo.json").read_text())
        self.mesh=box_mesh([100,20,10],[2,2,1])
        self.mat=self.doc["nodes"][1]["parameters"]["record"]
        self.result=solve_traction(self.mesh,self.mat,10000)
    def test_fields_and_orientation(self):
        d=postprocess(self.mesh,self.result,2)
        self.assertEqual(len(d["surface"]),32)
        self.assertAlmostEqual(max(p[0] for p in d["display_nodes_mm"]),102)
        self.assertAlmostEqual(max(v[0] for v in d["displacements_mm"]),1)
        self.assertTrue(all(abs(v-10000)<1e-6 for v in d["von_mises_pa"]))
        for face in d["surface"]:
            ids=face["nodes"];p=d["display_nodes_mm"]
            a,b,c=[p[i] for i in ids]
            opp=p[next(i for i in d["elements"][face["element"]] if i not in ids)]
            self.assertLess(dot(cross(sub(b,a),sub(c,a)),sub(opp,a)),0)
    def test_glb(self):
        d=postprocess(self.mesh,self.result)
        raw,meta=glb_bytes(d,"von_mises_pa")
        magic,version,size=struct.unpack_from("<4sII",raw)
        self.assertEqual((magic,version,size),(b"glTF",2,len(raw)))
        n,tag=struct.unpack_from("<I4s",raw,12)
        self.assertEqual(tag,b"JSON")
        j=json.loads(raw[20:20+n])
        self.assertEqual(j["meshes"][0]["primitives"][0]["attributes"]["COLOR_0"],2)
        self.assertEqual(j["accessors"][0]["count"],96)
        self.assertAlmostEqual(j["accessors"][0]["max"][0],.101)
        length,tag=struct.unpack_from("<I4s",raw,20+n)
        self.assertEqual(tag,b"BIN\0")
        self.assertEqual(length,j["buffers"][0]["byteLength"])
        self.assertEqual(len(raw),28+n+length)
        self.assertTrue(meta["constant_field"])
        self.assertFalse(glb_bytes(d,"displacement_magnitude_mm")[1]["constant_field"])
    def test_vtk(self):
        d=postprocess(self.mesh,self.result)
        t=vtk_text(d)
        for key in ("POINTS 18 double","CELLS 24 120","CELL_TYPES 24","POINT_DATA 18","CELL_DATA 24","TENSORS stress_pa double"):
            self.assertIn(key,t)
    def test_reject(self):
        with self.assertRaises(ValueError):postprocess(box_mesh([101,20,10],[2,2,1]),self.result)
        with self.assertRaises(ValueError):postprocess(self.mesh,self.result,-1)
        with self.assertRaises(ValueError):postprocess(self.mesh,solve_traction(self.mesh,self.mat,-10000),100)
    def test_cli_and_inventory(self):
        validate_graph(self.doc)
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"run"
            subprocess.run([sys.executable,str(ROOT/"tools/design_cli.py"),str(ROOT/"examples/tet_visual_demo.json"),"--output",str(out)],cwd=ROOT,check=True,capture_output=True)
            manifest=json.loads((out/"manifest.json").read_text())
            self.assertEqual(len(manifest["nodes"]),4)
            self.assertTrue((out/"visual/fields.vtk").is_file())
            records,_=inventory(out)
            self.assertEqual(len(records),2)
            self.assertTrue(all((out/"visual"/name).is_file() for name in ("displacement.glb","stress.glb","fields.json")))
