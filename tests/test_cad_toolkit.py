"""CAD toolkit contract tests: primitives, booleans, transforms, STEP roundtrip."""
import importlib.util,math,tempfile,unittest
from pathlib import Path
import biosoft_cad_toolkit as cad

HAS_BUILD123D=importlib.util.find_spec("build123d") is not None

@unittest.skipUnless(HAS_BUILD123D,"build123d not installed (lightweight QA)")
class CadToolkitTests(unittest.TestCase):
    def test_primitive_and_analyze(self):
        box=cad.primitive("box",[10,10,10])
        a=cad.analyze(box)
        self.assertAlmostEqual(a["volume_mm3"],1000,places=7)
        self.assertAlmostEqual(a["area_mm2"],600,places=7)
        self.assertEqual(a["solid_count"],1)
        self.assertEqual(a["bbox_min_mm"],[-5,-5,-5])
        self.assertEqual(a["bbox_max_mm"],[5,5,5])
        self.assertEqual(cad.primitive("sphere",[10]).volume>0,True)
        self.assertAlmostEqual(cad.primitive("cylinder",[5,10]).volume,math.pi*25*10,places=3)
    def test_invalid_primitives(self):
        for kind,values in (("box",[10,10]),("box",[0,10,10]),("cone",[5,5,10]),("unknown",[1,2,3])):
            with self.assertRaises(ValueError):cad.primitive(kind,values)
    def test_boolean_volumes(self):
        a=cad.primitive("box",[10,10,10])
        b=cad.transform(cad.primitive("box",[10,10,10]),"move",[5,0,0])
        self.assertAlmostEqual(cad.boolean("union",a,b).volume,1500,places=6)
        self.assertAlmostEqual(cad.boolean("difference",a,b).volume,500,places=6)
        self.assertAlmostEqual(cad.boolean("intersection",a,b).volume,500,places=6)
        with self.assertRaises(ValueError):cad.boolean("xor",a,b)
    def test_transform_and_rejections(self):
        a=cad.primitive("box",[10,10,10])
        self.assertAlmostEqual(cad.transform(a,"move",[3,4,5]).volume,1000,places=7)
        self.assertAlmostEqual(cad.transform(a,"rotate",[0,0,45]).volume,1000,places=7)
        with self.assertRaises(ValueError):cad.transform(a,"scale",[1,2,3])
    def test_export_and_step_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            box=cad.primitive("box",[10,10,10])
            report=cad.export(box,tmp,"box")
            self.assertEqual(report["status"],"PASS")
            self.assertAlmostEqual(report["brep_volume_mm3"],1000,places=7)
            for name in ("box.step","box.stl","box.glb","box.json"):self.assertTrue((Path(tmp)/name).is_file())
            loaded=cad.import_brep(Path(tmp)/"box.step")
            self.assertAlmostEqual(loaded.volume,1000,places=3)
    def test_import_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad=Path(tmp)/"bad.txt";bad.write_text("not step")
            with self.assertRaises(ValueError):cad.import_brep(bad)
    def test_preview(self):
        rec=cad.preview(cad.primitive("box",[10,10,10]))
        self.assertGreater(len(rec["points_mm"]),0)
        self.assertGreater(len(rec["edges"]),0)

if __name__=="__main__":unittest.main()
