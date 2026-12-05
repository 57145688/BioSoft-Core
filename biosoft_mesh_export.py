"""Mesh-only export contract. No STEP or BRep claim."""
from pathlib import Path
import hashlib,json,math,re

def export_mesh(mesh,metadata,folder,name="surface"):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}",name):raise ValueError("invalid artifact name")
    if not mesh.is_watertight or not mesh.is_winding_consistent or not math.isfinite(mesh.volume) or mesh.volume<=0:raise ValueError("invalid mesh")
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    paths=[folder/(name+ext) for ext in (".stl",".glb",".json")]
    if any(p.exists() for p in paths):raise FileExistsError("existing mesh artifacts")
    mesh.export(str(paths[0]))
    scaled=mesh.copy();scaled.apply_scale(.001);scaled.export(str(paths[1]))
    artifacts={}
    for p in paths[:2]:
        data=p.read_bytes()
        if not data:raise ValueError("empty export")
        artifacts[p.name]={"size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    report={"status":"PASS","scope":"mesh geometry only; no BRep or manufacturing release","representation":"mesh","mesh_units":"mm","glb_units":"m","mesh_volume_mm3":float(mesh.volume),"vertices":len(mesh.vertices),"faces":len(mesh.faces),"watertight":True,"winding_consistent":True,"sampling":metadata,"artifacts":artifacts}
    paths[2].write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    return report
