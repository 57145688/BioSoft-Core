"""Optional local stdio MCP tools; computation only, no file or hardware access."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mcp.server.fastmcp import FastMCP
from biosoft_graph_document import validate_graph
from biosoft_coupon_solver import solve_displacement_coupon
from biosoft_materials import fit_neo_hookean

server=FastMCP("BioSoft-Core Research")
@server.tool()
def check_design_graph(graph:dict)->dict:
    """Check inline graph structure and typed inputs; does not execute CAD."""
    validate_graph(graph)
    return {"valid":True,"node_count":len(graph["nodes"]),"scope":"structural checks only"}
@server.tool()
def fit_coupon_material(samples:list[tuple[float,float]])->dict:
    """Fit nominal stress (Pa) vs stretch, homogeneous coupon reference."""
    if len(samples)>10000:raise ValueError("too many samples")
    return fit_neo_hookean(samples)
@server.tool()
def solve_reference_coupon(length_mm:float,area_mm2:float,shear_pa:float,displacement_mm:float)->dict:
    """Analytical synthetic coupon benchmark, not an FEA or human contact prediction."""
    return solve_displacement_coupon(length_mm,area_mm2,shear_pa,displacement_mm)
if __name__=="__main__":server.run(transport="stdio")
