import unittest,math
from biosoft_assembly_tree import solve_tree,world_path
from biosoft_tendon import path_length_mm
from biosoft_material_library import validate_material,from_fit
from biosoft_materials import fit_neo_hookean

def joint(k,parent,offset):
    return dict(id=k,parent=parent,offset_mm=offset,axis=[0,0,1],limits_rad=[-2,2])
class TreeTests(unittest.TestCase):
    def test_branch(self):
        j=[joint("b","a",[10,0,0]),joint("c","world",[0,20,0]),joint("a","world",[0,0,0])]
        a=solve_tree(j,{"a":math.pi/2,"b":0,"c":0})
        pts=world_path(a,[{"frame":"b","point_mm":[0,0,0]},{"frame":"c","point_mm":[0,0,0]}])
        self.assertAlmostEqual(path_length_mm(pts),10)
    def test_cycle(self):
        with self.assertRaises(ValueError):solve_tree([joint("a","b",[0,0,0]),joint("b","a",[0,0,0])],{"a":0,"b":0})
    def test_limits(self):
        with self.assertRaises(ValueError):solve_tree([joint("a","world",[0,0,0])],{"a":3})
class MaterialTests(unittest.TestCase):
    def test_fit(self):
        fit=fit_neo_hookean([(x,25000*(x-x**-2)) for x in (1,1.2,1.5)])
        m=from_fit(fit,"demo","1","synthetic benchmark",1000)
        self.assertAlmostEqual(m["parameters"]["shear_pa"],25000)
        self.assertEqual(m["qualification"],"research_only")
    def test_invalid(self):
        with self.assertRaises(ValueError):
            validate_material(dict(id="x",revision="1",source="demo",qualification="research_only",model="linear_elastic",parameters=dict(young_pa=1000,poisson=.5,density_kg_m3=1000)))
