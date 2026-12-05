"""Verified GLB triangle mesh to Rhino 3DM in millimetres. Not BRep exchange."""
import hashlib,io,json
from pathlib import Path
def export_glb_3dm(source,target):
    import rhino3dm as r
    import trimesh
    p=Path(source);out=Path(target)
    if out.exists():raise FileExistsError(out)
    report=p.with_suffix(".json")
    if p.stat().st_size>100_000_000 or report.stat().st_size>1_000_000:raise ValueError("size limit")
    data=json.loads(report.read_text(encoding="utf-8"));raw=p.read_bytes()
    a=data["artifacts"][p.name]
    if data["status"]!="PASS" or data["glb_units"]!="m" or a["size_bytes"]!=len(raw) or a["sha256"]!=hashlib.sha256(raw).hexdigest():raise ValueError("unverified source")
    mesh=trimesh.load(io.BytesIO(raw),file_type="glb",force="mesh")
    if not mesh.is_watertight or len(mesh.faces)>400000:raise ValueError("invalid mesh")
    m=r.Mesh()
    for x,y,z in mesh.vertices*1000:m.Vertices.Add(float(x),float(y),float(z))
    for a,b,c in mesh.faces:m.Faces.AddFace(int(a),int(b),int(c))
    m.Normals.ComputeNormals();m.Compact()
    doc=r.File3dm();doc.Settings.ModelUnitSystem=r.UnitSystem.Millimeters
    attr=r.ObjectAttributes();attr.Name=p.stem+" (mesh)"
    doc.Objects.AddMesh(m,attr)
    if not doc.Write(str(out),8):raise ValueError("3DM write failed")
    check=r.File3dm.Read(str(out))
    if check is None or check.Settings.ModelUnitSystem!=r.UnitSystem.Millimeters or len(check.Objects)!=1:raise ValueError("3DM roundtrip failed")
    restored=check.Objects[0].Geometry
    if len(restored.Vertices)!=len(mesh.vertices) or len(restored.Faces)!=len(mesh.faces):raise ValueError("topology count mismatch")
    return {"status":"PASS","representation":"triangle mesh, not BRep","units":"mm","vertices":len(mesh.vertices),"faces":len(mesh.faces),"sha256":hashlib.sha256(out.read_bytes()).hexdigest()}
