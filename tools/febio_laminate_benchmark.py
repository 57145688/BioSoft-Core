"""Generate candidate FEBio laminate input; optional native execution, no fallback."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from biosoft_composite_regions import laminate
from biosoft_laminate_mesh import laminate_mesh
from biosoft_laminate_febio import laminate_problem,build_laminate_deck,review_laminate_log

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--febio",type=Path)
    a=parser.parse_args()
    exe=a.febio.resolve(strict=True) if a.febio else None
    if exe and (not exe.is_file() or exe.suffix.lower() in (".bat",".cmd",".ps1")):
        raise ValueError("native executable required")
    p=laminate_problem(laminate_mesh(laminate(60,20,4,2)))
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    def write(name,data):
        (out/name).write_text(json.dumps(data,indent=2,allow_nan=False),encoding="utf-8")
    write("problem.json",p)
    (out/"benchmark.feb").write_text(build_laminate_deck(p),encoding="utf-8")
    status={"status":"DECK_GENERATED","external_solver_verified":False,
            "stress_record_included":True,
            "scope":"synthetic laminate; displacement and element stress review require native execution"}
    if exe:
        status["status"]="EXECUTION_NOT_CONFIRMED"
        try:
            with exe.open("rb") as f:status["executable_sha256"]=hashlib.file_digest(f,"sha256").hexdigest()
            with (out/"console.log").open("wb") as log:
                proc=subprocess.run([str(exe),"-i","benchmark.feb","-o","benchmark.log","-p","benchmark.xplt"],
                    cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=180,check=False)
            status["returncode"]=proc.returncode
            if proc.returncode==0 and all((out/n).is_file() and (out/n).stat().st_size>0 for n in ("benchmark.log","benchmark.xplt")):
                path=out/"benchmark.log"
                if path.stat().st_size>20_000_000:raise ValueError("log exceeds review limit")
                review=review_laminate_log(p,path.read_text(encoding="utf-8",errors="replace"),require_stress=True)
                write("result_review.json",review)
                d=review["comparison"]["status"];s=review["stress_review"]["comparison"]["status"]
                status["status"]=("DISPLACEMENT_STRESS_MATCH_REVIEW_REQUIRED" if d=="PASS" and s=="PASS"
                                  else "STRESS_MISMATCH" if d=="PASS" else "DISPLACEMENT_MISMATCH")
        except (OSError,subprocess.TimeoutExpired) as e:
            status["error"]=str(e)
        except ValueError as e:
            status.update(status="REVIEW_NOT_CONFIRMED",error=str(e))
    status["artifacts"]={}
    for f in sorted(out.iterdir()):
        if f.is_file():
            with f.open("rb") as stream: digest=hashlib.file_digest(stream,"sha256").hexdigest()
            status["artifacts"][f.name]={"sha256":digest,"size_bytes":f.stat().st_size}
    write("status.json",status)
    print(json.dumps(status,indent=2,allow_nan=False))
    return int(status["status"] in ("EXECUTION_NOT_CONFIRMED","REVIEW_NOT_CONFIRMED","DISPLACEMENT_MISMATCH","STRESS_MISMATCH"))
if __name__=="__main__":sys.exit(main())
