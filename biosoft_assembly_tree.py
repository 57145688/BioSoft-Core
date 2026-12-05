"""Bounded open-tree rigid kinematics; mm, rad; no constraint solver."""
import math
from biosoft_assembly import frame,compose,transform

def solve_tree(joints,positions):
    if not isinstance(joints,list) or not 1<=len(joints)<=128:raise ValueError("invalid joint count")
    by={}
    for j in joints:
        k=j["id"]
        if not isinstance(k,str) or not k or k=="world" or k in by:raise ValueError("invalid joint ID")
        by[k]=j
    if set(positions)!=set(by):raise ValueError("position IDs must match joint IDs")
    frames={"world":frame()}
    remaining=set(by)
    while remaining:
        ready=sorted(k for k in remaining if by[k]["parent"] in frames)
        if not ready:raise ValueError("unknown parent or assembly cycle")
        for k in ready:
            j=by[k];q=positions[k];lo,hi=j["limits_rad"]
            if not all(math.isfinite(v) for v in (q,lo,hi)) or not lo<=q<=hi:raise ValueError("joint limit: "+k)
            frames[k]=compose(frames[j["parent"]],frame(j["offset_mm"],j["axis"],q))
            remaining.remove(k)
    return {"frames":frames,"scope":"open revolute tree, prescribed angles; no collision or dynamics"}

def world_path(assembly,anchors):
    if not 2<=len(anchors)<=10000:raise ValueError("invalid path")
    return [transform(assembly["frames"][a["frame"]],a["point_mm"]) for a in anchors]
