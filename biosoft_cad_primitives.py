"""Allowlisted parametric primitive generator; authoritative BRep exports."""
import argparse,math,json
from pathlib import Path
def generate(kind,values,output):
    from build123d import Box,Cylinder,Sphere,Cone
    from biosoft_geometry import export_model
    lengths={"box":3,"cylinder":2,"sphere":1,"cone":3}
    if kind not in lengths or len(values)!=lengths[kind] or not all(math.isfinite(v) and .01<=v<=1000 for v in values):raise ValueError("invalid primitive parameters")
    if kind=="cone" and values[0]==values[1]:raise ValueError("use cylinder for equal radii")
    shape={"box":Box,"cylinder":Cylinder,"sphere":Sphere,"cone":Cone}[kind](*values)
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    result=export_model(shape,out,kind)
    print("PRIMITIVE GEOMETRY",json.dumps(result))
    return result
def main():
    parser=argparse.ArgumentParser();parser.add_argument("kind",choices=["box","cylinder","sphere","cone"]);parser.add_argument("values",nargs="+",type=float);parser.add_argument("--output",required=True,type=Path);a=parser.parse_args();generate(a.kind,a.values,a.output)
if __name__=="__main__":main()
