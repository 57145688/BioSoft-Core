"""Generate an open-tray mold and separate flat cover for a planar casting coupon."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_outline import load_outline
from biosoft_fabrication import mold_candidates,channel_region
from biosoft_skeleton import skeleton
from biosoft_geometry import export_model

def main():
    p=argparse.ArgumentParser()
    p.add_argument("input",type=Path)
    p.add_argument("--scale-mm",type=float,required=True)
    p.add_argument("--thickness-mm",type=float,required=True)
    p.add_argument("--border-mm",type=float,default=5)
    p.add_argument("--floor-mm",type=float,default=3)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    outline=load_outline(a.input,a.scale_mm)
    tray,lid=mold_candidates(outline,a.thickness_mm,a.border_mm,a.floor_mm)
    reports={n:export_model(s,a.output,n) for n,s in (("tray",tray),("flat_cover",lid))}
    (a.output/"fabrication.json").write_text(json.dumps({"scope":"unvalidated planar casting coupon tools; not production ready","reports":reports},indent=2),encoding="utf-8")
    print("FABRICATION CANDIDATE GENERATED")
if __name__=="__main__":main()
