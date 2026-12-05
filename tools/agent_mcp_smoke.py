"""Real stdio client, local approval boundary and CAD computation."""
import asyncio,json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from biosoft_agent_jobs import JobStore
async def main():
    with tempfile.TemporaryDirectory() as d:
        store=JobStore(d)
        params=StdioServerParameters(command=sys.executable,args=[str(ROOT/"tools/biosoft_agent_mcp.py"),"--workspace",d])
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                names={t.name for t in (await session.list_tools()).tools}
                assert len(names)==7 and "approve_local" not in names
                async def call(name,args,error=False):
                    r=await session.call_tool(name,arguments=args)
                    assert bool(r.isError)==error,str(r)
                    if not error:return r.structuredContent or json.loads(r.content[0].text)
                doc=json.loads((ROOT/"examples/design_graph_demo.json").read_text())
                original=await call("propose_design",{"graph":doc})
                changed=await call("propose_parameter_change",{"job_id":original["id"],"node_id":"body","parameters":{"thickness_mm":6}})
                assert original["id"]!=changed["id"]
                await call("execute_approved",{"job_id":changed["id"]},error=True)
                try:store.approve_local(changed["id"],original["sha256"])
                except ValueError:pass
                else:raise AssertionError("wrong hash accepted")
                store.approve_local(changed["id"],changed["sha256"]) # operator simulation, not MCP
                result=await call("execute_approved",{"job_id":changed["id"]})
                assert abs(result["geometry"]["body"]["body"]["volume_mm3"]-10200)<1e-6
                await call("execute_approved",{"job_id":changed["id"]},error=True)
                await call("execute_approved",{"job_id":original["id"]},error=True)
                assert (await call("read_geometry_result",{"job_id":changed["id"]}))==result
                print("AGENT MCP APPROVAL / REVISION / CAD RESULT / REPLAY GUARD PASS",result["geometry"]["body"])
if __name__=="__main__":asyncio.run(asyncio.wait_for(main(),timeout=180))
