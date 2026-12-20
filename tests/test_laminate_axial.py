import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from biosoft_laminate_axial import review_axial_log, support_reference
from biosoft_laminate_deck_job import prepare
from biosoft_laminate_febio import expected_element_stress

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/laminate_febio_research.json"
ORIGINAL = [1, 5, 9, 13, 17, 21, 25, 29, 33]
REFINED = [1, 8, 15, 22, 29, 36, 43, 50, 57]
RAW_N = [.1, .15, .05, .15, .30, .15, .05, .15, .1]


def example(refined=False, traction=1000):
    obj = json.loads(EXAMPLE.read_bytes())
    obj["nodes"][-1]["parameters"]["traction_pa"] = traction
    if refined:
        next(n for n in obj["nodes"] if n["id"] == "mesh")["parameters"]["divisions"] = [2, 2, 2]
    return json.dumps(obj).encode()


def fixture(job, raw, step=10):
    """Synthetic exact rows to test parsing; not native evidence."""
    p = job["problem"]
    rows = ([v for v in p["reference_displacements_mm"]],
            [[x / 1e6 for x in row] for row in expected_element_stress(p)],
            [[x] for x in raw])
    parts = []
    for name, data, s in zip(("biosoft_displacement", "biosoft_stress", "biosoft_reaction_z"),
                             rows, (10, 10, step)):
        parts.append(f"Data Record #1\n=======\nStep = {s}\nTime = 1\nData = {name}\n")
        parts.extend(",".join(map(str, (i, *row))) + "\n" for i, row in enumerate(data, 1))
    return "".join(parts) + "NORMAL TERMINATION\n"


class LaminateAxialTests(unittest.TestCase):
    def test_emitted_profiles_and_remesh_in_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for name, ids in (("original", ORIGINAL), ("refined", REFINED)):
                src = base / (name + ".json")
                src.write_bytes(example(name == "refined"))
                folder = base / name
                cli = [sys.executable, str(ROOT / "tools/laminate_deck_cli.py"), str(src)]
                for args in (["--axial", "--output"], ["--verify"], ["--axial", "--verify"]):
                    p = subprocess.run(cli + args + [str(folder)], capture_output=True, text=True)
                    self.assertEqual(p.returncode, 0, p.stderr)
                receipt = json.loads((folder / "axial_receipt.json").read_bytes())
                self.assertEqual(sorted(map(int, receipt["expected_support_on_body_n"])), ids)
                self.assertFalse(receipt["external_solver_verified"])
                fixed = ET.parse(folder / "laminate.feb")
                axial_path = folder / "laminate_axial.feb"
                axial = ET.parse(axial_path)
                bc = "./Boundary/bc[@node_set='fix_z']"
                self.assertEqual(fixed.find(bc).get("type"), "zero displacement")
                self.assertEqual(axial.find(bc).get("type"), "prescribed displacement")
                self.assertEqual(axial.find(bc).findtext("value"), "0")
                self.assertEqual(fixed.find("./Mesh/NodeSet[@name='fix_z']").text,
                                 axial.find("./Mesh/NodeSet[@name='fix_z']").text)
                self.assertEqual(axial.find("./Output/logfile/node_data[@data='Rz']").get("name"),
                                 "biosoft_reaction_z")
                axial_path.write_bytes((folder / "laminate.feb").read_bytes())
                p = subprocess.run(cli + ["--axial", "--verify", str(folder)], capture_output=True, text=True)
                self.assertEqual(p.returncode, 1)
                self.assertIn("differs from expected profile", p.stderr)

    def test_signed_support_and_same_final_step(self):
        for traction in (1000, -1000):
            job = prepare(example(True, traction), "patch", "assignment")
            self.assertEqual(list(support_reference(job)), REFINED)
            raw = [0.0] * 63
            for i, x in zip(REFINED, RAW_N):
                raw[i - 1] = x * traction / 1000
                raw[i + 5] = -x * traction / 1000  # Loaded top Rz must not enter support sum.
            result = review_axial_log(job, fixture(job, raw))
            self.assertAlmostEqual(result["resultant_n"], -1.2 * traction / 1000)
            self.assertIn("NOT_ATTEMPT_VERIFIED", result["status"])
            with self.assertRaisesRegex(ValueError, "different final increments"):
                review_axial_log(job, fixture(job, raw, step=9))
            stale = [0.0] * 63
            for i, x in zip(ORIGINAL, RAW_N):
                stale[i - 1] = x * traction / 1000
            wrong = raw.copy()
            for a, b in ((REFINED[0], REFINED[2]), (REFINED[-1], REFINED[-3])):
                wrong[a - 1], wrong[b - 1] = wrong[b - 1], wrong[a - 1]
            self.assertAlmostEqual(sum(wrong), sum(raw))
            for result in (stale, wrong, [-v for v in raw]):
                with self.assertRaisesRegex(ValueError, "support distribution mismatch"):
                    review_axial_log(job, fixture(job, result))

    def test_other_tractions_not_silently_rescaled(self):
        job = prepare(example(traction=900), "patch", "assignment")
        with self.assertRaisesRegex(ValueError, "requires explicit"):
            support_reference(job)
