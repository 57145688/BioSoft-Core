"""Restricted planar polygon import, explicit mm coordinates."""
import math
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from shapely.geometry import Polygon

def polygon(points):
    if len(points) < 3 or len(points) > 10000:
        raise ValueError("invalid vertex count")
    if any(len(p)!=2 or not all(math.isfinite(float(v)) for v in p) for p in points):
        raise ValueError("invalid coordinate")
    shape=Polygon(points)
    if not shape.is_valid or shape.area <= 1e-8:
        raise ValueError("invalid or self-intersecting polygon")
    return shape

def load_outline(path, scale_mm=1.0):
    path=Path(path)
    if not math.isfinite(scale_mm) or scale_mm <= 0:
        raise ValueError("invalid scale")
    if path.stat().st_size > 2_000_000:
        raise ValueError("input too large")
    if path.suffix.lower()==".json":
        points=json.loads(path.read_text(encoding="utf-8"))["points"]
    elif path.suffix.lower()==".svg":
        root=ET.parse(path).getroot()
        tags=lambda e:e.tag.split("}")[-1]
        if any(tags(e) not in ("svg","polygon") or "transform" in e.attrib for e in root.iter()):
            raise ValueError("only a single untransformed SVG polygon supported")
        items=[e for e in root.iter() if tags(e)=="polygon"]
        if len(items)!=1:
            raise ValueError("exactly one polygon required")
        import re
        vals=[float(v) for v in re.split(r"[\s,]+",items[0].attrib["points"].strip())]
        if len(vals)%2: raise ValueError("odd coordinate count")
        points=list(zip(vals[::2],vals[1::2]))
    elif path.suffix.lower()==".dxf":
        import ezdxf
        entities=list(ezdxf.readfile(path).modelspace())
        if len(entities)!=1 or entities[0].dxftype()!="LWPOLYLINE" or not entities[0].closed:
            raise ValueError("one closed LWPOLYLINE required")
        e=entities[0]
        if abs(e.dxf.elevation)>1e-9 or tuple(e.dxf.extrusion)!=(0,0,1):
            raise ValueError("only XY plane supported")
        rows=list(e.get_points("xyb"))
        if any(abs(b)>1e-9 for x,y,b in rows):
            raise ValueError("bulges not supported")
        points=[(x,y) for x,y,b in rows]
    else:
        raise ValueError("unsupported file")
    return polygon([(float(x)*scale_mm,float(y)*scale_mm) for x,y in points])

def extrude_outline(poly, thickness_mm):
    from build123d import Wire, Face, extrude
    if not math.isfinite(thickness_mm) or thickness_mm<=0 or poly.interiors:
        raise ValueError("positive thickness and no holes required")
    wire=Wire.make_polygon([(x,y,0) for x,y in poly.exterior.coords[:-1]],close=True)
    return extrude(Face(wire),amount=thickness_mm,dir=(0,0,1))
