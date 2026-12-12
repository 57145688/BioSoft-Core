import tempfile
import unittest
from pathlib import Path

from tools.roels_coupon_audit import audit, first_crossing


class RoelsAuditTests(unittest.TestCase):
    def test_interpolate_the_first_rising_crossing(self):
        self.assertEqual(first_crossing([(0, 0), (80, 8), (120, 12), (90, 5), (110, 7)], 100), 10)

    def test_reject_absent_markers_and_wrong_source(self):
        with self.assertRaisesRegex(ValueError, "no positive crossing"):
            first_crossing([(0, 0), (80, 8)], 100)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "not-source.zip"
            path.write_bytes(b"not the source")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                audit("tension", path)
