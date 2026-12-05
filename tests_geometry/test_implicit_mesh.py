import unittest,math,tempfile,json
from pathlib import Path
from biosoft_sdf_mesh import reconstruct
from biosoft_mesh_export import export_mesh
from biosoft_result_index import inventory

class GeometryTests(unittest.TestCase):
    def test_shell(self):
        spec={"op":"difference","a":{"op":"sphere","center":[0,0,0],"radius":20},"b":{"op":"sphere","center":[0,0,0],"radius":16}}
        mesh,meta=reconstruct(spec,[-24]*3,[24]*3,1)
        expected=4*math.pi/3*(20**3-16**3)
        self.assertLess(abs(mesh.volume-expected)/expected,.03)
        self.assertTrue(mesh.is_watertight)
        with tempfile.TemporaryDirectory() as d:
            report=export_mesh(mesh,meta,d)
            self.assertEqual(report["representation"],"mesh")
            self.assertEqual(len(inventory(d)[0]),1)
            self.assertFalse(list(Path(d).glob("*.step")))
    def test_clipping(self):
        with self.assertRaisesRegex(ValueError,"boundary"):
            reconstruct({"op":"sphere","center":[0,0,0],"radius":10},[-5]*3,[5]*3,1)
