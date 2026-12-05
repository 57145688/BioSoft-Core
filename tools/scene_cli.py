"""Offline scene command replay using the same transaction engine as the desktop."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_scene import Scene

def replay(document,commands):
    scene=Scene(document=document) if document.get("schema")=="biosoft.scene/1" else Scene(graph=document)
    if not isinstance(commands,list) or len(commands)>1000:
        raise ValueError("expected at most 1000 commands")
    for i,command in enumerate(commands):
        try:
            if command=={"op":"calculate"}:scene.calculate()
            else:scene.apply(command)
        except Exception as exc:
            raise ValueError(f"command {i+1} failed: {exc}") from exc
    return {"document":scene.snapshot(),"stale":sorted(scene.stale),"selection":scene.selection,"results":scene.results()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("document",type=Path);p.add_argument("commands",type=Path);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    try:
        def read(path):
            if path.stat().st_size>2_000_000:raise ValueError("input too large")
            return json.loads(path.read_text(encoding="utf-8"))
        result=replay(read(a.document),read(a.commands))
        payload=json.dumps(result,indent=2,allow_nan=False)
        with a.output.open("x",encoding="utf-8") as f:f.write(payload+"\n")
    except Exception as exc:
        p.exit(1,f"ERROR: {exc}\n")

if __name__=="__main__":main()
