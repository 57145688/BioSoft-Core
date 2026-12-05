"""Upstream NURBS evaluator and FE mesh conversion. No CAD qualification."""
import math
from pathlib import Path

def sample_nurbs(points,weights,degree,knots,count=101):
    from geomdl import NURBS
    if type(degree) is not int or not 1<=degree<=5 or not degree+1<=len(points)<=128 or len(weights)!=len(points) or len(knots)!=len(points)+degree+1:raise ValueError("invalid NURBS dimensions")
    if type(count) is not int or not 2<=count<=1000:raise ValueError("invalid sample count")
    if not all(len(p)==3 and all(math.isfinite(x) and abs(x)<=10000 for x in p) for p in points):raise ValueError("invalid control points")
    if not all(math.isfinite(w) and .0001<=w<=10000 for w in weights):raise ValueError("invalid weights")
    if not all(math.isfinite(k) for k in knots) or sorted(knots)!=list(knots) or knots[0]!=0 or knots[-1]!=1 or any(k!=0 for k in knots[:degree+1]) or any(k!=1 for k in knots[-degree-1:]):raise ValueError("expected clamped normalized knots")
    c=NURBS.Curve();c.degree=degree;c.ctrlpts=points;c.weights=weights;c.knotvector=knots
    result=[list(c.evaluate_single(i/(count-1))) for i in range(count)]
    return {"scope":"NURBS sampled curve, not BRep surface","units":"mm","points":result}

def convert_tetra_vtu(source,target):
    import meshio,numpy as np
    p=Path(source);out=Path(target)
    if p.suffix.lower()!=".vtk" or out.suffix.lower()!=".vtu" or out.exists() or p.stat().st_size>100_000_000:raise ValueError("expected bounded VTK input and new VTU path")
    mesh=meshio.read(p)
    if not mesh.cells or any(c.type!="tetra" for c in mesh.cells):raise ValueError("tetrahedra required")
    u=mesh.point_data.get("displacement_m")
    if u is None or u.shape!=mesh.points.shape or not np.all(np.isfinite(u)) or not np.all(np.isfinite(mesh.points)):raise ValueError("invalid displacement field")
    for key,blocks in mesh.cell_data.items():
        if len(blocks)!=len(mesh.cells) or any(not np.all(np.isfinite(v)) for v in blocks):raise ValueError("invalid cell result "+key)
    meshio.write(out,mesh,file_format="vtu")
    read=meshio.read(out)
    if not np.array_equal(read.points,mesh.points) or not np.array_equal(read.point_data["displacement_m"],u) or not np.array_equal(read.get_cells_type("tetra"),mesh.get_cells_type("tetra")):raise ValueError("mesh roundtrip mismatch")
    if set(read.cell_data)!=set(mesh.cell_data):raise ValueError("cell field names changed")
    for key in mesh.cell_data:
        if not np.array_equal(read.get_cell_data(key,"tetra"),mesh.get_cell_data(key,"tetra")):raise ValueError("cell field changed: "+key)
    return {"status":"PASS","cell_fields":sorted(mesh.cell_data),"nodes":len(mesh.points),"tetrahedra":len(mesh.get_cells_type("tetra")),"units":"m","scope":"format exchange, not new solution"}
