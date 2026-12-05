"""Raster medial axis candidate; grid resolution is explicit, not exact BRep."""
import math
import numpy as np
from shapely import contains_xy
from skimage.morphology import medial_axis

def skeleton(poly, pitch_mm=0.5):
    if not math.isfinite(pitch_mm) or pitch_mm<=0:
        raise ValueError("invalid pitch")
    x0,y0,x1,y1=poly.bounds
    nx=math.ceil((x1-x0)/pitch_mm)+3
    ny=math.ceil((y1-y0)/pitch_mm)+3
    if nx*ny>2_000_000:
        raise ValueError("raster too large")
    x=x0-pitch_mm+np.arange(nx)*pitch_mm
    y=y0-pitch_mm+np.arange(ny)*pitch_mm
    xx,yy=np.meshgrid(x,y)
    mask=contains_xy(poly,xx,yy)
    axis,dist=medial_axis(mask,return_distance=True,rng=0)
    cells=[tuple(map(int,p)) for p in np.argwhere(axis)]
    lookup={p:i for i,p in enumerate(cells)}
    nodes=[{"id":i,"x_mm":float(x[c]),"y_mm":float(y[r]),"raster_radius_mm":float(dist[r,c]*pitch_mm)} for i,(r,c) in enumerate(cells)]
    edges=[]
    for i,(r,c) in enumerate(cells):
        for dr,dc in ((0,1),(1,-1),(1,0),(1,1)):
            j=lookup.get((r+dr,c+dc))
            if j is not None: edges.append([i,j])
    if not nodes: raise ValueError("empty skeleton")
    return {"pitch_mm":pitch_mm,"nodes":nodes,"edges":edges,"scope":"unpruned pixel graph; radii approximate"}
