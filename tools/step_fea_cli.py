"""Allowlisted verified STEP small-displacement benchmark entry point."""
import argparse,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_cad_edit import load_verified
from biosoft_cad_fea import solve_step
def main():
    p=argparse.ArgumentParser()
    p.add_argument("step",type=Path);p.add_argument("--output",required=True,type=Path)
    p.add_argument("--size-mm",type=float,default=3);p.add_argument("--young-pa",type=float,default=100000)
    p.add_argument("--poisson",type=float,default=.3);p.add_argument("--displacement-mm",type=float,default=.05)
    p.add_argument("--fixed-axis",choices=list("xyz"),default="z");p.add_argument("--displacement-axis",choices=list("xyz"),default="x")
    a=p.parse_args()
    if not all(math.isfinite(v) for v in (a.size_mm,a.young_pa,a.poisson,a.displacement_mm,a.fixed_axis,a.displacement_axis)) or not 1000<=a.young_pa<=1e9:raise ValueError("invalid synthetic material")
    shape=load_verified(a.step)
    if len(shape.solids())!=1:raise ValueError("single solid required")
    bb=shape.bounding_box()
    if min(bb.size.X,bb.size.Y,bb.size.Z)<1 or max(bb.size.X,bb.size.Y,bb.size.Z)>300:raise ValueError("benchmark geometry outside size envelope")
    if a.displacement_mm/getattr(bb.size,a.fixed_axis.upper())>.01:raise ValueError("small displacement only")
    solve_step(a.step,a.output,a.size_mm,a.young_pa,a.poisson,a.displacement_mm)
if __name__=="__main__":main()
