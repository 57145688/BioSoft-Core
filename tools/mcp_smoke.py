"""End-to-end local stdio handshake and actual tool call."""
import asyncio,sys,json
from pathlib import Path
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    path=Path(__file__).resolve().with_name("biosoft_mcp.py")
    params=StdioServerParameters(command=sys.executable,args=[str(path)])
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            listing=await session.list_tools()
            assert {t.name for t in listing.tools}=={"check_design_graph","fit_coupon_material","solve_reference_coupon"}
            response=await session.call_tool("solve_reference_coupon",arguments={"length_mm":100,"area_mm2":100,"shear_pa":25000,"displacement_mm":100})
            assert not response.isError
            data=response.structuredContent or json.loads(response.content[0].text)
            assert abs(data["reaction_n"]-4.375)<1e-9
            print("MCP STDIO HANDSHAKE AND TOOL CALL PASS")
if __name__=="__main__":asyncio.run(asyncio.wait_for(main(),timeout=30))
