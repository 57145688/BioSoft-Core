import hashlib,json,tempfile,unittest
from pathlib import Path
from biosoft_result_index import inventory
class ResultTests(unittest.TestCase):
    def fixture(self,d):
        p=Path(d)/"model.glb";raw=b"glTFsynthetic-test";p.write_bytes(raw)
        p.with_suffix(".json").write_text(json.dumps({"status":"PASS","glb_units":"m","artifacts":{p.name:{"size_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}}}),encoding="utf-8")
        return p
    def test_verified(self):
        with tempfile.TemporaryDirectory() as d:
            self.fixture(d)
            models,routes=inventory(d)
            self.assertEqual(len(models),1)
            self.assertIn("/models/R001.glb",routes)
            self.assertNotIn(d,json.dumps(models))
    def test_tampered(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.fixture(d);p.write_bytes(b"glTFtampered")
            with self.assertRaises(ValueError):inventory(d)
    def test_unreported(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"raw.glb").write_bytes(b"glTF")
            with self.assertRaises(ValueError):inventory(d)
