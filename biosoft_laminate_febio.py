"""FEBio multi-domain constrained laminate benchmark, independent of single-material API."""
import math
import re
import xml.etree.ElementTree as ET
from biosoft_laminate_materials import constrained_patch
from biosoft_tet_mesh import sub,cross
from biosoft_febio import compare_displacements
from biosoft_febio_results import read_final_displacements,read_final_element_stress,has_record

def laminate_problem(mesh,core_young_pa=2000000,face_young_pa=1000000,poisson=.25,traction_pa=1000):
    reference=constrained_patch(mesh,core_young_pa,face_young_pa,poisson,traction_pa)
    if abs(traction_pa)/min(core_young_pa,face_young_pa)>.001:
        raise ValueError("external comparison limited to 0.1 percent nominal strain")
    pts=mesh["nodes_mm"];regions=mesh["partition"]["regions"]
    low=regions[0]["lower_mm"][2];high=regions[-1]["upper_mm"][2]
    fixed=[3*i+a for i,p in enumerate(pts) for a in range(3) if a<2 or p[2]==low]
    loads=[0.0]*len(pts)
    for tri in mesh["boundary_faces"]:
        if all(pts[i][2]==high for i in tri):
            a,b,c=[pts[i] for i in tri]
            area=math.hypot(*cross(sub(b,a),sub(c,a)))/2
            for i in tri:loads[i]+=traction_pa*1e-6*area/3
    E=reference["young_pa_by_region"]
    M={k:v*(1-poisson)/((1+poisson)*(1-2*poisson)) for k,v in E.items()}
    exact=[[0.,0.,sum(max(0,min(p[2],r["upper_mm"][2])-r["lower_mm"][2])*traction_pa/M[r["id"]] for r in regions)] for p in pts]
    return {"schema":"biosoft.fe.laminate/1","mesh":mesh,"core_young_pa":core_young_pa,
            "face_young_pa":face_young_pa,"poisson":poisson,"traction_pa":traction_pa,
            "young_pa_by_region":E,"fixed_dofs":fixed,"nodal_forces_n":[[0.,0.,f] for f in loads],
            "reference_displacements_mm":exact,"material_basis":"synthetic_benchmark_only",
            "qualification":"research_only"}

def validate_problem(p):
    if p!=laminate_problem(p["mesh"],p["core_young_pa"],p["face_young_pa"],p["poisson"],p["traction_pa"]):
        raise ValueError("modified problem")
    return p

def build_laminate_deck(problem):
    p=validate_problem(problem)
    root=ET.Element("febio_spec",version="4.0")
    def add(parent,tag,value=None,**attrs):
        e=ET.SubElement(parent,tag,attrs)
        if value is not None:e.text=str(value)
        return e
    add(root,"Module",type="solid")
    control=add(root,"Control")
    add(control,"analysis","STATIC");add(control,"time_steps",10);add(control,"step_size",.1)
    solver=add(control,"solver",type="solid")
    add(solver,"max_refs",15);add(solver,"qn_method",type="BFGS")
    materials=add(root,"Material")
    for i,(name,E) in enumerate((("shell",p["face_young_pa"]),("core",p["core_young_pa"])),1):
        m=add(materials,"material",id=str(i),name=name,type="isotropic elastic")
        add(m,"density",1e-9);add(m,"E",E*1e-6);add(m,"v",p["poisson"])
    mesh=add(root,"Mesh")
    nodes=add(mesh,"Nodes",name="nodes")
    for i,xyz in enumerate(p["mesh"]["nodes_mm"],1):
        add(nodes,"node",",".join(map(str,xyz)),id=str(i))
    regions=p["mesh"]["partition"]["regions"]
    for r in regions:
        elements=add(mesh,"Elements",type="tet4",name=r["id"])
        for i,(t,tag) in enumerate(zip(p["mesh"]["elements"],p["mesh"]["element_regions"]),1):
            if tag==r["id"]:add(elements,"elem",",".join(str(j+1) for j in t),id=str(i))
    bcsets=[]
    for axis,key in enumerate("xyz"):
        ids=[d//3+1 for d in p["fixed_dofs"] if d%3==axis]
        name="fix_"+key
        add(mesh,"NodeSet",",".join(map(str,ids)),name=name);bcsets.append((name,axis))
    force_sets=[]
    for i,f in enumerate(p["nodal_forces_n"],1):
        if f[2]:
            name="load_"+str(i);add(mesh,"NodeSet",i,name=name);force_sets.append((name,f[2]))
    domains=add(root,"MeshDomains")
    for r in regions:add(domains,"SolidDomain",name=r["id"],mat=r["role"])
    boundary=add(root,"Boundary")
    for name,axis in bcsets:
        bc=add(boundary,"bc",type="zero displacement",node_set=name)
        for j,key in enumerate("xyz"):add(bc,key+"_dof",int(j==axis))
    loads=add(root,"Loads")
    for name,f in force_sets:
        load=add(loads,"nodal_load",type="nodal_load",node_set=name)
        add(load,"dof","z");add(load,"scale",f,lc="1")
    lc=add(add(root,"LoadData"),"load_controller",id="1",type="loadcurve")
    add(lc,"interpolate","LINEAR");points=add(lc,"points")
    add(points,"pt","0,0");add(points,"pt","1,1")
    output=add(root,"Output")
    plot=add(output,"plotfile",type="febio")
    add(plot,"var",type="displacement");add(plot,"var",type="stress")
    log=add(output,"logfile")
    add(log,"node_data",data="ux;uy;uz",name="biosoft_displacement",delim=",")
    add(log,"element_data",data="sx;sy;sz;sxy;syz;sxz",name="biosoft_stress",delim=",")
    ET.indent(root)
    return ET.tostring(root,encoding="unicode",xml_declaration=True)

def expected_element_stress(problem):
    """Uniform constrained-strain Cauchy stress, independent of region modulus."""
    p=validate_problem(problem)
    lateral=p["traction_pa"]*p["poisson"]/(1-p["poisson"])
    return [[lateral,lateral,p["traction_pa"],0.,0.,0.] for _ in p["mesh"]["elements"]]

def compare_element_stress(problem,stress_pa):
    p=validate_problem(problem)
    expected=expected_element_stress(p)
    if len(stress_pa)!=len(expected) or any(len(v)!=6 or not all(math.isfinite(x) for x in v) for v in stress_pa):
        raise ValueError("complete finite element stress tensors required")
    scale=max(abs(x) for v in expected for x in v)
    error=max(abs(a-b) for va,vb in zip(expected,stress_pa) for a,b in zip(va,vb))
    limit=max(1e-8,0.01*scale)
    return {"status":"PASS" if error<=limit else "FAIL","max_error_pa":error,"tolerance_pa":limit,
            "stress_order":["xx","yy","zz","xy","yz","xz"],
            "scope":"element stress comparison only, not reaction or solver certification"}

def review_laminate_log(problem,log_text,require_stress=False):
    p=validate_problem(problem)
    if not any(re.fullmatch(r"\s*N\s*O\s*R\s*M\s*A\s*L\s+T\s*E\s*R\s*M\s*I\s*N\s*A\s*T\s*I\s*O\s*N\s*",line,re.I) for line in log_text.splitlines()):
        raise ValueError("normal termination not found")
    result=read_final_displacements(log_text,len(p["mesh"]["nodes_mm"]))
    stress=None
    if has_record(log_text,"biosoft_stress"):
        s=read_final_element_stress(log_text,len(p["mesh"]["elements"]))
        if s["step"]!=result["step"] or not math.isclose(s["time"],result["time"],rel_tol=0,abs_tol=1e-8):
            raise ValueError("displacement and stress have different final increments")
        stress={**s,"comparison":compare_element_stress(p,s["element_stress_pa"])}
    elif require_stress:
        raise ValueError("element stress record not found")
    scope="displacement"+(" and element stress" if stress else "")+" comparison only; reaction, interface and nonlinear qualification pending"
    return {**result,"comparison":compare_displacements(p,result["displacements_mm"]),
            "stress_review":stress,"scope":scope}
