"""Procurement cross-check contract tests; listing metadata only."""
import unittest
from biosoft_procurement import verify_product
from biosoft_recipe import catalog

class ProcurementTests(unittest.TestCase):
    def listing(self,**overrides):
        base={"url":"https://example.com/product/ds10","shore_scale":"A","shore":10,
              "density_g_cm3":1.07,"price_cny":399,"pack_mass_g":1000}
        base.update(overrides);return base
    def test_catalog_links_exist(self):
        grade=catalog()["ds10"]
        self.assertTrue(grade["source"].startswith("https://www.smooth-on.com/"))
        self.assertTrue(grade["procurement_search"].startswith("https://s.taobao.com/"))
        self.assertFalse(grade["procurement_verified"])
    def test_match_requires_review(self):
        result=verify_product("ds10",self.listing())
        self.assertEqual(result["status"],"MATCH_REVIEW_REQUIRED")
        self.assertFalse(result["procurement_verified"])
        self.assertTrue(all(c["pass"] for c in result["checks"]))
    def test_hardness_mismatch_holds(self):
        self.assertEqual(verify_product("ds10",self.listing(shore=30))["status"],"MISMATCH_HOLD")
        self.assertEqual(verify_product("ds10",self.listing(shore_scale="00"))["status"],"MISMATCH_HOLD")
    def test_density_outside_five_percent_holds(self):
        self.assertEqual(verify_product("ds10",self.listing(density_g_cm3=1.2))["status"],"MISMATCH_HOLD")
    def test_missing_density_holds(self):
        listing=self.listing();listing.pop("density_g_cm3")
        self.assertEqual(verify_product("ds10",listing)["status"],"MISMATCH_HOLD")
    def test_invalid_inputs(self):
        for listing in (self.listing(url="not-a-url"),self.listing(shore_scale="B"),
                        self.listing(shore=-1),self.listing(price_cny=float("nan"))):
            with self.assertRaises(ValueError):verify_product("ds10",listing)
        with self.assertRaises(ValueError):verify_product("unknown",self.listing())

if __name__=="__main__":unittest.main()
