import json,math,subprocess,sys,tempfile,unittest
from pathlib import Path
from biosoft_composite_regions import laminate,laminate_recipe,validate_partition
from biosoft_sdf import compile_sdf
from biosoft_scene import Scene
ROOT=Path(__file__).resolve().parents[1]

class CompositeTests(unittest.TestCase):
    def test_partition(self):
        p=laminate(60,20,4,2)
        self.assertEqual(p["volumes_mm3"],{"core":4800,"shell":4800,"total":9600})
        fields=[compile_sdf(r["sdf"]) for r in p["regions"]]
        for z in (-3.5,-1,1,3.5):
            self.assertEqual(sum(f((0,0,z))<0 for f in fields),1)
        for z in (-2,2):
            self.assertEqual(sum(f((0,0,z))==0 for f in fields),2)
        self.assertEqual(sum(f((0,0,5))<0 for f in fields),0)
        self.assertEqual(p["interfaces"][0]["area_mm2"],1200)
        self.assertAlmostEqual(laminate_recipe(p,"ds10","ef30")["total_batch_g"],10.7856)
    def test_reject(self):
        for v in (0,True,float("inf"),-2,1001):
            with self.assertRaises(ValueError):laminate(60,20,4,v)
        p=laminate(60,20,4,2);p["volumes_mm3"]["core"]=1
        with self.assertRaises(ValueError):validate_partition(p)
    def test_scene(self):
        s=Scene(graph=json.loads((ROOT/"examples/laminate_recipe_demo.json").read_text()))
        s.calculate()
        self.assertEqual(len(s.display_geometry()),3)
        old=s.results()["recipe"]["total_batch_g"]
        s.apply({"op":"set_parameter","id":"laminate","name":"length_mm","value":120})
        self.assertEqual(s.stale,{"laminate","recipe"})
        self.assertEqual(s.display_geometry(),[])
        s.calculate()
        self.assertAlmostEqual(s.results()["recipe"]["total_batch_g"],2*old)
        s.undo();s.calculate()
        self.assertAlmostEqual(s.results()["recipe"]["total_batch_g"],old)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"out"
            subprocess.run([sys.executable,str(ROOT/"tools/design_cli.py"),str(ROOT/"examples/laminate_recipe_demo.json"),"--output",str(out)],check=True,capture_output=True)
            self.assertAlmostEqual(json.loads((out/"recipe/result.json").read_text())["total_batch_g"],10.7856)
