import unittest
from biosoft_operations import OPERATIONS
from biosoft_design_graph import evaluate

class OperationTests(unittest.TestCase):
    def test_material_registry(self):
        nodes=[{"id":"fit","op":"material_fit","parameters":{"samples":[[x,25000*(x-x**-2)] for x in (1,1.1,1.3)]}}]
        values,_=evaluate(nodes,OPERATIONS)
        self.assertAlmostEqual(values["fit"]["shear_pa"],25000)
    def test_unknown_operation(self):
        with self.assertRaises(ValueError):
            evaluate([{"id":"bad","op":"shell"}],OPERATIONS)
    def test_wrong_slots(self):
        with self.assertRaises(ValueError):
            OPERATIONS["material_fit"][0]({},{"unexpected":0})
