import unittest
from biosoft_composite_regions import laminate, laminate_recipe
from biosoft_laminate_mesh import laminate_mesh, assign_recipe_grades
from biosoft_tet_mesh import determinant

class LaminateMeshTests(unittest.TestCase):
    def test_shared_interface_and_volume(self):
        p = laminate(60,20,4,2)
        m = laminate_mesh(p)
        self.assertEqual(len(m["nodes_mm"]),36)
        self.assertEqual(len(m["elements"]),72)
        self.assertEqual(len(m["interface_faces"]),16)
        self.assertAlmostEqual(m["volume_mm3"],9600)
        for r in p["regions"]:
            self.assertAlmostEqual(m["region_volumes_mm3"][r["id"]],r["volume_mm3"])
        for t in m["elements"]:
            self.assertGreater(determinant([m["nodes_mm"][i] for i in t]),0)
        for face in m["interface_faces"]:
            owners = [tag for t,tag in zip(m["elements"],m["element_regions"])
                      if set(face["nodes"]).issubset(t)]
            self.assertEqual(sorted(owners),face["regions"])
        for a in m["interface_areas_mm2"].values():
            self.assertAlmostEqual(a,1200)
    def test_refinement(self):
        p = laminate(13.3,7.1,2.3,.7)
        m = laminate_mesh(p,[3,2,3])
        self.assertEqual(len(m["elements"]),324)
        self.assertAlmostEqual(m["volume_mm3"],p["volumes_mm3"]["total"])
    def test_mapping_and_fail_closed(self):
        p = laminate(60,20,4,2)
        m = laminate_mesh(p)
        recipe = laminate_recipe(p,"ds10","ef30")
        a = assign_recipe_grades(m,recipe)
        self.assertEqual(a["element_grades"].count("ds10"),24)
        self.assertEqual(a["element_grades"].count("ef30"),48)
        self.assertEqual(a["constitutive_status"],"HOLD_MEASURED_MATERIAL_REQUIRED")
        recipe["region_grades"]["upper_face"]="ds20"
        with self.assertRaises(ValueError): assign_recipe_grades(m,recipe)
        m["element_regions"][0]="core"
        with self.assertRaises(ValueError): assign_recipe_grades(m,laminate_recipe(p,"ds10","ef30"))
        with self.assertRaises(ValueError): laminate_mesh(p,[True,2,1])
