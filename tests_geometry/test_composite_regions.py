import unittest,tempfile
from biosoft_composite_regions import laminate,build_brep,export_partition
class CompositeGeometryTests(unittest.TestCase):
    def test_brep_and_export(self):
        p=laminate(60,20,4,2)
        parts=build_brep(p)
        self.assertEqual(len(parts),3)
        self.assertAlmostEqual(sum(s.volume for s in parts.values()),9600)
        for r in p["regions"]:
            b=parts[r["id"]].bounding_box()
            for a,v in zip((b.min.X,b.min.Y,b.min.Z),r["lower_mm"]):self.assertAlmostEqual(a,v,places=6)
            for a,v in zip((b.max.X,b.max.Y,b.max.Z),r["upper_mm"]):self.assertAlmostEqual(a,v,places=6)
        with tempfile.TemporaryDirectory() as d:
            report=export_partition(p,d)
            self.assertTrue(all(v["status"]=="PASS" for v in report["parts"].values()))
