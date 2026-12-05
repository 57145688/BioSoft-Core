"""Separate local stdio agent service. Dedicated workspace explicitly configured by operator."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mcp.server.fastmcp import FastMCP
from biosoft_agent_jobs import JobStore
from biosoft_graph_document import SLOTS,DEFAULTS
from biosoft_exchange import sample_nurbs
def make_server(store):
    server=FastMCP("BioSoft Design Agent")
    @server.tool()
    def design_operations()->dict:
        """List allowed operations, typed input slots and example parameters."""
        return {"slots":SLOTS,"defaults":DEFAULTS}
    @server.tool()
    def propose_design(graph:dict)->dict:
        """Stage a new research candidate without executing geometry."""
        return store.propose(graph)
    @server.tool()
    def inspect_proposal(job_id:str)->dict:
        """Read exact staged graph in dedicated workspace."""
        return store.inspect(job_id)
    @server.tool()
    def propose_parameter_change(job_id:str,node_id:str,parameters:dict)->dict:
        """Create a new immutable candidate, never overwrite prior proposal."""
        return store.revise(job_id,node_id,parameters)
    @server.tool()
    def execute_approved(job_id:str)->dict:
        """Execute once only after local operator approved exact proposal hash."""
        return store.run(job_id)
    @server.tool()
    def read_geometry_result(job_id:str)->dict:
        """Read generated result manifest and geometry summaries only."""
        return store.result(job_id)
    @server.tool()
    def evaluate_nurbs(points:list[list[float]],weights:list[float],degree:int,knots:list[float],count:int=101)->dict:
        """Evaluate a bounded NURBS curve using geomdl; coordinates in mm."""
        return sample_nurbs(points,weights,degree,knots,count)
    return server
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--workspace",required=True,type=Path);a=p.parse_args()
    make_server(JobStore(a.workspace)).run(transport="stdio")
