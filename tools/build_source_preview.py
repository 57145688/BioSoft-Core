"""Create a reproducible source-only preview ZIP from explicitly allowed tracked files."""
import argparse,hashlib,json,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ROOT_ALLOWED={"README.md","LICENSE","LICENSE.md","Launch_BioSoft.cmd","Launch_BioSoft_Workbench.cmd","Setup_BioSoft.ps1","Setup_Viewer.ps1","Install_BioSoft_Shortcut.ps1","Uninstall_BioSoft_Shortcut.ps1","requirements-qa.txt","requirements-geometry.txt","requirements-outline.txt","requirements-mcp.txt"}
DIRS={"tools","viewer","examples","schema","tests","docs"}
EXT={".py",".html",".css",".js",".json",".md",".txt",".cmd",".ps1",".svg"}
def allowed(path):
    p=Path(path)
    if p.is_absolute() or ".." in p.parts or any(x.startswith(".") or x in ("node_modules","outputs","__pycache__") for x in p.parts):return False
    return (len(p.parts)==1 and (path in ROOT_ALLOWED or (path.startswith("biosoft_") and p.suffix==".py"))) or (p.parts[0] in DIRS and p.suffix.lower() in EXT)
WINDOWS_PREVIEW_REQUIRED={
    "Launch_BioSoft.cmd","Launch_BioSoft_Workbench.cmd","Setup_BioSoft.ps1",
    "Install_BioSoft_Shortcut.ps1","Uninstall_BioSoft_Shortcut.ps1",
    "requirements-qa.txt","requirements-geometry.txt","requirements-outline.txt",
    "tools/studio.py","tools/cad_workbench.py","tools/gui_smoke.py",
    "tools/workbench_smoke.py","tools/geometry_release_smoke.py","tools/verify_windows_preview.ps1",
    "examples/laminate_patch_demo.json","examples/design_graph_demo.json",
}


def require_preview_inputs(entries):
    missing=sorted(WINDOWS_PREVIEW_REQUIRED.difference(entries))
    if missing:
        raise ValueError("missing Windows source preview inputs: "+", ".join(missing))


def build(out):
    sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    tracked=subprocess.check_output(["git","ls-tree","-r","--name-only","-z",sha],cwd=ROOT).decode().split("\0")
    entries={}
    for path in sorted(x for x in tracked if x and allowed(x)):
        entries[path]=subprocess.check_output(["git","show",sha+":"+path],cwd=ROOT)
    require_preview_inputs(entries)
    manifest={"version":"1.0-rc-source","commit":sha,"scope":"source preview; not a standalone installer or engineering release","files":{p:hashlib.sha256(b).hexdigest() for p,b in entries.items()}}
    entries["SOURCE_MANIFEST.json"]=json.dumps(manifest,indent=2).encode()
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for p,b in entries.items():
            info=zipfile.ZipInfo("BioSoft-Source/"+p,date_time=(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,b)
    digest=hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix(out.suffix+".sha256").write_text(digest+"  "+out.name+"\n",encoding="utf-8")
    print("SOURCE PREVIEW BUILT",sha,len(entries),digest)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);build(p.parse_args().output)
