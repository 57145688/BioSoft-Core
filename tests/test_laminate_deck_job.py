import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/laminate_febio_research.json"
LEGACY = ROOT / "examples/laminate_patch_demo.json"


class LaminateDeckJobTests(unittest.TestCase):
    def cli(self, project, flag, folder):
        return subprocess.run(
            [sys.executable, str(ROOT / "tools/laminate_deck_cli.py"),
             str(project), flag, str(folder)], capture_output=True, text=True, timeout=60)

    def generate(self, project, folder):
        run = self.cli(project, "--output", folder)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), "DECK_ONLY_RESEARCH")
        return json.loads((folder / "receipt.json").read_bytes())

    def test_positive_and_recipe_only_revision_with_same_deck(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            r0, r1 = base / "r0", base / "r1"
            old = self.generate(PROJECT, r0)
            self.assertEqual(old["traction_pa"], 1000)
            self.assertEqual(old["expected_applied_force_n"], 1.2)
            self.assertFalse(old["external_solver_verified"])
            self.assertEqual(old["catalog_region_grades"],
                             {"lower_face": "ef30", "core": "ds10", "upper_face": "ef30"})
            self.assertEqual(self.cli(PROJECT, "--verify", r0).returncode, 0)
            update = base / "new.json"
            update.write_text(PROJECT.read_text().replace('"allowance_percent": 5', '"allowance_percent": 6'))
            new = self.generate(update, r1)
            self.assertEqual((r0 / "laminate.feb").read_bytes(), (r1 / "laminate.feb").read_bytes())
            for key in ("project_sha256", "recipe_sha256", "node_fingerprints"):
                self.assertNotEqual(old[key], new[key])
            self.assertEqual(old["mesh_sha256"], new["mesh_sha256"])
            self.assertEqual(self.cli(update, "--verify", r1).returncode, 0)
            stale = self.cli(update, "--verify", r0)
            self.assertEqual(stale.returncode, 1)
            self.assertIn("stale or changed project receipt", stale.stderr)

    def test_same_card_layer_pair_or_whole_swap_rejected_by_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            for mode in ("pair", "whole"):
                with self.subTest(mode=mode):
                    out = base / mode
                    meta = self.generate(PROJECT, out)
                    path = out / "laminate.feb"
                    root = ET.parse(path)
                    low, high = [root.find(f"./Mesh/Elements[@name='{n}']")
                                 for n in ("lower_face", "upper_face")]
                    self.assertEqual(len(low), 24)
                    self.assertEqual(len(high), 24)
                    self.assertEqual([root.find(f"./MeshDomains/SolidDomain[@name='{n}']").get("mat")
                                      for n in ("lower_face", "upper_face")], ["shell", "shell"])
                    for a, b in list(zip(low, high))[:1 if mode == "pair" else 24]:
                        low.remove(a)
                        high.remove(b)
                        low.append(b)
                        high.append(a)
                    root.write(path, encoding="utf-8", xml_declaration=True)
                    # Replay a self-consistent changed deck hash; exact layer identity still rejects it.
                    meta["deck_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
                    (out / "receipt.json").write_text(json.dumps(meta, sort_keys=True, separators=(",", ":")) + "\n")
                    invalid = self.cli(PROJECT, "--verify", out)
                    self.assertEqual(invalid.returncode, 1)
                    self.assertIn("element layer or connectivity mismatch", invalid.stderr)

    def test_load_legacy_and_missing_are_rejected_before_output(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            for path, message in ((LEGACY, "external comparison limited"), (base / "implicit.json", "explicit research traction_pa")):
                if path != LEGACY:
                    doc = json.loads(PROJECT.read_bytes())
                    del doc["nodes"][-1]["parameters"]["traction_pa"]
                    path.write_text(json.dumps(doc))
                result = self.cli(path, "--output", base / "out")
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)
                self.assertFalse((base / "out").exists())

    def test_core_geometry_revision_rejects_old_deck(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.generate(PROJECT, base / "r0")
            new = base / "r1.json"
            new.write_text(PROJECT.read_text().replace('"core_thickness_mm": 4', '"core_thickness_mm": 5'))
            r1 = self.generate(new, base / "r1")
            self.assertEqual(r1["expected_applied_force_n"], 1.2)
            bad = self.cli(new, "--verify", base / "r0")
            self.assertEqual(bad.returncode, 1)
            self.assertIn("node identity mismatch", bad.stderr)
