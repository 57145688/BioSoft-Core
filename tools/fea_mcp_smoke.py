"""Generate a real CAD body, then use the independent CAE stdio MCP service."""
import asyncio,json,tempfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from biosoft_agent_jobs import JobStore
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    with tempfile.TemporaryDirectory() as d:
        store=JobStore(d)
        doc={"nodes":[{"id":"outline","op":"outline","parameters":{"points":[[0,0],[10,0],[10,20],[0,20]]}},{"id":"body","op":"body","inputs":{"outline":"outline"},"parameters":{"thickness_mm":30}}]}
        p=store.propose(doc);store.approve_local(p["id"],p["sha256"]);store.run(p["id"])
        params=StdioServerParameters(command=sys.executable,args=[str(ROOT/"tools/biosoft_fea_mcp.py"),"--workspace",d])
        async with stdio_client(params) as (read,write),ClientSession(read,write) as session:
            await session.initialize()
            assert {t.name for t in (await session.list_tools()).tools}=={"propose_fea","inspect_fea","execute_approved_fea","read_fea_result"}
            async def call(name,args,error=False):
                r=await session.call_tool(name,arguments=args)
                assert bool(r.isError)==error,str(r)
                if not error:return r.structuredContent or json.loads(r.content[0].text)
            args={"parent_job_id":p["id"],"body_node_id":"body","settings":{"poisson":0,"fixed_axis":"z","displacement_axis":"z"}}
            await call("propose_fea",dict(args,body_node_id="../outside"),True)
            q=await call("propose_fea",args)
            await call("execute_approved_fea",{"job_id":q["id"]},True)
            store.approve_local(q["id"],q["sha256"])
            r=await call("execute_approved_fea",{"job_id":q["id"]})
            assert abs(r["tip_reaction_n"]-1/30)<1e-8
            assert abs(r["max_von_mises_pa"]-100000*.05/30)<1e-5
            assert (await call("read_fea_result",{"job_id":q["id"]}))==r
            await call("execute_approved_fea",{"job_id":q["id"]},True)
            print("CAE MCP APPROVED CAD TO STRESS PASS",json.dumps(r))
if __name__=="__main__":asyncio.run(asyncio.wait_for(main(),timeout=240))
