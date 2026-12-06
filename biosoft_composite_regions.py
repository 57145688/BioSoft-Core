"""Rectangular laminated research coupon: exact partition, SDF and optional BRep.
All lengths mm. No product geometry, bond qualification, or contact safety claims.
"""
import math
from biosoft_recipe import dual_recipe

def dimension(v):
    if type(v) not in (float,int) or not math.isfinite(v) or not .1<=v<=1000:
        raise ValueError("dimension must be 0.1..1000 mm")
    return float(v)

def laminate(length_mm,width_mm,core_thickness_mm,face_thickness_mm):
    """Symmetric three-layer flat coupon, no overlapping material interiors."""
    l,w,c,t=map(dimension,(length_mm,width_mm,core_thickness_mm,face_thickness_mm))
    h=c+2*t
    if h>1000:raise ValueError("total thickness limit")
    regions=[]
    for name,role,z,th in (("lower_face","shell",-(c+t)/2,t),("core","core",0,c),("upper_face","shell",(c+t)/2,t)):
        lo=[-l/2,-w/2,z-th/2];hi=[l/2,w/2,z+th/2]
        regions.append({"id":name,"role":role,"lower_mm":lo,"upper_mm":hi,"volume_mm3":l*w*th,
                        "sdf":{"op":"box","center":[0,0,z],"half_size":[l/2,w/2,th/2]}})
    core=l*w*c;shell=2*l*w*t;total=l*w*h
    if not math.isclose(core+shell,total,rel_tol=1e-12):raise ValueError("volume mismatch")
    return {"schema":"biosoft.laminate/1","parameters":{"length_mm":l,"width_mm":w,"core_thickness_mm":c,"face_thickness_mm":t},
            "regions":regions,"volumes_mm3":{"core":core,"shell":shell,"total":total},
            "interfaces":[{"regions":["lower_face","core"],"z_mm":-c/2,"area_mm2":l*w},{"regions":["core","upper_face"],"z_mm":c/2,"area_mm2":l*w}],
            "geometry_status":"analytical_disjoint_rectangular_partition","qualification":"research_only"}

def validate_partition(p):
    if not isinstance(p,dict) or p!=laminate(**p["parameters"]):raise ValueError("modified partition")
    return p

def laminate_recipe(partition,inner_grade,outer_grade,allowance_percent=5):
    p=validate_partition(partition)
    result=dual_recipe(inner_grade,outer_grade,p["volumes_mm3"]["core"],p["volumes_mm3"]["shell"],allowance_percent)
    result["geometry_status"]=p["geometry_status"]
    result["partition"]=p
    result["region_grades"]={r["id"]:inner_grade if r["role"]=="core" else outer_grade for r in p["regions"]}
    return result

def box_edges(r):
    lo,hi=r["lower_mm"],r["upper_mm"]
    points=[[hi[a] if i&(1<<a) else lo[a] for a in range(3)] for i in range(8)]
    edges=[(i,i|(1<<a)) for i in range(8) for a in range(3) if not i&(1<<a)]
    return points,edges

def build_brep(partition):
    from build123d import Box,Pos
    p=validate_partition(partition)
    parts={}
    for r in p["regions"]:
        lo,hi=r["lower_mm"],r["upper_mm"]
        dims=[b-a for a,b in zip(lo,hi)]
        center=[(a+b)/2 for a,b in zip(lo,hi)]
        shape=Pos(*center)*Box(*dims)
        valid=shape.is_valid
        if callable(valid):valid=valid()
        if not valid or len(shape.solids())!=1 or not math.isclose(float(shape.volume),r["volume_mm3"],rel_tol=1e-8):
            raise ValueError("invalid BRep region "+r["id"])
        parts[r["id"]]=shape
    return parts

def export_partition(partition,folder):
    from biosoft_geometry import export_model
    p=validate_partition(partition)
    return {"partition":p,"parts":{k:export_model(s,folder,k) for k,s in build_brep(p).items()},
            "scope":"independent region geometry only; not bonded mesh or manufacturing release"}
