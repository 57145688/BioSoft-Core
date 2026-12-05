import tempfile,unittest,zipfile
from pathlib import Path
from biosoft_project_archive import export_project,restore_project
from biosoft_workspace import load
class ArchiveTests(unittest.TestCase):
    def fixture(self,d):
        root=Path(d);a=root/"shape.json";g=root/"design.json";a.write_text('{"points":[]}');g.write_text('{"nodes":[]}')
        return dict(version=1,outline=str(a),graph=str(g),output=str(root/"out"),scale=1,thickness=5)
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            data=self.fixture(d);z=Path(d)/"a.biosoftz";export_project(data,z)
            restored=load(restore_project(z,Path(d)/"restored"))
            self.assertEqual(Path(restored["outline"]).read_bytes(),Path(data["outline"]).read_bytes())
            self.assertEqual(restored["thickness"],5)
    def test_extra_entry(self):
        with tempfile.TemporaryDirectory() as d:
            z=Path(d)/"a.biosoftz";export_project(self.fixture(d),z)
            with zipfile.ZipFile(z,"a") as f:f.writestr("../unsafe","bad")
            with self.assertRaises(ValueError):restore_project(z,Path(d)/"out")
            self.assertFalse((Path(d)/"out").exists())
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            z=Path(d)/"a.biosoftz";export_project(self.fixture(d),z)
            with self.assertRaises(FileExistsError):restore_project(z,Path(d))
