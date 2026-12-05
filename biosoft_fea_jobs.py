"""Approved FE analysis of a completed design job's verified body; no arbitrary paths."""
import math,uuid,sys,subprocess,hashlib
from pathlib import Path
from biosoft_agent_jobs import JobStore,digest
CORE=Path(__file__).resolve().parent

class FeaJobs(JobStore):
    def source(self,parent,node):
        doc=self.inspect(parent)
        p=self.directory(parent);self.read(p/"completed.json")
        if not isinstance(node,str) or not any(n["id"]==node and n["op"]=="body" for n in doc.get("graph",{}).get("nodes",[])):
            raise ValueError("expected a completed design body node")
        root=(p/"result").resolve(strict=True)
        if not root.is_relative_to(p.resolve()):raise ValueError("invalid result root")
        path=(root/node/"body.step").resolve(strict=True)
        if not path.is_relative_to(root) or path.stat().st_size>100_000_000:raise ValueError("invalid STEP")
        return path
    def propose_fea(self,parent,node,settings):
        spec={"size_mm":3.,"young_pa":100000.,"poisson":.3,"displacement_mm":.05,"fixed_axis":"z","displacement_axis":"x"}
        if not isinstance(settings,dict) or not set(settings)<=set(spec):raise ValueError("unsupported FE setting")
        spec.update(settings)
        for k,lo,hi in (("size_mm",.8,6),("young_pa",1000,1e9),("poisson",0,.45),("displacement_mm",.001,.1)):
            v=spec[k]
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError("invalid "+k)
        if spec["fixed_axis"] not in ("x","y","z") or spec["displacement_axis"] not in ("x","y","z"):raise ValueError("invalid axis")
        source=self.source(parent,node)
        key=uuid.uuid4().hex;p=self.root/key;p.mkdir()
        doc={"version":1,"id":key,"kind":"STEP-FEA","parent":parent,"node":node,"source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"settings":spec}
        self.write(p/"proposal.json",doc)
        return {"id":key,"sha256":digest(doc),"state":"PROPOSED","scope":"linear elastic synthetic small-displacement study only"}
    def run_fea(self,key):
        p=self.directory(key);doc=self.inspect(key)
        if doc.get("kind")!="STEP-FEA":raise ValueError("wrong proposal type")
        approval=self.read(p/"approval.json")
        if approval["id"]!=key or approval["sha256"]!=digest(doc):raise ValueError("approval mismatch")
        source=self.source(doc["parent"],doc["node"])
        if hashlib.sha256(source.read_bytes()).hexdigest()!=doc["source_sha256"]:raise ValueError("source changed")
        self.write(p/"started.json",{"id":key,"sha256":digest(doc)})
        args=[sys.executable,str(CORE/"tools/step_fea_cli.py"),str(source),"--output",str(p/"result")]
        for k,v in doc["settings"].items():args.extend(["--"+k.replace("_","-"),str(v)])
        try:
            r=subprocess.run(args,cwd=CORE,capture_output=True,text=True,timeout=180)
            if r.returncode:raise RuntimeError(r.stderr[-1500:])
            result=self.read(p/"result/fea_report.json")
            if result["status"]!="PASS" or result["step_sha256"]!=doc["source_sha256"]:raise ValueError("FE result mismatch")
            self.write(p/"completed.json",{"id":key,"state":"GENERATED"})
        except Exception:
            self.write(p/"failed.json",{"id":key,"state":"FAILED"});raise
        return self.result_fea(key)
    def result_fea(self,key):
        p=self.directory(key);self.read(p/"completed.json")
        if self.inspect(key).get("kind")!="STEP-FEA":raise ValueError("wrong proposal type")
        return self.read(p/"result/fea_report.json")
