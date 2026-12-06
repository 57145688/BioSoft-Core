"""Generate a soft-robot SOFA scene from a hollow BRep. Scene generation only."""
import argparse,json,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_softrobot import build_softrobot

def _vec(text):
    values=[float(x) for x in text.split(",") if x.strip()]
    if len(values)!=3:raise ValueError("three comma-separated values required")
    return values

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--outer",default="40,20,10")
    p.add_argument("--cavity",default="30,10,4")
    p.add_argument("--mesh-size",type=float,default=2.5)
    p.add_argument("--pressure-kpa",type=float,default=20)
    p.add_argument("--young-kpa",type=float,default=18.34)
    p.add_argument("--poisson",type=float,default=.45)
    p.add_argument("--duration",type=float,default=1.0)
    p.add_argument("--run",action="store_true")
    a=p.parse_args()
    try:
        report=build_softrobot(_vec(a.outer),_vec(a.cavity),a.output,a.mesh_size,a.pressure_kpa,a.young_kpa,a.poisson)
        if a.run:
            done=subprocess.run([sys.executable,str(a.output/"run_sofa.py")],cwd=a.output,capture_output=True,text=True,timeout=600)
            report.update(status="RUN_COMPLETED_REVIEW_REQUIRED" if done.returncode==0 else "EXECUTION_NOT_CONFIRMED",
                          runner_exit=done.returncode,runner_output=((done.stdout or "")+(done.stderr or ""))[-2000:])
            (a.output/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    except Exception as exc:
        print(json.dumps({"status":"ERROR","error":str(exc)},indent=2));return 1
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report["status"] in ("SCENE_GENERATED","RUN_COMPLETED_REVIEW_REQUIRED") else 1

if __name__=="__main__":sys.exit(main())
