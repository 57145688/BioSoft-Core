import unittest
from biosoft_composite_regions import laminate
from biosoft_laminate_mesh import laminate_mesh
from biosoft_laminate_materials import constrained_patch
from biosoft_laminate_field_view import exterior_field,field_color,face_depth

class FieldViewTests(unittest.TestCase):
    def test_fields(self):
        m=laminate_mesh(laminate(60,20,4,2))
        s=constrained_patch(m)
        u=exterior_field(m,s,"uz")
        self.assertEqual(len(u["faces"]),len(m["boundary_faces"]))
        self.assertAlmostEqual(u["maximum"],.05)
        self.assertEqual(u["minimum"],0)
        self.assertGreater(len(set(f["color"] for f in u["faces"])),1)
        stress=exterior_field(m,s,"szz")
        self.assertAlmostEqual(stress["minimum"],10000)
        self.assertEqual(stress["minimum"],stress["maximum"])
        self.assertEqual(len(set(f["color"] for f in stress["faces"])),1)
        s["displacements_mm"].pop()
        with self.assertRaises(ValueError):exterior_field(m,s,"uz")
    def test_depth_and_color(self):
        self.assertGreater(face_depth([[0,0,1]],"Top",0,0),face_depth([[0,0,0]],"Top",0,0))
        self.assertNotEqual(field_color(0,0,1),field_color(1,0,1))
