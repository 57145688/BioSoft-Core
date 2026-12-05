"""Bounded proposal store for AI-assisted CAD. No arbitrary shell, paths or auto approval."""
import json,hashlib,uuid,subprocess,sys
from pathlib import Path
from biosoft_graph_document import validate_graph
CORE=Path(__file__).resolve().parent
def canonical(obj):
    data=json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    if len(data)>200000:raise ValueError("proposal too large")
    return data
def digest(obj):return hashlib.sha256(canonical(obj)).hexdigest()
class JobStore:
    def __init__(self,root):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
    def directory(self,key):
        if not isinstance(key,str) or len(key)!=32 or any(c not in "0123456789abcdef" for c in key):raise ValueError("invalid job id")
        p=self.root/key
        if p.is_symlink() or not p.is_dir():raise ValueError("unknown job")
        return p
    def read(self,p):
        if p.is_symlink() or p.stat().st_size>200000:raise ValueError("invalid job record")
        return json.loads(p.read_text(encoding="utf-8"))
    def write(self,p,data):
        with p.open("xb") as f:f.write(canonical(data))
    def propose(self,graph,parent=None):
        validate_graph(graph);canonical(graph)
        if len(graph["nodes"])>30:raise ValueError("AI node limit")
        if parent is not None:self.directory(parent)
        key=uuid.uuid4().hex;p=self.root/key;p.mkdir()
        doc={"version":1,"id":key,"parent":parent,"graph":graph}
        self.write(p/"proposal.json",doc)
        return {"id":key,"sha256":digest(doc),"state":"PROPOSED","scope":"research design candidate; local approval required"}
    def inspect(self,key):
        p=self.directory(key);doc=self.read(p/"proposal.json")
        if doc["id"]!=key:raise ValueError("proposal ID mismatch")
        return doc
    def revise(self,key,node,parameters):
        import copy
        doc=copy.deepcopy(self.inspect(key)["graph"])
        if not isinstance(parameters,dict):raise ValueError("parameters must be object")
        target=next(n for n in doc["nodes"] if n["id"]==node)
        target.setdefault("parameters",{}).update(parameters)
        return self.propose(doc,parent=key)
    def approve_local(self,key,expected):
        doc=self.inspect(key)
        if digest(doc)!=expected:raise ValueError("proposal hash mismatch")
        p=self.directory(key)
        self.write(p/"approval.json",{"id":key,"sha256":expected,"scope":"execute research candidate once"})
        return {"id":key,"state":"APPROVED"}
    def run(self,key):
        p=self.directory(key);doc=self.inspect(key);approval=self.read(p/"approval.json")
        if approval["id"]!=key or approval["sha256"]!=digest(doc):raise ValueError("approval does not match exact proposal")
        # Exclusive marker prevents duplicate or concurrent execution. Failed jobs require a new proposal.
        self.write(p/"started.json",{"id":key,"sha256":digest(doc)})
        self.write(p/"graph.json",doc["graph"])
        result=p/"result"
        try:
            completed=subprocess.run([sys.executable,str(CORE/"tools/design_cli.py"),str(p/"graph.json"),"--output",str(result)],cwd=CORE,capture_output=True,text=True,timeout=120)
            if completed.returncode:raise RuntimeError("design calculation failed: "+completed.stderr[-1500:])
            manifest=self.read(result/"manifest.json")
            if manifest["status"]!="generated":raise ValueError("result status invalid")
            self.write(p/"completed.json",{"id":key,"state":"GENERATED"})
        except Exception:
            self.write(p/"failed.json",{"id":key,"state":"FAILED"})
            raise
        return self.result(key)
    def result(self,key):
        p=self.directory(key)
        self.read(p/"completed.json")
        manifest=self.read(p/"result/manifest.json")
        # Only fixed manifest and expected per-node reports; no arbitrary path tool.
        nodes={}
        for n in self.inspect(key)["graph"]["nodes"]:
            k=n["id"]
            if n["op"] in ("body","mold"):
                data=self.read(p/"result"/k/"result.json")
                nodes[k]={name:{"volume_mm3":v["brep_volume_mm3"],"status":v["status"],"solid_count":v["solid_count"]} for name,v in data.items()}
        return {"id":key,"state":"GENERATED","manifest":manifest,"geometry":nodes,"scope":"not engineering or manufacturing release"}
