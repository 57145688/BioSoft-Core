"""GUI-neutral CAD toolkit over build123d/OCCT; millimetres, strict validation.

Backs the Rhino-style workbench menu. Every operation is deterministic and
returns plain Python data so it can be unit-tested without a display.
"""
import math
from pathlib import Path

PRIMITIVE_ARITY={"box":3,"cylinder":2,"sphere":1,"cone":3}

def _finite(values,lo=.01,hi=1000):
    if not all(type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi for v in values):
        raise ValueError("parameters must be finite and within [0.01, 1000] mm")
    return list(values)

def _check(shape):
    valid=shape.is_valid
    if callable(valid):valid=valid()
    volume=float(shape.volume)
    if not valid or not math.isfinite(volume) or volume<=0:
        raise ValueError("invalid or empty BRep")
    return shape

def primitive(kind,values):
    from build123d import Box,Cylinder,Sphere,Cone
    if kind not in PRIMITIVE_ARITY or len(values)!=PRIMITIVE_ARITY[kind]:
        raise ValueError("invalid primitive kind or parameter count")
    _finite(values)
    if kind=="cone" and values[0]==values[1]:
        raise ValueError("use cylinder for equal radii")
    return _check({"box":Box,"cylinder":Cylinder,"sphere":Sphere,"cone":Cone}[kind](*values))

def import_brep(path):
    from build123d import import_step
    p=Path(path).resolve(strict=True)
    if p.suffix.lower() not in (".step",".stp"):
        raise ValueError("only .step/.stp supported")
    if p.stat().st_size>100_000_000:
        raise ValueError("STEP exceeds 100 MB")
    return _check(import_step(str(p)))

def boolean(op,a,b):
    if op=="union":shape=a+b
    elif op=="difference":shape=a-b
    elif op=="intersection":shape=a&b
    else:raise ValueError("unknown boolean operation")
    return _check(shape)

def transform(shape,op,values):
    from build123d import Pos,Rot
    _finite(values,lo=-1000,hi=1000)
    if op=="move":moved=Pos(*values)*shape
    elif op=="rotate":moved=Rot(*values)*shape
    else:raise ValueError("unknown transform")
    moved=_check(moved)
    if not math.isclose(float(shape.volume),float(moved.volume),rel_tol=1e-7):
        raise ValueError("rigid transform changed volume")
    return moved

def analyze(shape):
    box=shape.bounding_box()
    center=shape.center()
    return {"schema":"biosoft.cad.analysis/1","units":"mm",
            "volume_mm3":float(shape.volume),"area_mm2":float(shape.area),
            "centroid_mm":[center.X,center.Y,center.Z],
            "bbox_min_mm":[box.min.X,box.min.Y,box.min.Z],
            "bbox_max_mm":[box.max.X,box.max.Y,box.max.Z],
            "solid_count":len(shape.solids()),"valid":True}

def export(shape,folder,name):
    from biosoft_geometry import export_model
    return export_model(shape,Path(folder),name)

def preview(shape):
    from biosoft_display_mesh import brep_preview
    return brep_preview(shape)
