import unittest,math,json,subprocess,sys,tempfile,py_compile
from pathlib import Path
from biosoft_recipe import catalog,recipe,dual_recipe,fit_recipe_material
from biosoft_scene import Scene
from biosoft_materials import neo_hookean_nominal
ROOT=Path(__file__).resolve().parents[1]
class RecipeTests(unittest.TestCase):
    def test_catalog(self):
        c=catalog()
        self.assertEqual(len(c),6)
        self.assertEqual(c["ds20"]["shore_scale"],"A")
        self.assertEqual(c["ef30"]["shore_scale"],"00")
        self.assertAlmostEqual(c["ds10"]["tensile_pa"],3275009.714175)
        self.assertFalse(c["ds10"]["procurement_verified"])
        c["ds10"]["shore"]=99
        self.assertEqual(catalog()["ds10"]["shore"],10)
    def test_recipe(self):
        for ratio in (0,.5,1,1.5,2):
            d=recipe("ds10",250,ratio)
            self.assertAlmostEqual(sum(d["components_g"].values()),250)
            self.assertEqual(d["components_g"]["A"],d["components_g"]["B"])
            if ratio:self.assertIsNone(d["density_g_cm3"]);self.assertIsNone(d["cure_hours"])
            self.assertIsNone(d["constitutive_model"])
        self.assertEqual(recipe("ds10",250,.5)["target_shore"],{"scale":"00","value":30})
    def test_composite(self):
        d=dual_recipe("ds20","ef30",60000,40000,5)
        self.assertAlmostEqual(d["total_batch_g"],(64.8+42.8)*1.05)
        self.assertEqual(d["interface"]["status"],"UNTESTED")
        self.assertAlmostEqual(sum(x["A_g"]+x["B_g"] for x in d["bom"]),d["total_batch_g"])
        self.assertEqual(len(dual_recipe("ef30","ef30",1000,2000)["bom"]),1)
    def test_invalid(self):
        for args in (("unknown",100,0),("ef30",100,.5),("ds10",float("nan"),0),("ds10",100,.7),("ds10",0,0)):
            with self.assertRaises(ValueError):recipe(*args)
        for v in (-1,0,float("inf")):
            with self.assertRaises(ValueError):dual_recipe("ds10","ef30",v,1000)
        with self.assertRaises(ValueError):dual_recipe("ds10","ef30",1000,1000,51)
    def test_fitting_and_graph(self):
        d=recipe("ds10",100);samples=[[x,neo_hookean_nominal(x,25000)] for x in (1,1.2,1.5)]
        identity={"grade_id":"ds10","grade_revision":"2026-12-06","batch_mass_g":100,"softener_parts":0}
        r=fit_recipe_material(d,samples,"coupon","1","synthetic test fixture only",1070,identity)
        self.assertAlmostEqual(r["material"]["parameters"]["shear_pa"],25000)
        self.assertEqual(r["material"]["qualification"],"research_only")
        with self.assertRaises(ValueError):fit_recipe_material(d,samples,"coupon","1","",1070,identity)
        graph={"nodes":[{"id":"mix","op":"silicone_recipe","parameters":{"grade_id":"ds10","mass_g":100}},
        {"id":"fit","op":"recipe_fit","inputs":{"recipe":"mix"},"parameters":{"samples":samples,"identifier":"coupon","revision":"1","test_source":"synthetic fixture","measured_density_kg_m3":1070,"tested_recipe":identity}}]}
        s=Scene(graph=graph);s.calculate()
        s.apply({"op":"set_parameter","id":"mix","name":"mass_g","value":200})
        self.assertEqual(s.stale,{"mix","fit"})
        with self.assertRaises(ValueError):s.calculate()
        s.undo();s.calculate()
        self.assertEqual(s.results()["fit"]["recipe"]["batch_mass_g"],100)
    def test_cli_and_compile(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"out"
            subprocess.run([sys.executable,str(ROOT/"tools/recipe_cli.py"),str(ROOT/"examples/dual_silicone_recipe.json"),"--output",str(out)],check=True,capture_output=True)
            self.assertEqual({p.name for p in out.iterdir()},{"recipe.json","bom.csv","process_card.txt"})
            self.assertEqual(json.loads((out/"recipe.json").read_text())["qualification"],"research_only")
            for f in ("recipe_lab","cad_workbench","studio"):
                py_compile.compile(str(ROOT/"tools"/(f+".py")),cfile=str(Path(d)/(f+".pyc")),doraise=True)
