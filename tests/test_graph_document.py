import unittest
from biosoft_graph_document import new_node,connect,validate_graph
class GraphDocumentTests(unittest.TestCase):
    def setUp(self):
        self.d={"nodes":[]}
        self.a=new_node(self.d,"outline")["id"]
        self.b=new_node(self.d,"body")["id"]
    def test_connect(self):
        connect(self.d,self.b,"outline",self.a)
        validate_graph(self.d)
    def test_incomplete(self):
        with self.assertRaises(ValueError):validate_graph(self.d)
        validate_graph(self.d,complete=False)
    def test_incompatible_atomic(self):
        with self.assertRaises(ValueError):connect(self.d,self.b,"outline",self.b)
        self.assertEqual(self.d["nodes"][1]["inputs"],{})
    def test_duplicate(self):
        self.d["nodes"][1]["id"]=self.a.upper()
        with self.assertRaises(ValueError):validate_graph(self.d,False)
