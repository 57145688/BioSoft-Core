"""Shared, bounded traction benchmark contract: SI material, mm geometry, N loads."""
import math
from biosoft_tet_mesh import box_mesh,sub,cross
from biosoft_material_library import validate_material

def traction_problem(mesh,material,traction_pa):
    if mesh!=box_mesh(mesh["size_mm"],mesh["divisions"]):raise ValueError("canonical box mesh required")
    m=validate_material(material)
    if m["model"]!="linear_elastic":raise ValueError("linear elastic record required")
    E=m["parameters"]["young_pa"];nu=m["parameters"]["poisson"]
    if not -.9<=nu<=.45 or type(traction_pa) not in (int,float) or not math.isfinite(traction_pa) or abs(traction_pa/E)>.02:
        raise ValueError("outside traction benchmark range")
    pts=mesh["nodes_mm"];lx,ly,lz=mesh["size_mm"]
    loads=[0.0]*len(pts)
    for face in mesh["boundary_faces"]:
        p=[pts[i] for i in face]
        if all(abs(v[0]-lx)<=lx*1e-12 for v in p):
            a=math.hypot(*cross(sub(p[1],p[0]),sub(p[2],p[0])))/2
            for i in face:loads[i]+=traction_pa*1e-6*a/3
    fixed={3*i for i,p in enumerate(pts) if p[0]==0}
    origin=pts.index([0,0,0]);anchor=pts.index([0,ly,0])
    fixed.update((3*origin+1,3*origin+2,3*anchor+2))
    return {"schema":"biosoft.fe.traction/1","mesh":mesh,"material":m,"traction_pa":traction_pa,
            "fixed_dofs":sorted(fixed),"nodal_forces_n":[[f,0,0] for f in loads],
            "reference_displacements_mm":[[traction_pa/E*p[0],-nu*traction_pa/E*p[1],-nu*traction_pa/E*p[2]] for p in pts],
            "scope":"canonical small-strain traction benchmark only"}
