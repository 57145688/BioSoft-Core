import unittest,tempfile
from pathlib import Path
from biosoft_workspace import load,save,validate,recent

class WorkspaceTests(unittest.TestCase):
    def data(self):
        return dict(version=1,outline="a.json",graph="b.json",output="out",scale=1,thickness=5)
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.biosoft"
            save(p,self.data())
            self.assertEqual(load(p),self.data())
    def test_version(self):
        d=self.data();d["version"]=2
        with self.assertRaises(ValueError):validate(d)
    def test_invalid_dimension(self):
        for v in (0,-1,float("nan"),True):
            d=self.data();d["scale"]=v
            with self.assertRaises(ValueError):validate(d)
    def test_recent(self):
        p=str(Path("a.biosoft").resolve())
        self.assertEqual(recent(p,[p,"b"]),[p,"b"])
