"""Generate a SOFA scene and optionally run it in a trusted SofaPython3 environment."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_tet_mesh import box_mesh
from biosoft_fe_problem import traction_problem
from biosoft_sofa import build_scene,run_sofa
from biosoft_febio import compare_displacements

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--run",action="store_true")
    a=p.parse_args()
    mat={"id":"linear_coupon","revision":"1","model":"linear_elastic","parameters":{"young_pa":1e6,"poisson":.3,"density_kg_m3":1000},"source":"synthetic benchmark","qualification":"research_only"}
    problem=traction_problem(box_mesh([100,20,10],[2,2,1]),mat,1000)
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/"benchmark.scn").write_text(build_scene(problem),encoding="utf-8")
    (a.output/"problem.json").write_text(json.dumps(problem,indent=2),encoding="utf-8")
    result={"status":"SCENE_GENERATED","external_solver_verified":False}
    if a.run:
        try:
            v=run_sofa(problem)
            comparison=compare_displacements(problem,v)
            result.update(status="DISPLACEMENT_MATCH_REVIEW_REQUIRED" if comparison["status"]=="PASS" else "DISPLACEMENT_MISMATCH",comparison=comparison,displacements_mm=v)
        except Exception as exc:
            result.update(status="EXECUTION_NOT_CONFIRMED",error=str(exc))
    (a.output/"status.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps(result,indent=2,allow_nan=False))
    return int(result["status"] in ("EXECUTION_NOT_CONFIRMED","DISPLACEMENT_MISMATCH"))
if __name__=="__main__":sys.exit(main())
