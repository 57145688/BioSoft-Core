"""Generate FEBio input and optionally run a trusted local FEBio 4 executable."""
import argparse,json,sys,subprocess,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_tet_mesh import box_mesh
from biosoft_fe_problem import traction_problem
from biosoft_febio import build_deck
from biosoft_tet_solver import solve_traction
from biosoft_febio_results import review_log

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--febio",type=Path,help="explicit trusted local executable")
    a=p.parse_args()
    exe=a.febio.resolve(strict=True) if a.febio else None
    if exe and (not exe.is_file() or exe.suffix.lower() in (".bat",".cmd",".ps1")):raise ValueError("native executable required")
    material={"id":"linear_coupon","revision":"1","model":"linear_elastic","parameters":{"young_pa":1e6,"poisson":.3,"density_kg_m3":1000},"source":"synthetic benchmark","qualification":"research_only"}
    problem=traction_problem(box_mesh([100,20,10],[2,2,1]),material,1000)
    deck=build_deck(problem)
    reference=solve_traction(problem["mesh"],material,1000)
    out=a.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    (out/"benchmark.feb").write_text(deck,encoding="utf-8")
    (out/"problem.json").write_text(json.dumps(problem,indent=2,allow_nan=False),encoding="utf-8")
    (out/"internal_reference.json").write_text(json.dumps(reference,indent=2,allow_nan=False),encoding="utf-8")
    status={"status":"DECK_GENERATED","external_solver_verified":False,"scope":"candidate FEBio input and internal small-strain reference"}
    if exe:
        try:
            with (out/"console.log").open("w",encoding="utf-8") as log:
                result=subprocess.run([str(exe),"-i","benchmark.feb","-o","benchmark.log","-p","benchmark.xplt"],cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=180,check=False)
            status["returncode"]=result.returncode
            required=["benchmark.log","benchmark.xplt"]
            files_ok=all((out/f).is_file() and (out/f).stat().st_size>0 for f in required)
            status["status"]="EXECUTION_NOT_CONFIRMED"
            if result.returncode==0 and files_ok:
                log_path=out/"benchmark.log"
                if log_path.stat().st_size>20_000_000:raise ValueError("log exceeds review limit")
                review=review_log(problem,log_path.read_text(encoding="utf-8",errors="replace"))
                (out/"displacement_review.json").write_text(json.dumps(review,indent=2,allow_nan=False),encoding="utf-8")
                status["status"]="DISPLACEMENT_MATCH_REVIEW_REQUIRED" if review["comparison"]["status"]=="PASS" else "DISPLACEMENT_MISMATCH"
        except (OSError,subprocess.TimeoutExpired,ValueError) as exc:
            status.update(status="EXECUTION_NOT_CONFIRMED",error=str(exc))
    status["artifacts"]={f.name:{"size_bytes":f.stat().st_size,"sha256":hashlib.file_digest(f.open("rb"),"sha256").hexdigest()} for f in out.iterdir() if f.is_file() and f.name in ("benchmark.feb","problem.json","internal_reference.json","console.log","benchmark.log","benchmark.xplt","displacement_review.json")}
    (out/"status.json").write_text(json.dumps(status,indent=2),encoding="utf-8")
    print(json.dumps(status,indent=2))
    return 1 if status["status"] in ("EXECUTION_NOT_CONFIRMED","DISPLACEMENT_MISMATCH") else 0

if __name__=="__main__":sys.exit(main())
