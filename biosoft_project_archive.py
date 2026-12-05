"""Portable workspace inputs only; no implicit results, secrets, or executable content."""
import hashlib,json,zipfile,math
from pathlib import Path
from biosoft_workspace import validate
LIMIT=20_000_000

def export_project(data,target):
    data=validate(data)
    source=Path(data["outline"]);graph=Path(data["graph"])
    ext=source.suffix.lower()
    if ext not in (".json",".svg",".dxf") or graph.suffix.lower()!=".json":raise ValueError("unsupported input extension")
    entries={}
    for path,name in ((source,"outline"+ext),(graph,"graph.json")):
        if not path.is_file() or path.stat().st_size>LIMIT:raise ValueError("missing or oversized input")
        entries[name]=path.read_bytes()
    portable={"version":1,"outline":"outline"+ext,"graph":"graph.json","output":"outputs","scale":data["scale"],"thickness":data["thickness"]}
    entries["workspace.json"]=json.dumps(portable,indent=2,allow_nan=False).encode()
    manifest={"format":"biosoft-project-archive-1","files":{k:hashlib.sha256(v).hexdigest() for k,v in entries.items()}}
    entries["manifest.json"]=json.dumps(manifest,indent=2).encode()
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for k,v in entries.items():z.writestr(k,v)

def restore_project(archive,target):
    target=Path(target).resolve()
    with zipfile.ZipFile(archive) as z:
        items=z.infolist()
        names=[i.filename for i in items]
        if len(names)!=4 or len(set(names))!=4 or any(i.is_dir() or i.file_size>LIMIT for i in items):raise ValueError("invalid archive entries")
        if not {"manifest.json","workspace.json","graph.json"}<=set(names):raise ValueError("missing archive members")
        meta=json.loads(z.read("manifest.json"))
        data=validate(json.loads(z.read("workspace.json")))
        name=data["outline"]
        if name not in ("outline.json","outline.svg","outline.dxf") or data["graph"]!="graph.json" or data["output"]!="outputs":raise ValueError("invalid portable paths")
        if set(names)!={name,"graph.json","workspace.json","manifest.json"}:raise ValueError("unexpected archive members")
        if meta.get("format")!="biosoft-project-archive-1" or set(meta["files"])!={name,"graph.json","workspace.json"}:raise ValueError("invalid manifest")
        payload={}
        for k,h in meta["files"].items():
            payload[k]=z.read(k)
            if hashlib.sha256(payload[k]).hexdigest()!=h:raise ValueError("archive hash mismatch")
    target.mkdir(parents=True,exist_ok=False)
    for k in (name,"graph.json"):(target/k).write_bytes(payload[k])
    from biosoft_workspace import save
    restored=dict(data,outline=str(target/name),graph=str(target/"graph.json"),output=str(target/"outputs"))
    return save(target/"project.biosoft",restored)
