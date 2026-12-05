import unittest,math,json,copy
from pathlib import Path
from biosoft_design_graph import evaluate
from biosoft_graph_document import validate_graph
from biosoft_operations import OPERATIONS
class AssemblyPipelineTests(unittest.TestCase):
    def test_route_invalidation(self):
        d=json.loads((Path(__file__).resolve().parents[1]/"examples/assembly_actuation_demo.json").read_text())
        validate_graph(d)
        cache={}
        a,h=evaluate(d["nodes"],OPERATIONS,cache)
        self.assertAlmostEqual(a["routed_tendon"]["length_mm"],math.sqrt(1300-1200*math.sin(.5)))
        self.assertAlmostEqual(a["material_record"]["parameters"]["shear_pa"],25000)
        d=copy.deepcopy(d)
        next(n for n in d["nodes"] if n["id"]=="assembly_tree")["parameters"]["positions"]["hinge"]=0
        b,j=evaluate(d["nodes"],OPERATIONS,cache)
        self.assertAlmostEqual(b["routed_drum"]["rotation_rad"],0)
        for k in ("assembly_tree","routed_tendon","routed_drum"):self.assertNotEqual(h[k],j[k])
        for k in ("fit","material_record"):self.assertEqual(h[k],j[k])
