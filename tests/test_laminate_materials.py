import unittest
from copy import deepcopy
from biosoft_composite_regions import laminate, laminate_recipe
from biosoft_laminate_mesh import laminate_mesh
from biosoft_laminate_materials import bind_coupon_materials, constrained_patch

class LaminateMaterialsTests(unittest.TestCase):
    def setUp(self):
        self.p=laminate(60,20,4,2)
        self.m=laminate_mesh(self.p)
        self.recipe=laminate_recipe(self.p,"ds10","ef30")
        self.c={}
        for role,grade,mu in (("core","ds10",200000),("shell","ef30",100000)):
            self.c[role]={"grade_id":grade,"grade_revision":"2026-12-06",
                "softener_parts":0,"test_batch_mass_g":25,"lot_id":"synthetic",
                "test_source":"generated mathematical fixture only","source_sha256":"0"*64,
                "samples":[[s,mu*(s-s**-2)] for s in (1.,1.1,1.3,1.5)],
                "density_kg_m3":1000,"material_id":role+"-fixture","material_revision":"1",
                "evidence_kind":"synthetic_fixture"}
    def test_binding(self):
        result=bind_coupon_materials(self.m,self.recipe,self.c)
        self.assertEqual(result["evidence_status"],"SYNTHETIC_FIXTURE_ONLY")
        self.assertEqual(result["element_material_ids"].count("core-fixture"),24)
        self.assertEqual(result["element_material_ids"].count("shell-fixture"),48)
        self.assertAlmostEqual(result["region_materials"]["core"]["parameters"]["shear_pa"],200000)
        self.assertAlmostEqual(result["region_materials"]["lower_face"]["parameters"]["shear_pa"],100000)
    def test_reject_mismatch(self):
        for field,value in (("grade_id","ds20"),("grade_revision","wrong"),("softener_parts",1),
                            ("source_sha256","bad"),("lot_id",""),("evidence_kind","verified")):
            c=deepcopy(self.c);c["core"][field]=value
            with self.assertRaises(ValueError):bind_coupon_materials(self.m,self.recipe,c)
    def test_patch(self):
        for mesh in (self.m,laminate_mesh(self.p,[3,2,2])):
            for traction in (10000,-10000):
                v=constrained_patch(mesh,traction_pa=traction)
                self.assertAlmostEqual(v["analytical_uz_mm"],.05 if traction>0 else -.05)
                self.assertAlmostEqual(v["applied_force_n"],12 if traction>0 else -12)
                self.assertAlmostEqual(v["support_reaction_z_n"],-v["applied_force_n"],places=8)
                self.assertLess(v["max_displacement_error_mm"],1e-10)
                self.assertLess(v["max_stress_error_pa"],1e-5)
                self.assertLess(v["free_residual_max_n"],1e-9)
                self.assertEqual(v["material_basis"],"synthetic_benchmark_not_catalog_or_measured")
    def test_patch_reject(self):
        with self.assertRaises(ValueError):constrained_patch(self.m,traction_pa=100001)
        with self.assertRaises(ValueError):constrained_patch(self.m,poisson=.5)
