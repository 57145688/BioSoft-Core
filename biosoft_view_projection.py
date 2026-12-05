"""Camera projection for small CAD wireframe previews."""
import math
from biosoft_tet_mesh import dot,cross,sub

def project(points,view,center,extent):
    p=[sub(v,center) for v in points]
    if view=="Top":return [(x,y) for x,y,z in p]
    if view=="Front":return [(x,z) for x,y,z in p]
    if view=="Right":return [(y,z) for x,y,z in p]
    if view!="Perspective":raise ValueError("unknown view")
    forward=(1/math.sqrt(3),-1/math.sqrt(3),1/math.sqrt(3))
    right=(1/math.sqrt(2),1/math.sqrt(2),0)
    up=cross(forward,right)
    distance=3*max(extent,1e-9)
    return [(dot(v,right)*distance/(distance-dot(v,forward)),dot(v,up)*distance/(distance-dot(v,forward))) for v in p]

