"""Bounded uniform-grid zero-isosurface extraction, XYZ in mm."""
import math
from biosoft_sdf import compile_sdf,vec

def grid_plan(lower,upper,pitch_mm):
    lo,hi=vec(lower),vec(upper)
    if not math.isfinite(pitch_mm) or pitch_mm<=0 or any(b<=a for a,b in zip(lo,hi)):
        raise ValueError("invalid sampling bounds")
    spans=[(b-a)/pitch_mm for a,b in zip(lo,hi)]
    if not all(math.isfinite(n) and n<=200 for n in spans):raise ValueError("grid axis limit")
    counts=tuple(max(3,math.ceil(n)+1) for n in spans)
    if math.prod(counts)>500000:raise ValueError("grid sample limit")
    spacing=tuple((b-a)/(n-1) for a,b,n in zip(lo,hi,counts))
    return lo,hi,counts,spacing

def reconstruct(spec,lower,upper,pitch_mm):
    import numpy as np
    import trimesh
    from skimage.measure import marching_cubes
    f=compile_sdf(spec)
    lo,hi,counts,spacing=grid_plan(lower,upper,pitch_mm)
    axes=[np.linspace(a,b,n) for a,b,n in zip(lo,hi,counts)]
    values=np.fromiter((f((x,y,z)) for x in axes[0] for y in axes[1] for z in axes[2]),dtype=np.float32,count=math.prod(counts)).reshape(counts)
    if not np.isfinite(values).all():raise ValueError("nonfinite field")
    for axis in range(3):
        if np.any(np.take(values,0,axis=axis)<=0) or np.any(np.take(values,-1,axis=axis)<=0):
            raise ValueError("surface intersects sampling boundary; enlarge bounds")
    if not np.any(values<0):raise ValueError("no resolved interior")
    vertices,faces,_,_=marching_cubes(values,level=0,spacing=spacing,gradient_direction="ascent",allow_degenerate=False)
    mesh=trimesh.Trimesh(vertices=vertices+np.asarray(lo),faces=faces,process=False)
    if mesh.volume<0:mesh.invert()
    if not mesh.is_watertight or not mesh.is_winding_consistent or not math.isfinite(mesh.volume) or mesh.volume<=0:
        raise ValueError("invalid extracted mesh")
    return mesh,{"sample_counts":counts,"spacing_mm":spacing,"bounds_mm":[lo,hi],"method":"uniform_grid_marching_cubes","scope":"sampled surface; not exact CAD"}
