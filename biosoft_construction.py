"""Bounded coordinate construction and exact polyline operations in mm."""
import math
from biosoft_tet_mesh import dot

AXES={"XY":((1,0,0),(0,1,0),(0,0,1)),
      "XZ":((1,0,0),(0,0,1),(0,-1,0)),
      "YZ":((0,1,0),(0,0,1),(1,0,0))}
WORLD={"plane":"XY","origin_mm":[0,0,0]}

def vector(v):
    if not isinstance(v,(list,tuple)) or len(v)!=3 or not all(type(x) in (int,float) and math.isfinite(x) and abs(x)<=1e6 for x in v):
        raise ValueError("three finite coordinates within +/-1e6 mm required")
    return list(v)

def validate_plane(p):
    if not isinstance(p,dict) or set(p)!={"plane","origin_mm"} or p["plane"] not in AXES:raise ValueError("invalid construction plane")
    return {"plane":p["plane"],"origin_mm":vector(p["origin_mm"])}

def local_vector(p,v):
    p=validate_plane(p);v=vector(v)
    return vector([sum(v[j]*AXES[p["plane"]][j][i] for j in range(3)) for i in range(3)])

def to_world(p,v):
    w=local_vector(p,v)
    return vector([a+b for a,b in zip(p["origin_mm"],w)])

def to_local(p,v):
    p=validate_plane(p);v=vector(v)
    d=[a-b for a,b in zip(v,p["origin_mm"])]
    return vector([dot(d,axis) for axis in AXES[p["plane"]]])

def polyline(points_mm):
    if not isinstance(points_mm,list) or not 2<=len(points_mm)<=1000:raise ValueError("2..1000 points required")
    pts=[vector(p) for p in points_mm]
    if any(math.dist(a,b)<=1e-9 for a,b in zip(pts,pts[1:])):raise ValueError("degenerate segment")
    return {"representation":"polyline","units":"mm","points_mm":pts,"length_mm":sum(math.dist(a,b) for a,b in zip(pts,pts[1:]))}

def transform(points,plane,kind,value,center_mm=None):
    pts=polyline(points)["points_mm"]
    if kind=="move":
        d=local_vector(plane,value)
        out=[[a+b for a,b in zip(p,d)] for p in pts]
    elif kind in ("rotate","scale"):
        if type(value) not in (int,float) or not math.isfinite(value):raise ValueError("invalid transform value")
        center=to_local(plane,vector(center_mm))
        if kind=="scale" and not .001<=value<=1000:raise ValueError("scale outside .001..1000")
        if kind=="rotate":c=math.cos(math.radians(value%360));s=math.sin(math.radians(value%360))
        out=[]
        for p in pts:
            x,y,z=[a-b for a,b in zip(to_local(plane,p),center)]
            q=[c*x-s*y,s*x+c*y,z] if kind=="rotate" else [value*x,value*y,value*z]
            out.append(to_world(plane,[a+b for a,b in zip(q,center)]))
    else:raise ValueError("unsupported transform")
    return polyline(out)["points_mm"]

def parse_point(token,plane,previous=None,snap=None):
    if token.lower()=="snap":
        if snap is None:raise ValueError("no current snap")
        return vector(snap)
    world=token.lower().startswith("w:")
    relative=token.startswith("@")
    parts=(token[2:] if world else token[1:] if relative else token).split(",")
    if len(parts)==2:parts.append("0")
    v=vector([float(x) for x in parts])
    if world:return v
    if relative:
        if previous is None:raise ValueError("relative point requires preceding point")
        return vector([a+b for a,b in zip(previous,local_vector(plane,v))])
    return to_world(plane,v)

def command_from_text(text,scene,snap=None):
    """Translate explicit CAD commands into the existing validated scene command envelope."""
    import shlex
    args=shlex.split(text)
    if not args:raise ValueError("empty command")
    verb=args.pop(0).lower()
    p=scene.get("cplane",WORLD)
    if verb=="cplane" and len(args) in (1,2):
        origin=parse_point(args[1],WORLD,snap=snap) if len(args)==2 else [0,0,0]
        return {"op":"set_cplane","cplane":validate_plane({"plane":args[0].upper(),"origin_mm":origin})}
    if verb in ("line","polyline") and len(args)>=3:
        key=args.pop(0)
        if verb=="line" and len(args)!=2:raise ValueError("Line requires two points")
        points=[]
        for token in args:points.append(parse_point(token,p,points[-1] if points else None,snap))
        return {"op":"node_add","node":{"id":key,"op":"polyline","parameters":{"points_mm":polyline(points)["points_mm"]}}}
    if verb in ("move","rotate","scale") and len(args)==(2 if verb=="move" else 3):
        key=args[0];n=next((n for n in scene["graph"]["nodes"] if n["id"]==key),None)
        if n is None or n["op"]!="polyline":raise ValueError("transform currently supports polyline objects only")
        value=vector([float(x) for x in args[1].split(",")]) if verb=="move" else float(args[1])
        center=parse_point(args[2],p,snap=snap) if verb!="move" else None
        pts=transform(n["parameters"]["points_mm"],p,verb,value,center)
        return {"op":"set_parameter","id":key,"name":"points_mm","value":pts}
    raise ValueError("Use CPlane XY|XZ|YZ [origin], Line id p1 p2, Polyline id p1 p2 ..., Move id dx,dy,dz, Rotate id deg center, Scale id factor center")

def nearest_snap(records,project_point,screen_xy,mode="endpoint",radius_px=12):
    if mode not in ("endpoint","midpoint"):raise ValueError("invalid snap mode")
    best=None
    for key,rec in records:
        pts=rec["points_mm"]
        if mode=="endpoint":candidates=(pts[i] for i in sorted({i for edge in rec["edges"] for i in edge}))
        else:candidates=([(.5*a+.5*b) for a,b in zip(pts[i],pts[j])] for i,j in rec["edges"])
        for pt in candidates:
            xy=project_point(pt)
            distance=math.dist(xy,screen_xy)
            if distance<=radius_px and (best is None or distance<best["distance_px"]):
                best={"id":key,"point_mm":list(pt),"mode":mode,"distance_px":distance,"representation":rec["representation"]}
    return best
