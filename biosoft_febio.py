"""FEBio 4 candidate deck for the bounded small-strain traction benchmark."""
import math
import xml.etree.ElementTree as ET
from biosoft_fe_problem import traction_problem

def build_deck(problem):
    p=traction_problem(problem["mesh"],problem["material"],problem["traction_pa"])
    if p!=problem:raise ValueError("modified problem contract")
    m=p["material"]["parameters"]
    if abs(p["traction_pa"]/m["young_pa"])>0.001:raise ValueError("FEBio comparison limited to 0.1 percent nominal strain")
    root=ET.Element("febio_spec",version="4.0")
    def add(parent,tag,value=None,**attrs):
        e=ET.SubElement(parent,tag,attrs)
        if value is not None:e.text=str(value)
        return e
    add(root,"Module",type="solid")
    control=add(root,"Control")
    add(control,"analysis","STATIC")
    add(control,"time_steps",10)
    add(control,"step_size",0.1)
    # FEBio 4.13 requires an explicit solver property in Control.
    solver=add(control,"solver",type="solid")
    add(solver,"max_refs",15)
    add(solver,"qn_method",type="BFGS")
    material=add(add(root,"Material"),"material",id="1",name="coupon",type="isotropic elastic")
    add(material,"density",m["density_kg_m3"]*1e-12)
    add(material,"E",m["young_pa"]*1e-6)
    add(material,"v",m["poisson"])
    mesh=add(root,"Mesh")
    nodes=add(mesh,"Nodes",name="nodes")
    for i,xyz in enumerate(p["mesh"]["nodes_mm"],1):add(nodes,"node",",".join(map(str,xyz)),id=str(i))
    elements=add(mesh,"Elements",type="tet4",name="coupon")
    for i,t in enumerate(p["mesh"]["elements"],1):add(elements,"elem",",".join(str(j+1) for j in t),id=str(i))
    bcsets=[]
    for axis in range(3):
        ids=[d//3+1 for d in p["fixed_dofs"] if d%3==axis]
        name="fix_"+"xyz"[axis]
        add(mesh,"NodeSet",",".join(map(str,ids)),name=name)
        bcsets.append((name,axis))
    force_sets=[]
    for i,f in enumerate(p["nodal_forces_n"],1):
        if f[0]!=0:
            name="load_"+str(i)
            add(mesh,"NodeSet",i,name=name)
            force_sets.append((name,f[0]))
    add(add(root,"MeshDomains"),"SolidDomain",name="coupon",mat="coupon")
    boundary=add(root,"Boundary")
    for name,axis in bcsets:
        bc=add(boundary,"bc",type="zero displacement",node_set=name)
        for j,key in enumerate("xyz"):add(bc,key+"_dof",int(j==axis))
    if force_sets:
        loads=add(root,"Loads")
        for name,f in force_sets:
            load=add(loads,"nodal_load",type="nodal_load",node_set=name)
            add(load,"dof","x");add(load,"scale",f,lc="1")
    lc=add(add(root,"LoadData"),"load_controller",id="1",type="loadcurve")
    add(lc,"interpolate","LINEAR");points=add(lc,"points")
    add(points,"pt","0,0");add(points,"pt","1,1")
    output=add(root,"Output")
    plot=add(output,"plotfile",type="febio")
    add(plot,"var",type="displacement");add(plot,"var",type="stress")
    log=add(output,"logfile")
    add(log,"node_data",data="ux;uy;uz",name="biosoft_displacement",delim=",")
    ET.indent(root)
    return ET.tostring(root,encoding="unicode",xml_declaration=True)

def compare_displacements(problem,displacements_mm):
    ref=problem["reference_displacements_mm"]
    if len(ref)!=len(displacements_mm) or any(len(v)!=3 or not all(math.isfinite(x) for x in v) for v in displacements_mm):
        raise ValueError("complete finite nodal displacement vectors required")
    scale=max(abs(x) for v in ref for x in v)
    error=max(abs(a-b) for v,w in zip(ref,displacements_mm) for a,b in zip(v,w))
    limit=max(1e-8,0.01*scale)
    return {"status":"PASS" if error<=limit else "FAIL","max_error_mm":error,"tolerance_mm":limit,
            "scope":"displacement comparison only, not external solver execution evidence"}
