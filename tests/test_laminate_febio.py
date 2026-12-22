import os
import unittest
import xml.etree.ElementTree as ET
from copy import deepcopy
from biosoft_composite_regions import laminate
from biosoft_laminate_mesh import laminate_mesh
from biosoft_laminate_febio import laminate_problem,build_laminate_deck,review_laminate_log
from biosoft_laminate_materials import constrained_patch

class LaminateFebioTests(unittest.TestCase):
    def setUp(self):
        self.p=laminate_problem(laminate_mesh(laminate(60,20,4,2)))
    def test_contract_and_deck(self):
        p=self.p
        self.assertAlmostEqual(sum(f[2] for f in p["nodal_forces_n"]),1.2)
        self.assertAlmostEqual(max(v[2] for v in p["reference_displacements_mm"]),.005)
        self.assertEqual(len(p["fixed_dofs"]),81)
        x=ET.fromstring(build_laminate_deck(p))
        self.assertEqual(len(x.findall("Material/material")),2)
        self.assertEqual(len(x.findall("Mesh/Nodes/node")),36)
        self.assertEqual(len(x.findall("Mesh/Elements/elem")),72)
        self.assertEqual({int(e.get("id")) for e in x.findall("Mesh/Elements/elem")},set(range(1,73)))
        self.assertEqual({e.get("name"):e.get("mat") for e in x.findall("MeshDomains/SolidDomain")},
                         {"lower_face":"shell","core":"core","upper_face":"shell"})
        self.assertEqual([float(e.text) for e in x.findall("Material/material/E")],[1,2])
        self.assertEqual({e.text for e in x.findall("Loads/nodal_load/dof")},{"z"})
        logfile=x.find("Output/logfile")
        self.assertEqual(logfile.find("element_data").get("data"),"sx;sy;sz;sxy;syz;sxz")
        self.assertEqual(logfile.find("element_data").get("name"),"biosoft_stress")
    def stress_rows(self):
        # Parser converts from FEBio logfile units (MPa, N/mm^2) to Pa.
        # The mock fixture must therefore use FEBio-native (MPa) values.
        raw=constrained_patch(self.p["mesh"],self.p["core_young_pa"],self.p["face_young_pa"],
                              self.p["poisson"],self.p["traction_pa"])["element_stress_pa"]
        return [[x/1e6 for x in row] for row in raw]
    def record(self,name,rows):
        body="\n".join(str(i)+","+",".join(map(str,row)) for i,row in enumerate(rows,1))
        return "Data Record #1\n=======\nStep = 10\nTime = 1\nData = "+name+"\n"+body+"\n"
    def displacement_record(self):
        rows="\n".join(",".join(map(str,[i,*v])) for i,v in enumerate(self.p["reference_displacements_mm"],1))
        return "Data Record #1\n=======\nStep = 10\nTime = 1\nData = biosoft_displacement\n"+rows+"\n"
    def test_element_stress_parser_and_comparison(self):
        log=self.displacement_record()+self.record("biosoft_stress",self.stress_rows())+"NORMAL TERMINATION\n"
        r=review_laminate_log(self.p,log,require_stress=True)
        self.assertEqual(r["comparison"]["status"],"PASS")
        self.assertEqual(r["stress_review"]["comparison"]["status"],"PASS")
        self.assertAlmostEqual(r["stress_review"]["comparison"]["tolerance_pa"],10)
        self.assertEqual(len(r["stress_review"]["element_stress_pa"]),72)
        bad=[row[:] for row in self.stress_rows()]
        bad[0][2]+=100
        r=review_laminate_log(self.p,self.displacement_record()+self.record("biosoft_stress",bad)+"NORMAL TERMINATION\n",require_stress=True)
        self.assertEqual(r["stress_review"]["comparison"]["status"],"FAIL")
    def test_element_stress_rejections(self):
        good=self.record("biosoft_stress",self.stress_rows())
        bad=[
            good.replace("1,","2,",1),
            good.rsplit("\n",2)[0],
            good.replace("Time = 1","Time = 0.9"),
            good.replace("Data = biosoft_stress","Data = biosoft_other"),
        ]
        for text in bad:
            with self.assertRaises(ValueError):review_laminate_log(self.p,self.displacement_record()+text+"NORMAL TERMINATION\n",require_stress=True)
        with self.assertRaises(ValueError):review_laminate_log(self.p,self.displacement_record()+"NORMAL TERMINATION\n",require_stress=True)
    def test_mixed_final_increments_are_rejected(self):
        displacement=self.displacement_record()
        stress=self.record("biosoft_stress",self.stress_rows())
        cases=[
            (displacement,stress.replace("Step = 10","Step = 9")),
            (displacement.replace("Time = 1","Time = 0.999999992"),
             stress.replace("Time = 1","Time = 1.000000008")),
        ]
        for d,s in cases:
            for require_stress in (False,True):
                with self.subTest(d=d.splitlines()[2:4],s=s.splitlines()[2:4],required=require_stress):
                    with self.assertRaisesRegex(ValueError,"different final increments"):
                        review_laminate_log(self.p,d+s+"NORMAL TERMINATION\n",require_stress=require_stress)

    def test_final_increment_accepts_small_rounding(self):
        displacement=self.displacement_record()
        stress=self.record("biosoft_stress",self.stress_rows()).replace("Time = 1","Time = 1.000000008")
        result=review_laminate_log(self.p,displacement+stress+"NORMAL TERMINATION\n",require_stress=True)
        self.assertEqual(result["step"],result["stress_review"]["step"])
        self.assertEqual(result["stress_review"]["comparison"]["status"],"PASS")

    @unittest.skipUnless(os.name=="posix","POSIX executable test stub")
    def test_cli_refuses_mixed_increment_outputs(self):
        import json,shutil,subprocess,sys,tempfile
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        displacement=self.displacement_record()
        stress=self.record("biosoft_stress",self.stress_rows())
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            stub=base/"test_solver"
            shell=shutil.which("sh")
            self.assertIsNotNone(shell)
            stub.write_text("#!"+shell+"\n"
                "while [ \"$#\" -gt 0 ]; do\n"
                "  case \"$1\" in\n"
                "    -o) shift; cat \"$(dirname \"$0\")/fixture.log\" > \"$1\" ;;\n"
                "    -p) shift; printf 'test-only placeholder' > \"$1\" ;;\n"
                "  esac\n"
                "  shift\n"
                "done\n")
            stub.chmod(0o700)
            for name,step,code,state in (
                ("same","10",0,"DISPLACEMENT_STRESS_MATCH_REVIEW_REQUIRED"),
                ("mixed","9",1,"REVIEW_NOT_CONFIRMED"),
            ):
                with self.subTest(name=name):
                    (base/"fixture.log").write_text(displacement+stress.replace("Step = 10","Step = "+step)+"NORMAL TERMINATION\n")
                    out=base/name
                    proc=subprocess.run([sys.executable,str(root/"tools/febio_laminate_benchmark.py"),
                        "--output",str(out),"--febio",str(stub)],capture_output=True,timeout=60)
                    status=json.loads((out/"status.json").read_text())
                    self.assertEqual(status["returncode"],0)  # Stub exits normally for both cases.
                    self.assertEqual(proc.returncode,code,proc.stdout.decode())
                    self.assertEqual(status["status"],state)
                    self.assertEqual((out/"result_review.json").is_file(),code==0)
                    if code:self.assertIn("different final increments",status["error"])

    def test_log_parser_fixture(self):
        # Synthetic parser fixture only: this is not a native solver transcript.
        rows="\n".join(",".join(map(str,[i,*v])) for i,v in enumerate(self.p["reference_displacements_mm"],1))
        log="Data Record #1\n=======\nStep = 10\nTime = 1\nData = biosoft_displacement\n"+rows+"\nNORMAL TERMINATION\n"
        r=review_laminate_log(self.p,log)
        self.assertEqual(r["comparison"]["status"],"PASS")
        self.assertIsNone(r["stress_review"])
        with self.assertRaises(ValueError):review_laminate_log(self.p,log.replace("NORMAL TERMINATION","ERROR"))
        with self.assertRaises(ValueError):review_laminate_log(self.p,log.replace("Time = 1","Time = 0.9"))
        with self.assertRaises(ValueError):review_laminate_log(self.p,log.replace(rows,rows.split("\n")[0]))
    def test_modified_contract(self):
        p=deepcopy(self.p);p["nodal_forces_n"][0][2]=100
        with self.assertRaises(ValueError):build_laminate_deck(p)
        with self.assertRaises(ValueError):laminate_problem(self.p["mesh"],traction_pa=10000)
    def test_cli_generation(self):
        import json,subprocess,sys,tempfile
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"out"
            subprocess.run([sys.executable,str(root/"tools/febio_laminate_benchmark.py"),"--output",str(out)],check=True,capture_output=True)
            status=json.loads((out/"status.json").read_text())
            self.assertEqual(status["status"],"DECK_GENERATED")
            self.assertFalse(status["external_solver_verified"])
            self.assertIn("benchmark.feb",status["artifacts"])
            self.assertFalse((out/"benchmark.xplt").exists())
