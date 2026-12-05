import unittest
from biosoft_design_graph import evaluate

class GraphTests(unittest.TestCase):
    def test_cache(self):
        calls=[]
        def source(p,i):
            calls.append(1)
            return p["x"]
        ops={"source":(source,"1"),"double":(lambda p,i:i["x"]*2,"1")}
        nodes=[{"id":"a","op":"source","parameters":{"x":3}},
               {"id":"b","op":"double","inputs":{"x":"a"}}]
        cache={}
        self.assertEqual(evaluate(nodes,ops,cache)[0]["b"],6)
        self.assertEqual(evaluate(nodes,ops,cache)[0]["b"],6)
        self.assertEqual(len(calls),1)
        nodes[0]["parameters"]["x"]=4
        self.assertEqual(evaluate(nodes,ops,cache)[0]["b"],8)
        self.assertEqual(len(calls),2)
    def test_cycle(self):
        with self.assertRaises(ValueError):
            evaluate([{"id":"a","op":"x","inputs":{"self":"a"}}],{"x":(lambda p,i:0,"1")})
