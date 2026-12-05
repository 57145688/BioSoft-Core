"""Local export inventory; only report-verified GLB pairs, no upload."""
import hashlib,json
from pathlib import Path

def inventory(folder):
    root=Path(folder).resolve(strict=True)
    if not root.is_dir():raise ValueError("result directory required")
    records=[];routes={};total=0
    candidates=list(root.glob("*.glb"))+list(root.glob("*/*.glb"))
    if len(candidates)>64:raise ValueError("too many candidate models")
    for f in sorted(candidates):
        report=f.with_suffix(".json")
        if not report.is_file() or not f.is_file():continue
        if not f.resolve().is_relative_to(root) or not report.resolve().is_relative_to(root):continue
        if f.stat().st_size>100_000_000 or report.stat().st_size>1_000_000:continue
        try:
            data=json.loads(report.read_text(encoding="utf-8"))
            a=data["artifacts"][f.name]
            if data["status"]!="PASS" or data["glb_units"]!="m":continue
            if total+f.stat().st_size>256_000_000:raise RuntimeError('result snapshot size limit exceeded')
            raw=f.read_bytes()
            if raw[:4]!=b"glTF" or len(raw)!=a["size_bytes"] or hashlib.sha256(raw).hexdigest()!=a["sha256"]:continue
        except (OSError,ValueError,KeyError,TypeError):continue
        total+=len(raw)
        key=f"R{len(records)+1:03d}"; model=f"/models/{key}.glb"; meta=f"/models/{key}.json"
        records.append({"id":key,"name":f.relative_to(root).as_posix(),"parts":[{"url":model,"color":"#75b5a0"}],"report":meta})
        routes[model]=(raw,"model/gltf-binary")
        routes[meta]=(json.dumps(data,ensure_ascii=False).encode(),"application/json")
    if not records:raise ValueError("no report-verified GLB models")
    return records,routes
