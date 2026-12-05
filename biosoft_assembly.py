"""Rigid transforms: XYZ in mm, right-handed rotation, radians."""
import math

def xyz(v):
    if len(v)!=3 or not all(math.isfinite(x) for x in v):raise ValueError("finite XYZ required")
    return tuple(float(x) for x in v)

def matvec(m,v):
    return tuple(sum(a*b for a,b in zip(row,v)) for row in m)

def matmul(a,b):
    return tuple(tuple(sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)) for i in range(3))

def rotation(axis,angle):
    x,y,z=xyz(axis);n=math.hypot(x,y,z)
    if n<=1e-12 or not math.isfinite(angle):raise ValueError("invalid rotation")
    x,y,z=x/n,y/n,z/n
    c=math.cos(angle);s=math.sin(angle);t=1-c
    return ((c+x*x*t,x*y*t-z*s,x*z*t+y*s),(y*x*t+z*s,c+y*y*t,y*z*t-x*s),(z*x*t-y*s,z*y*t+x*s,c+z*z*t))

def frame(translation=(0,0,0),axis=(0,0,1),angle=0):
    return rotation(axis,angle),xyz(translation)

def transform(f,point):
    r,t=f
    return tuple(a+b for a,b in zip(matvec(r,xyz(point)),t))

def compose(parent,child):
    return matmul(parent[0],child[0]),transform(parent,child[1])

def inverse(f):
    r,t=f
    rt=tuple(zip(*r))
    return rt,matvec(rt,tuple(-x for x in t))

def revolute_chain(joints,angles,base=None):
    """Each joint: id, offset_mm in parent frame, axis in zero-angle joint frame.
    Returns world frames at joints; angles are commanded radians, not servo signals."""
    if len(joints)!=len(angles) or len(joints)>128:raise ValueError("invalid chain size")
    result={};current=frame() if base is None else base
    for j,a in zip(joints,angles):
        k=j["id"]
        if not isinstance(k,str) or not k or k in result:raise ValueError("invalid joint ID")
        lo,hi=j["limits_rad"]
        if not all(math.isfinite(v) for v in (lo,hi,a)) or not lo<=a<=hi:raise ValueError("joint angle outside limits")
        current=compose(current,frame(j["offset_mm"],j["axis"],a))
        result[k]=current
    return result
