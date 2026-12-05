"""Sampled rigid planar split demolding screen, using upstream trimesh ray queries.
No elastic release, tooling clearance, draft angle or manufacturing qualification.
"""
import hashlib,json,math
from pathlib import Path

def screen(mesh,axis="x",plane_mm=0.,pitch_mm=1.):
    import numpy as np
    from trimesh.ray.ray_triangle import RayMeshIntersector
    if axis not in "xyz" or len(axis)!=1 or not math.isfinite(plane_mm) or not math.isfinite(pitch_mm) or not .25<=pitch_mm<=5:raise ValueError("invalid sampling")
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0 or len(mesh.faces)>400000:raise ValueError("verified closed positive mesh required")
    d="xyz".index(axis);uv=[i for i in range(3) if i!=d];lo,hi=mesh.bounds
    if not lo[d]<plane_mm<hi[d]:raise ValueError("split plane outside model")
    coords=[np.arange(lo[i]+.5*pitch_mm,hi[i],pitch_mm) for i in uv]
    if not all(len(c) for c in coords) or len(coords[0])*len(coords[1])>40000:raise ValueError("sample count outside limits")
    grid=np.stack(np.meshgrid(*coords,indexing="ij"),axis=-1).reshape(-1,2)
    origins=np.zeros((len(grid),3));origins[:,d]=lo[d]-1;origins[:,uv]=grid
    direction=np.zeros_like(origins);direction[:,d]=1
    ray=RayMeshIntersector(mesh)
    hit=ambiguous=blocked=0;points=[];positive=negative=0;tol=1e-5
    for offset in range(0,len(grid),128):
        xyz,ids,_=ray.intersects_location(origins[offset:offset+128],direction[offset:offset+128],multiple_hits=True)
        # Sort each ray and count alternating intervals of occupied part material.
        for j in np.unique(ids):
            vals=np.sort(xyz[ids==j,d])
            if len(vals)%2 or len(vals)==0 or np.any(np.diff(vals)<tol):ambiguous+=1;continue
            hit+=1
            intervals=list(zip(vals[::2],vals[1::2]))
            plus=[(max(a,plane_mm),b) for a,b in intervals if b>plane_mm+tol]
            minus=[(a,min(b,plane_mm)) for a,b in intervals if a<plane_mm-tol]
            badp=bool(plus) and (plus[0][0]>plane_mm+tol or len(plus)>1)
            badm=bool(minus) and (minus[-1][1]<plane_mm-tol or len(minus)>1)
            if badp or badm:
                blocked+=1;positive+=int(badp);negative+=int(badm)
                points.append({"uv_mm":grid[offset+int(j)].tolist(),"positive_blocked":badp,"negative_blocked":badm})
    if not hit:raise ValueError("no nonambiguous occupied samples")
    return {"status":"SCREEN_HOLD" if blocked or ambiguous else "NO_SAMPLED_OBSTRUCTION","scope":"rigid planar split sampled mesh screening only; no proof of demoldability or manufacturing release","axis":axis,"plane_mm":plane_mm,"pitch_mm":pitch_mm,"rays":len(grid),"occupied_rays":hit,"ambiguous_rays":ambiguous,"blocked_rays":blocked,"blocked_positive":positive,"blocked_negative":negative,"blocked_fraction":blocked/hit,"projected_axes":["xyz"[i] for i in uv],"blocked_samples":points}

def screen_verified(stl,output,axis="x",plane_mm=0.,pitch_mm=1.):
    import trimesh
    p=Path(stl).resolve(strict=True);report=p.with_suffix(".json")
    if p.suffix.lower()!=".stl" or p.stat().st_size>100_000_000 or report.stat().st_size>1_000_000:raise ValueError("bounded verified STL required")
    data=json.loads(report.read_text());entry=data["artifacts"][p.name];sha=hashlib.sha256(p.read_bytes()).hexdigest()
    if data["status"]!="PASS" or data["cad_units"]!="mm" or entry["sha256"]!=sha or entry["size_bytes"]!=p.stat().st_size:raise ValueError("source verification failed")
    result=screen(trimesh.load(str(p),force="mesh"),axis,plane_mm,pitch_mm)
    result["source_sha256"]=sha
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    (out/"demold_report.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    return result
