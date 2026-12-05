import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_outline import load_outline,extrude_outline
from biosoft_skeleton import skeleton
from biosoft_geometry import export_model

def main():
    p=argparse.ArgumentParser()
    p.add_argument("input",type=Path)
    p.add_argument("--scale-mm",type=float,required=True)
    p.add_argument("--thickness-mm",type=float,default=5)
    p.add_argument("--pitch-mm",type=float,default=.5)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    poly=load_outline(a.input,a.scale_mm)
    graph=skeleton(poly,a.pitch_mm)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"skeleton.json").write_text(json.dumps(graph,indent=2),encoding="utf-8")
    export_model(extrude_outline(poly,a.thickness_mm),a.output,"outline")
    print("OUTLINE CANDIDATE GENERATED")
if __name__=="__main__":main()
