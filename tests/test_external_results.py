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
