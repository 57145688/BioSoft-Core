"""Independent CAE MCP service, using the same dedicated local design job store."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mcp.server.fastmcp import FastMCP
from biosoft_fea_jobs import FeaJobs
def make_server(store):
    server=FastMCP("BioSoft CAE Research Agent")
    @server.tool()
    def propose_fea(parent_job_id:str,body_node_id:str,settings:dict)->dict:
        """Propose small-displacement FE study of an existing completed design body."""
        return store.propose_fea(parent_job_id,body_node_id,settings)
    @server.tool()
    def inspect_fea(job_id:str)->dict:
        """Read the exact FE proposal before local approval."""
        return store.inspect(job_id)
    @server.tool()
    def execute_approved_fea(job_id:str)->dict:
        """Execute approved linear-elastic benchmark once; no pressure/contact."""
        return store.run_fea(job_id)
    @server.tool()
    def read_fea_result(job_id:str)->dict:
        """Return numerical report of a completed FE study."""
        return store.result_fea(job_id)
    return server
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--workspace",required=True,type=Path);a=p.parse_args()
    make_server(FeaJobs(a.workspace)).run(transport="stdio")
