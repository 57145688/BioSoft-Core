import unittest
import xml.etree.ElementTree as ET
from copy import deepcopy
from biosoft_composite_regions import laminate
from biosoft_laminate_mesh import laminate_mesh
from biosoft_laminate_febio import laminate_problem,build_laminate_deck,review_laminate_log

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
    def test_log_parser_fixture(self):
        # Synthetic parser fixture only: this is not a native solver transcript.
        rows="\n".join(",".join(map(str,[i,*v])) for i,v in enumerate(self.p["reference_displacements_mm"],1))
        log="Data Record #1\n=======\nStep = 10\nTime = 1\nData = biosoft_displacement\n"+rows+"\nNORMAL TERMINATION\n"
        self.assertEqual(review_laminate_log(self.p,log)["comparison"]["status"],"PASS")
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
