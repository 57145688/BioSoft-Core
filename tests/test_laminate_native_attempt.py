import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from biosoft_laminate_axial import create_axial
from biosoft_laminate_deck_job import bounded, prepare
from biosoft_laminate_native import execute
from test_laminate_axial import EXAMPLE, ORIGINAL, RAW_N, fixture

VERSION = "4.13.0.101d2b039"
PROBE = f"compiled on a test date\nFEBio version  = {VERSION}\n".encode()
XPLT = struct.pack("<III", 0x00464542, 0x01000000, 2) + b"xx"


class LaminateNativeAttemptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.exe = self.root / "test-binary"
        self.exe.write_bytes(b"\x7fELFmock; never executed")
        self.pin = hashlib.sha256(self.exe.read_bytes()).hexdigest()
        self.job = prepare(bounded(EXAMPLE), "patch", "assignment")
        self.deck = self.root / "deck"
        create_axial(self.job, self.deck)
        self.out = self.root / "attempt"
        values = [0.0] * 36
        for i, f in zip(ORIGINAL, RAW_N):
            values[i - 1] = f
            values[i + 2] = -f
        self.log = (f"  version {VERSION}\n" + fixture(self.job, values)).encode()

    def run_with(self, **kwargs):
        return execute(self.job, self.deck, self.out, self.exe, self.pin, VERSION, **kwargs)

    def substitute(self, probe=PROBE, solve=0, plot=XPLT, mutate=False, extra=False, timeout=False):
        def run(args, *, cwd, stdout, stderr, check, timeout: int):
            self.assertFalse(check)
            self.assertEqual(args[0], str(self.exe))
            if "-info" in args:
                self.assertEqual(args[1:], ["-noconfig", "-info", "-norun"])
                stdout.write(probe)
                if extra:
                    (cwd / "attempt.log").write_bytes(self.log)
                if self.force_probe_timeout:
                    raise subprocess.TimeoutExpired(args, timeout)
                return subprocess.CompletedProcess(args, 1)
            self.assertEqual(args[1:], ["-noconfig", "-i", "attempt.feb", "-o", "attempt.log", "-p", "attempt.xplt"])
            (cwd / "attempt.log").write_bytes(self.log)
            (cwd / "attempt.xplt").write_bytes(plot)
            if mutate:
                with (cwd / "attempt.feb").open("ab") as f:
                    f.write(b"\n")
            return subprocess.CompletedProcess(args, solve)
        self.force_probe_timeout = timeout
        return patch("biosoft_laminate_native.subprocess.run", side_effect=run)

    def test_no_run_exit_one_is_distinct_from_solve_success(self):
        with self.substitute() as runner:
            result = self.run_with()
            self.assertEqual(runner.call_count, 2)
        self.assertEqual(result["probe"]["exit_code"], 1)
        self.assertEqual(result["solve_exit_code"], 0)
        self.assertAlmostEqual(result["review"]["resultant_n"], -1.2)
        self.assertEqual(result["plot"]["validation"], "header_only")
        self.assertEqual(result["log"]["sha256"], hashlib.sha256(self.log).hexdigest())
        self.assertEqual(json.loads((self.out / "accepted_attempt.json").read_bytes())["attempt_id"],
                         result["attempt_id"])
        with self.substitute() as again:
            with self.assertRaises(FileExistsError):
                self.run_with()
            again.assert_not_called()

    def test_bad_probe_and_timeout_never_solve(self):
        cases = [(b"compiled; no version\n", False, ValueError),
                 (PROBE.replace(b"101d2b039", b"abc"), False, ValueError),
                 (PROBE, True, subprocess.TimeoutExpired)]
        for i, (probe, time, error) in enumerate(cases):
            self.out = self.root / f"probe-{i}"
            with self.substitute(probe=probe, timeout=time) as runner:
                with self.assertRaises(error):
                    self.run_with()
                self.assertEqual(runner.call_count, 1)
            self.assertFalse((self.out / "accepted_attempt.json").exists())

    def test_failed_solve_with_plausible_files_and_bad_outputs_refused(self):
        for i, (settings, reason) in enumerate((
            ({"solve": 1}, "solve exited 1"),
            ({"plot": b"plain text replacement"}, "invalid FEBio plot"),
            ({"plot": XPLT[:11]}, "truncated FEBio plot"),
            ({"mutate": True}, "changed during solve"),
            ({"extra": True}, "unexpected files before solve"),
        )):
            self.out = self.root / f"bad-{i}"
            with self.substitute(**settings):
                with self.assertRaisesRegex(ValueError, reason):
                    self.run_with()
            self.assertFalse((self.out / "accepted_attempt.json").exists())

    def test_output_name_edit_and_wrong_pin_never_launch(self):
        deck = self.deck / "laminate_axial.feb"
        exact = deck.read_bytes()
        deck.write_bytes(exact.replace(b"<logfile>", b'<logfile file="alternate.log">'))
        self.assertNotEqual(deck.read_bytes(), exact)
        with self.substitute() as runner:
            with self.assertRaisesRegex(ValueError, "differs from expected profile"):
                self.run_with()
            runner.assert_not_called()
        deck.write_bytes(exact)
        self.pin = "0" * 64
        with self.substitute() as runner:
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                self.run_with()
            runner.assert_not_called()
        self.assertFalse(self.out.exists())
