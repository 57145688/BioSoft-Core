import unittest,math,json,subprocess,sys,tempfile
from pathlib import Path
from biosoft_coupled_equilibrium import solve_equilibrium
from biosoft_material_library import from_fit
from biosoft_materials import fit_neo_hookean
from biosoft_design_graph import evaluate
from biosoft_graph_document import validate_graph
from biosoft_operations import OPERATIONS
ROOT=Path(__file__).resolve().parents[1]

class EquilibriumTests(unittest.TestCase):
    def setUp(self):
        fit=fit_neo_hookean([(x,25000*(x-x**-2)) for x in (1,1.2,1.5)])
        self.m=from_fit(fit,"synthetic","1","analytical benchmark",1000)
        self.p=dict(initial_abs_pa=120000,initial_volume_m3=1e-5,piston_area_mm2=100,coupon_length_mm=100,coupon_area_mm2=100,max_extension_mm=50)
    def test_known_equilibrium(self):
        p=dict(self.p)
        p["initial_abs_pa"]=(101325+25000*(1.1-1.1**-2))*1.1
        r=solve_equilibrium(self.m,**p)
        self.assertAlmostEqual(r["extension_mm"],10,places=5)
        self.assertLessEqual(abs(r["residual_n"]),r["force_tolerance_n"])
        self.assertAlmostEqual(r["pressure_abs_pa"]*r["volume_m3"],p["initial_abs_pa"]*p["initial_volume_m3"])
    def test_zero(self):
        r=solve_equilibrium(self.m,**dict(self.p,initial_abs_pa=101325))
        self.assertEqual(r["extension_mm"],0)
    def test_no_equilibrium(self):
        with self.assertRaisesRegex(ValueError,"no free equilibrium"):
            solve_equilibrium(self.m,**dict(self.p,max_extension_mm=.01))
    def test_invalid(self):
        for patch in (dict(initial_abs_pa=100000),dict(piston_area_mm2=0),dict(max_extension_mm=201)):
            with self.assertRaises(ValueError):solve_equilibrium(self.m,**dict(self.p,**patch))
    def test_material_sensitivity(self):
        a=solve_equilibrium(self.m,**self.p)
        m=json.loads(json.dumps(self.m))
        m["parameters"]["shear_pa"]*=2
        b=solve_equilibrium(m,**self.p)
        self.assertLess(b["extension_mm"],a["extension_mm"])
    def test_graph_and_cli(self):
        src=ROOT/"examples/coupled_equilibrium_demo.json"
        doc=json.loads(src.read_text())
        validate_graph(doc)
        values,_=evaluate(doc["nodes"],OPERATIONS)
        self.assertTrue(values["equilibrium"]["converged"])
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"run"
            subprocess.run([sys.executable,str(ROOT/"tools/design_cli.py"),str(src),"--output",str(out)],cwd=ROOT,check=True,capture_output=True)
            result=json.loads((out/"equilibrium/result.json").read_text())
            self.assertEqual(result,values["equilibrium"])
            self.assertEqual(len(json.loads((out/"manifest.json").read_text())["nodes"]),3)
