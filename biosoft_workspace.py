"""Versioned local workspace descriptor; no execution or uploads on open."""
import json, math, os, tempfile
from pathlib import Path

FIELDS=("outline","graph","output","scale","thickness")
def validate(data):
    if not isinstance(data,dict) or data.get("version")!=1 or set(data)!=set(FIELDS)|{"version"}:
        raise ValueError("unsupported workspace format")
    for k in ("outline","graph","output"):
        if not isinstance(data[k],str) or not data[k].strip() or "\x00" in data[k]:
            raise ValueError("invalid path: "+k)
    for k in ("scale","thickness"):
        if isinstance(data[k],bool) or not isinstance(data[k],(int,float)) or not math.isfinite(data[k]) or data[k]<=0:
            raise ValueError("invalid dimension: "+k)
    return dict(data)

def load(path):
    p=Path(path)
    if p.stat().st_size>100000:
        raise ValueError("workspace too large")
    return validate(json.loads(p.read_text(encoding="utf-8")))

def save(path,data):
    data=validate(data)
    p=Path(path)
    p.parent.mkdir(parents=True,exist_ok=True)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=p.parent,delete=False) as f:
            temp=Path(f.name)
            json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp,p)
    finally:
        if temp is not None and temp.exists():temp.unlink()
    return p

def recent(path, previous, limit=10):
    p=str(Path(path).resolve())
    return [p]+[x for x in previous if isinstance(x,str) and os.path.normcase(x)!=os.path.normcase(p)][:limit-1]
