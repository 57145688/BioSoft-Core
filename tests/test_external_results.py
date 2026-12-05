import unittest,xml.etree.ElementTree as ET,tempfile,subprocess,sys,json
from pathlib import Path
from biosoft_tet_mesh import box_mesh
from biosoft_fe_problem import traction_problem
from biosoft_febio_results import review_log,read_final_displacements
from biosoft_sofa import build_scene
ROOT=Path(__file__).resolve().parents[1]
class ExternalResultsTests(unittest.TestCase):
    def setUp(self):
        m={"id":"bench","revision":"1","model":"linear_elastic","parameters":{"young_pa":1e6,"poisson":.3,"density_kg_m3":1000},"source":"synthetic","qualification":"research_only"}
        self.p=traction_problem(box_mesh([100,20,10],[2,2,1]),m,1000)
    def fixture(self,t=1,step=10,zero=False):
        v=self.p["reference_displacements_mm"]
        rows=["Data Record #1",f"Step = {step}",f"Time = {t}","Data = biosoft_displacement"]
        for i in reversed(range(len(v))):rows.append(str(i+1)+","+(",".join(str(x*t) for x in v[i]) if not zero else "0,0,0"))
        return "\n".join(rows)+"\n"
    def test_final(self):
        log=self.fixture(.5,5)+self.fixture()+"N O R M A L   T E R M I N A T I O N\n"
        self.assertEqual(review_log(self.p,log)["comparison"]["status"],"PASS")
        self.assertEqual(review_log(self.p,self.fixture(zero=True)+"NORMAL TERMINATION")["comparison"]["status"],"FAIL")
    def test_febio_413_observed_record(self):
        # Final 18-node record transcribed from P52 operator log, not simulated data.
        final="""Data Record #1
===========================================================================
Step = 10
Time = 1
Data = biosoft_displacement
1,0,0,0
2,0,9.15228163446e-17,-0.00299745670805
3,0,-0.00299745670805,-9.31070434386e-17
4,0,-0.00299745670805,-0.00299745670805
5,0,-0.0059949134161,0
6,0,-0.0059949134161,-0.00299745670805
7,0.0499251992278,-6.77758968939e-16,-1.55895843862e-16
8,0.0499251992278,1.702523581e-16,-0.00299745670805
9,0.0499251992278,-0.00299745670805,-6.41522563425e-16
10,0.0499251992278,-0.00299745670805,-0.00299745670805
11,0.0499251992278,-0.0059949134161,-6.59298807747e-16
12,0.0499251992278,-0.0059949134161,-0.00299745670805
13,0.0998503984555,-1.10942953576e-15,-5.30982986505e-16
14,0.0998503984555,-7.48886861773e-16,-0.00299745670805
15,0.0998503984555,-0.00299745670805,-1.02956665953e-15
16,0.0998503984555,-0.00299745670805,-0.00299745670805
17,0.0998503984555,-0.00599491341609,-1.26854882968e-15
18,0.0998503984555,-0.00599491341609,-0.00299745670805

 N O R M A L   T E R M I N A T I O N
"""
        r=review_log(self.p,final)
        self.assertEqual((r["step"],r["time"]),(10,1.0))
        self.assertEqual(r["comparison"]["status"],"PASS")
        self.assertAlmostEqual(r["comparison"]["max_error_mm"],0.0001496015445,places=12)
        self.assertEqual(r["comparison"]["tolerance_mm"],0.001)
        for bad in (final.replace("18,0.099","17,0.099",1),
                    final.replace("Time = 1","Time = 0.9"),
                    final.replace("N O R M A L","A B N O R M A L")):
            with self.assertRaises(ValueError):review_log(self.p,bad)
    def test_bad(self):
        for log in (self.fixture(.5,5),self.fixture().replace("18,","17,",1),self.fixture().replace("18,","19,",1),self.fixture().replace("18,","18,nan,",1),self.fixture().rsplit("\n",2)[0]):
            with self.assertRaises(ValueError):read_final_displacements(log,18)
        with self.assertRaises(ValueError):review_log(self.p,self.fixture()+"ABNORMAL TERMINATION")
    def test_scene(self):
        x=ET.fromstring(build_scene(self.p));b=x.find("Node")
        self.assertEqual(len(b.find("MechanicalObject").attrib["position"].split()),54)
        self.assertEqual(len(b.find("MeshTopology").attrib["tetrahedra"].split()),96)
        self.assertEqual(b.find("TetrahedronFEMForceField").attrib["method"],"small")
        fixed=[]
        for e in b.findall("PartialFixedProjectiveConstraint"):
            fixed += [3*int(i)+j for i in e.attrib["indices"].split() for j,k in enumerate(e.attrib["fixedDirections"].split()) if k=="1"]
        self.assertEqual(sorted(fixed),self.p["fixed_dofs"])
        f=b.find("ConstantForceField")
        self.assertAlmostEqual(sum(map(float,f.attrib["forces"].split())),.2)
    def test_cli_decks(self):
        with tempfile.TemporaryDirectory() as d:
            for tool,status in (("febio","DECK_GENERATED"),("sofa","SCENE_GENERATED")):
                out=Path(d)/tool
                subprocess.run([sys.executable,str(ROOT/"tools"/(tool+"_benchmark.py")),"--output",str(out)],check=True,capture_output=True)
                report=json.loads((out/"status.json").read_text())
                self.assertEqual(report["status"],status)
                self.assertFalse(report["external_solver_verified"])
