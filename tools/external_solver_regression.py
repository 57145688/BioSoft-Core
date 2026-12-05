"""Run both actual external solvers locally; never substitute an internal solve."""
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def locate_febio(explicit):
    if explicit:
        p=Path(explicit).resolve(strict=True)
        if not p.is_file():raise ValueError("FEBio executable must be a file")
        return p
    for name in ("febio4","febio4.exe"):
        p=shutil.which(name)
        if p:return Path(p).resolve()
    return None

def sofa_env(root):
    env=os.environ.copy()
    if root:
        root=Path(root).resolve(strict=True)
        site=root/"plugins/SofaPython3/lib/python3/site-packages"
        if not site.is_dir():raise ValueError("SofaPython3 site-packages missing: "+str(site))
        env["SOFA_ROOT"]=str(root)
        env["PYTHONPATH"]=str(site)+os.pathsep+env.get("PYTHONPATH","")
        env["PATH"]=str(root/"bin")+os.pathsep+env.get("PATH","")
    return env

def run_case(name,cmd,env,out,timeout):
    folder=out/name
    log=out/(name+"_console.log")
    result={"status":"EXECUTION_NOT_CONFIRMED"}
    try:
        with log.open("wb") as f:
            p=subprocess.run(cmd,cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,check=False)
        result["returncode"]=p.returncode
        status=folder/"status.json"
        if status.is_file() and status.stat().st_size<2_000_000:
            result["solver_report"]=json.loads(status.read_text(encoding="utf-8"))
        if p.returncode==0 and result.get("solver_report",{}).get("status")=="DISPLACEMENT_MATCH_REVIEW_REQUIRED":
            result["status"]="DISPLACEMENT_MATCH_REVIEW_REQUIRED"
        elif result.get("solver_report",{}).get("status")=="DISPLACEMENT_MISMATCH":
            result["status"]="DISPLACEMENT_MISMATCH"
    except (OSError,ValueError,subprocess.TimeoutExpired) as e:result["error"]=str(e)
    result["artifacts"]={p.relative_to(out).as_posix():{"sha256":sha(p),"size_bytes":p.stat().st_size}
        for p in [log,*folder.glob("*")] if p.is_file()}
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--febio",help="trusted installed febio4 executable; defaults to PATH")
    p.add_argument("--sofa-root",help="official SOFA installation root")
    p.add_argument("--sofa-python",default=sys.executable,help="compatible Python interpreter")
    a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    try:head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):head=None
    report={"commit":head,"status":"HOLD","scope":"real small-strain external displacement benchmark only",
            "external_solver_verified":False,"cases":{}}
    try:
        febio=locate_febio(a.febio)
        if febio:
            report["cases"]["febio"]=run_case("febio",[sys.executable,str(ROOT/"tools/febio_benchmark.py"),"--output",str(out/"febio"),"--febio",str(febio)],os.environ.copy(),out,210)
            report["cases"]["febio"]["executable"]=str(febio)
            report["cases"]["febio"]["executable_sha256"]=sha(febio)
        else:report["cases"]["febio"]={"status":"BLOCKED","error":"install FEBio 4 or supply --febio"}
    except (OSError,ValueError) as e:report["cases"]["febio"]={"status":"BLOCKED","error":str(e)}
    try:
        env=sofa_env(a.sofa_root)
        report["cases"]["sofa"]=run_case("sofa",[a.sofa_python,str(ROOT/"tools/sofa_benchmark.py"),"--output",str(out/"sofa"),"--run"],env,out,180)
    except (OSError,ValueError) as e:report["cases"]["sofa"]={"status":"BLOCKED","error":str(e)}
    if all(c["status"]=="DISPLACEMENT_MATCH_REVIEW_REQUIRED" for c in report["cases"].values()):
        report["status"]="BOTH_DISPLACEMENT_MATCH_REVIEW_REQUIRED"
    (out/"external_solver_report.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report["status"]=="BOTH_DISPLACEMENT_MATCH_REVIEW_REQUIRED" else 1
if __name__=="__main__":sys.exit(main())
