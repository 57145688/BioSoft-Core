"""DP03 lightweight regression tests; no physical validation."""
import copy
import unittest
from jsonschema.exceptions import ValidationError
from biosoft_validate import validate

def project():
    return {
        "schema_version": "0.1",
        "project_id": "QA-001",
        "domain": "biorobot",
        "units": "SI",
        "objects": [
            {"id": "a", "kind": "outline", "parameters": {}},
            {"id": "b", "kind": "body", "parameters": {}},
            {"id": "c", "kind": "mold", "parameters": {}},
        ],
        "dependencies": [
            {"source": "a", "target": "b"},
            {"source": "b", "target": "c"},
        ],
    }

class TestValidate(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(validate(project()))

    def test_duplicate(self):
        d = project()
        d["objects"].append(copy.deepcopy(d["objects"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate(d)

    def test_unknown_endpoint(self):
        d = project()
        d["dependencies"][0]["target"] = "missing"
        with self.assertRaisesRegex(ValueError, "unknown"):
            validate(d)

    def test_cycle(self):
        d = project()
        d["dependencies"].append({"source": "c", "target": "a"})
        with self.assertRaisesRegex(ValueError, "cycle"):
            validate(d)

    def test_self_loop(self):
        d = project()
        d["dependencies"].append({"source": "a", "target": "a"})
        with self.assertRaisesRegex(ValueError, "cycle"):
            validate(d)

    def test_wrong_units(self):
        d = project()
        d["units"] = "mm"
        with self.assertRaises(ValidationError):
            validate(d)

    def test_wrong_version(self):
        d = project()
        d["schema_version"] = "99"
        with self.assertRaises(ValidationError):
            validate(d)

    def test_missing_required(self):
        d = project()
        del d["objects"][0]["id"]
        with self.assertRaises(ValidationError):
            validate(d)

if __name__ == "__main__":
    unittest.main()
