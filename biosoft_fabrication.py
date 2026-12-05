"""Geometry-only planar bench fabrication candidates; not a pressure rating."""
import math
from shapely.geometry import LineString, box
from shapely.ops import unary_union
from biosoft_outline import polygon, extrude_outline

def channel_region(outline, graph, radius_mm, margin_mm):
    if not all(math.isfinite(v) and v>0 for v in (radius_mm,margin_mm)):
        raise ValueError("positive radius and margin required")
    allowed=outline.buffer(-margin_mm)
    nodes={n["id"]:(n["x_mm"],n["y_mm"]) for n in graph["nodes"]}
    segments=[]
    for a,b in graph["edges"]:
        line=LineString([nodes[a],nodes[b]])
        if allowed.covers(line.buffer(radius_mm)):
            segments.append(line)
    if not segments:
        raise ValueError("no eligible segments")
    region=unary_union(segments).buffer(radius_mm)
    if region.geom_type!="Polygon" or region.interiors or not allowed.covers(region):
        raise ValueError("channel region must be connected, hole-free and contained")
    return region

def mold_candidates(outline, thickness_mm, border_mm, floor_mm):
    if not all(math.isfinite(v) and v>0 for v in (thickness_mm,border_mm,floor_mm)):
        raise ValueError("positive dimensions required")
    x0,y0,x1,y1=outline.bounds
    block=box(x0-border_mm,y0-border_mm,x1+border_mm,y1+border_mm)
    from build123d import Pos
    blank=extrude_outline(block,thickness_mm+floor_mm)
    cavity=Pos(0,0,floor_mm)*extrude_outline(outline,thickness_mm+0.1)
    tray=blank-cavity
    lid=extrude_outline(block,floor_mm)
    return tray,lid
