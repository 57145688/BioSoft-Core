import unittest,tempfile,json,os,sys
from pathlib import Path
from unittest.mock import patch
from tools.external_solver_regression import locate_febio,sofa_env,run_case

class ExternalRunnerTests(unittest.TestCase):
    def test_missing(self):
        with patch("tools.external_solver_regression.shutil.which",return_value=None):
            self.assertIsNone(locate_febio(None))
    def test_sofa_root(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):sofa_env(d)
            site=Path(d)/"plugins/SofaPython3/lib/python3/site-packages"
            site.mkdir(parents=True)
            env=sofa_env(d)
            self.assertEqual(env["SOFA_ROOT"],str(Path(d).resolve()))
            first_entry=env["PYTHONPATH"].split(os.pathsep,1)[0]
            self.assertEqual(Path(first_entry).resolve(),site.resolve())
    def test_zero_exit_without_report_is_not_match(self):
        with tempfile.TemporaryDirectory() as d:
            r=run_case("sofa",[sys.executable,"-c","print('not a solver')"],None,Path(d),10)
            self.assertEqual(r["returncode"],0)
            self.assertEqual(r["status"],"EXECUTION_NOT_CONFIRMED")
            self.assertIn("sofa_console.log",r["artifacts"])
    def test_process_failure(self):
        with tempfile.TemporaryDirectory() as d:
            r=run_case("febio",[sys.executable,"-c","raise SystemExit(7)"],None,Path(d),10)
            self.assertEqual(r["returncode"],7)
            self.assertEqual(r["status"],"EXECUTION_NOT_CONFIRMED")
