"""Scalar field on explicit XYZ samples. Units and coordinate frame are caller-defined."""
import math

def scalar_field(points, values, unit, frame="cad_mm"):
    if not isinstance(unit,str) or not unit or not isinstance(frame,str) or not frame:
        raise ValueError("unit and coordinate frame required")
    if not points or len(points)!=len(values) or len(points)>100000:
        raise ValueError("invalid sample count")
    pts=[]
    for p in points:
        if len(p)!=3 or not all(math.isfinite(v) for v in p):
            raise ValueError("invalid coordinate")
        pts.append(tuple(float(v) for v in p))
    if len(set(pts))!=len(pts) or not all(math.isfinite(v) for v in values):
        raise ValueError("duplicate coordinate or invalid value")
    return {"points":pts,"values":[float(v) for v in values],"unit":unit,"frame":frame}

def sample_nearest(field, point):
    if len(point)!=3 or not all(math.isfinite(v) for v in point):
        raise ValueError("invalid query point")
    k=min(range(len(field["points"])),key=lambda i:math.dist(point,field["points"][i]))
    return {"value":field["values"][k],"unit":field["unit"],
            "distance":math.dist(point,field["points"][k]),"frame":field["frame"],
            "method":"nearest_neighbor"}
