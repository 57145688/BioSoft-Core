"""Analytical signed-distance primitives, mm; negative inside. Bounded expression tree."""
import math

def vec(v):
    if len(v)!=3 or not all(math.isfinite(x) for x in v):
        raise ValueError("finite XYZ required")
    return tuple(v)

def positive(v):
    if not math.isfinite(v) or v<=0:raise ValueError("positive finite dimension required")
    return v

def compile_sdf(spec):
    count=0
    def build(s,depth):
        nonlocal count
        count+=1
        if count>255 or depth>16:raise ValueError("SDF expression too large")
        op=s["op"]
        if op=="sphere":
            c=vec(s["center"]);r=positive(s["radius"])
            return lambda p:math.dist(p,c)-r
        if op=="box":
            c=vec(s["center"]);h=tuple(positive(x) for x in vec(s["half_size"]))
            def box(p):
                q=[abs(x-y)-z for x,y,z in zip(p,c,h)]
                return math.sqrt(sum(max(x,0)**2 for x in q))+min(max(q),0)
            return box
        if op in ("union","intersection","difference"):
            a=build(s["a"],depth+1);b=build(s["b"],depth+1)
            if op=="union":return lambda p:min(a(p),b(p))
            if op=="intersection":return lambda p:max(a(p),b(p))
            return lambda p:max(a(p),-b(p))
        if op=="offset":
            f=build(s["child"],depth+1);d=s["distance"]
            if not math.isfinite(d):raise ValueError("invalid offset")
            return lambda p:f(p)-d
        raise ValueError("unknown SDF operation")
    f=build(spec,0)
    return lambda p:f(vec(p))
