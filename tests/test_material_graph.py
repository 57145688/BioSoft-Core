import unittest
from biosoft_materials import neo_hookean_nominal,fit_neo_hookean
from biosoft_function_graph import validate_network

class MaterialTests(unittest.TestCase):
    def test_fit(self):
        samples=[(x,neo_hookean_nominal(x,25000)) for x in (1,1.1,1.3,1.5)]
        self.assertAlmostEqual(fit_neo_hookean(samples)["shear_pa"],25000)
    def test_bad_fit(self):
        with self.assertRaises(ValueError):
            fit_neo_hookean([(1,0)]*3)

class NetworkTests(unittest.TestCase):
    def network(self):
        return {"nodes":[{"id":"a","ports":[{"id":"p","medium":"gas","direction":"out"}]},
                         {"id":"b","ports":[{"id":"p","medium":"gas","direction":"in"}]}],
                "connections":[{"source":["a","p"],"target":["b","p"]}]}
    def test_valid(self):
        self.assertEqual(validate_network(self.network())["components"],[["a","b"]])
    def test_incompatible(self):
        data=self.network()
        data["nodes"][1]["ports"][0]["medium"]="signal"
        with self.assertRaises(ValueError):validate_network(data)
    def test_missing(self):
        data=self.network()
        data["connections"][0]["target"]=["b","missing"]
        with self.assertRaises(ValueError):validate_network(data)
