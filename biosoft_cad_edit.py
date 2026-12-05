"""Non-destructive exact STEP editing; verified BioSoft source reports required."""
import argparse,hashlib,json,math
from pathlib import Path
def load_verified(path):
    from build123d import import_step
    p=Path(path).resolve(strict=True)
    if p.suffix.lower()!=".step" or p.stat().st_size>100_000_000:raise ValueError("expected bounded STEP source")
    rp=p.with_suffix(".json")
    if rp.stat().st_size>1_000_000:raise ValueError("report too large")
    report=json.loads(rp.read_text(encoding="utf-8"));a=report["artifacts"][p.name];raw=p.read_bytes()
    if report["status"]!="PASS" or report["cad_units"]!="mm" or a["size_bytes"]!=len(raw) or a["sha256"]!=hashlib.sha256(raw).hexdigest():raise ValueError("source verification failed")
    shape=import_step(str(p))
    if not math.isclose(float(shape.volume),report["brep_volume_mm3"],rel_tol=1e-6):raise ValueError("STEP volume mismatch")
    return shape
def edit(op,source,output,values=(),other=None):
    from build123d import Pos,Rot
    from biosoft_geometry import export_model
    a=load_verified(source)
    if op in ("move","rotate"):
        if len(values)!=3 or not all(math.isfinite(v) and abs(v)<=1000 for v in values):raise ValueError("invalid transformation")
        b=(Pos(*values) if op=="move" else Rot(*values))*a
        if not math.isclose(float(a.volume),float(b.volume),rel_tol=1e-7):raise ValueError("rigid transform changed volume")
    elif op in ("union","difference","intersection"):
        if other is None:raise ValueError("second STEP required")
        other_shape=load_verified(other)
        if op=="union":b=a+other_shape
        elif op=="difference":b=a-other_shape
        else:b=a&other_shape
        if b is None or not hasattr(b,"volume") or b.volume<=0:raise ValueError("empty or unsupported Boolean result")
    else:raise ValueError("unknown operation")
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    report=export_model(b,out,op)
    print("CAD EDIT",json.dumps(report))
    return report
def main():
    p=argparse.ArgumentParser();p.add_argument("op",choices=["move","rotate","union","difference","intersection"]);p.add_argument("source");p.add_argument("--output",required=True);p.add_argument("--values",nargs=3,type=float);p.add_argument("--other");a=p.parse_args();edit(a.op,a.source,a.output,a.values or (),a.other)
if __name__=="__main__":main()
