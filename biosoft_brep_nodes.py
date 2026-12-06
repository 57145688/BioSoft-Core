"""In-memory BRep node chain: source -> offset -> boundary -> extrude.

Shapes flow between nodes without file I/O; design_cli exports the final solid.
All dimensions are millimetres and validated before use.
"""
import math

def _positive(value,label,lo=.01,hi=1000):
    if type(value) not in (int,float) or not math.isfinite(value) or not lo<=value<=hi:
        raise ValueError("invalid "+label)
    return float(value)

def _valid(shape):
    valid=shape.is_valid
    if callable(valid):valid=valid()
    if not valid or not shape.solids():raise ValueError("invalid or empty BRep")
    return shape

def source(p,i):
    if i:raise ValueError("operation input slots mismatch")
    kind=p.get("source")
    if kind=="box":
        from build123d import Box
        size=p.get("size_mm")
        if not isinstance(size,list) or len(size)!=3:raise ValueError("size_mm requires three values")
        return _valid(Box(*[_positive(v,"size") for v in size]))
    if kind=="cylinder":
        from build123d import Cylinder
        return _valid(Cylinder(_positive(p.get("radius_mm"),"radius"),_positive(p.get("height_mm"),"height")))
    if kind=="outline":
        from biosoft_outline import polygon,extrude_outline
        points=p.get("points")
        if not isinstance(points,list) or len(points)<3:raise ValueError("outline points required")
        return _valid(extrude_outline(polygon(points),_positive(p.get("thickness_mm"),"thickness")))
    raise ValueError("source must be box/cylinder/outline")

def offset_node(p,i):
    if set(i)!={"shape"}:raise ValueError("operation input slots mismatch")
    from build123d import offset
    amount=p.get("amount_mm")
    if type(amount) not in (int,float) or not math.isfinite(amount) or not 0.01<=abs(amount)<=1000:
        raise ValueError("invalid offset amount")
    return _valid(offset(i["shape"],float(amount)))

def boundary(p,i):
    if set(i)!={"shape"}:raise ValueError("operation input slots mismatch")
    faces=[f for f in i["shape"].faces() if f.is_planar]
    if not faces:raise ValueError("no planar boundary face")
    return max(faces,key=lambda f:f.area)

def extrude(p,i):
    if set(i)!={"face"}:raise ValueError("operation input slots mismatch")
    from build123d import extrude
    return _valid(extrude(i["face"],amount=_positive(p.get("height_mm"),"height")))
