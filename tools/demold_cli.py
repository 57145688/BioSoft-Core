import argparse,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_demold import screen_verified
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stl");p.add_argument("--output",required=True);p.add_argument("--axis",choices=list("xyz"),default="x");p.add_argument("--plane-mm",type=float,default=0);p.add_argument("--pitch-mm",type=float,default=1);a=p.parse_args()
    r=screen_verified(a.stl,a.output,a.axis,a.plane_mm,a.pitch_mm)
    print("DEMOLD SCREEN COMPLETE",json.dumps({k:v for k,v in r.items() if k!="blocked_samples"}))
