"""Candidate SOFA scene adapter; actual runtime requires installed SofaPython3."""
import xml.etree.ElementTree as ET
from biosoft_fe_problem import traction_problem

PLUGINS=("Sofa.Component.AnimationLoop","Sofa.Component.StateContainer","Sofa.Component.Topology.Container.Constant",
"Sofa.Component.ODESolver.Backward","Sofa.Component.LinearSolver.Direct","Sofa.Component.Constraint.Projective",
"Sofa.Component.SolidMechanics.FEM.Elastic","Sofa.Component.MechanicalLoad")

def scene_components(problem):
    p=traction_problem(problem["mesh"],problem["material"],problem["traction_pa"])
    if p!=problem:raise ValueError("modified problem")
    mat=p["material"]["parameters"]
    masks={}
    for d in p["fixed_dofs"]:
        masks.setdefault(d//3,[0,0,0])[d%3]=1
    groups={}
    for i,mask in masks.items():groups.setdefault(tuple(mask),[]).append(i)
    # Disjoint masks avoid overlapping projective constraints.
    flat=lambda rows:" ".join(str(v) for row in rows for v in row)
    components=[("StaticSolver",{"newton_iterations":"5"}),
        ("SparseLDLSolver",{}),
        ("MechanicalObject",{"name":"state","template":"Vec3","position":flat(p["mesh"]["nodes_mm"])}),
        ("MeshTopology",{"name":"topology","tetrahedra":flat(p["mesh"]["elements"])}),
        ("TetrahedronFEMForceField",{"method":"small","youngModulus":str(mat["young_pa"]*1e-6),"poissonRatio":str(mat["poisson"])})]
    for mask,ids in sorted(groups.items()):
        components.append(("PartialFixedProjectiveConstraint",{"indices":" ".join(map(str,ids)),"fixedDirections":" ".join(map(str,mask))}))
    forces=[(i,v) for i,v in enumerate(p["nodal_forces_n"]) if any(v)]
    if forces:components.append(("ConstantForceField",{"indices":" ".join(str(i) for i,v in forces),"forces":flat(v for i,v in forces)}))
    return components

def build_scene(problem):
    root=ET.Element("Node",name="root",gravity="0 0 0",dt="1")
    for p in PLUGINS:ET.SubElement(root,"RequiredPlugin",name=p,pluginName=p)
    ET.SubElement(root,"DefaultAnimationLoop")
    body=ET.SubElement(root,"Node",name="coupon")
    for tag,attrs in scene_components(problem):ET.SubElement(body,tag,attrs)
    ET.indent(root)
    return ET.tostring(root,encoding="unicode",xml_declaration=True)

def run_sofa(problem):
    """Run one static step using real SofaPython3; caller must review runtime logs."""
    import Sofa
    import Sofa.Core
    import Sofa.Simulation
    import SofaRuntime
    components=scene_components(problem)
    for plugin in PLUGINS:SofaRuntime.importPlugin(plugin)
    root=Sofa.Core.Node("root")
    root.gravity.value=[0,0,0];root.dt.value=1.0
    root.addObject("DefaultAnimationLoop")
    body=root.addChild("coupon")
    for tag,attrs in components:body.addObject(tag,**attrs)
    try:
        Sofa.Simulation.init(root)
        Sofa.Simulation.animate(root,1.0)
        xyz=body.state.position.value
        ref=problem["mesh"]["nodes_mm"]
        if len(xyz)!=len(ref):raise ValueError("unexpected SOFA node count")
        return [[float(a)-b for a,b in zip(v,w)] for v,w in zip(xyz,ref)]
    finally:
        Sofa.Simulation.unload(root)
