"""Human/operator-only local approval. Never exposed as an MCP tool."""
import argparse,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_agent_jobs import JobStore,digest
p=argparse.ArgumentParser();p.add_argument("--workspace",required=True);p.add_argument("id");p.add_argument("--approve-sha");a=p.parse_args()
s=JobStore(a.workspace);doc=s.inspect(a.id)
print(json.dumps(doc,indent=2,ensure_ascii=False));print("SHA256:",digest(doc))
if a.approve_sha:
    if input("Type APPROVE to authorize this exact research candidate once: ")!="APPROVE":raise SystemExit("Not approved")
    print(s.approve_local(a.id,a.approve_sha))
