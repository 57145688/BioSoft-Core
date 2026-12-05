"""Camera projection for small CAD wireframe previews."""
import math
from biosoft_tet_mesh import dot,cross,sub

def project(points,view,center,extent,azimuth=-45.0,elevation=35.264389682754654):
    p=[sub(v,center) for v in points]
    if view=="Top":return [(x,y) for x,y,z in p]
    if view=="Front":return [(x,z) for x,y,z in p]
    if view=="Right":return [(y,z) for x,y,z in p]
    if view!="Perspective":raise ValueError("unknown view")
    if not all(math.isfinite(v) for v in (azimuth,elevation)) or not -89<=elevation<=89:raise ValueError('invalid camera angle')
    a,e=map(math.radians,(azimuth,elevation))
    forward=(math.cos(e)*math.cos(a),math.cos(e)*math.sin(a),math.sin(e))
    right=(-math.sin(a),math.cos(a),0)
    up=cross(forward,right)
    distance=3*max(extent,1e-9)
    return [(dot(v,right)*distance/(distance-dot(v,forward)),dot(v,up)*distance/(distance-dot(v,forward))) for v in p]


def new_camera():
    return {"zoom":1.0,"pan":[0.0,0.0],"azimuth":-45.0,"elevation":35.264389682754654}

def navigate(camera,action,dx,dy=0):
    if not all(math.isfinite(v) for v in (dx,dy)):raise ValueError("nonfinite navigation")
    c={**camera,"pan":list(camera["pan"])}
    if action=="zoom":c["zoom"]=max(.1,min(20,c["zoom"]*1.15**max(-20,min(20,dx))))
    elif action=="pan":c["pan"]=[max(-100000,min(100000,c["pan"][0]+dx)),max(-100000,min(100000,c["pan"][1]+dy))]
    elif action=="orbit":
        c["azimuth"]=(c["azimuth"]+dx*.4)%360
        c["elevation"]=max(-89,min(89,c["elevation"]+dy*.4))
    else:raise ValueError("unknown camera action")
    return c
