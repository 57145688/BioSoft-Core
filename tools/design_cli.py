"""Execute a trusted local JSON design graph and export results to a new directory."""
import argparse,json,sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_design_graph import evaluate
from biosoft_operations import OPERATIONS

def main():
    p=argparse.ArgumentParser()
    p.add_argument("project",type=Path)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--export-region-brep",action="store_true",help="also export verified analytic region BReps")
    a=p.parse_args()
    if a.project.stat().st_size>2_000_000:raise ValueError("project too large")
    nodes=json.loads(a.project.read_text(encoding="utf-8"))["nodes"]
    if not 1<=len(nodes)<=100:raise ValueError("node count out of bounds")
    for n in nodes:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}",n["id"]):raise ValueError("unsafe node id")
    if len({n["id"].lower() for n in nodes})!=len(nodes):raise ValueError("case-insensitive ID collision")
    values,hashes=evaluate(nodes,OPERATIONS)
    a.output.mkdir(parents=True,exist_ok=False)
    reports={}
    for n in nodes:
        k=n["id"];value=values[k];folder=a.output/k;folder.mkdir()
        if n["op"]=="laminate_regions" and a.export_region_brep:
            from biosoft_composite_regions import export_partition
            value=export_partition(value,folder)
        if n["op"]=="outline":
            value={"points":list(value.exterior.coords),"area_mm2":value.area}
        if n["op"]=="tet_visual":
            from biosoft_fe_postprocess import export_fields
            value=export_fields(value,folder)
        if n["op"]=="implicit_mesh":
            from biosoft_mesh_export import export_mesh
            mesh,meta=value
            value=export_mesh(mesh,meta,folder,"surface")
        if n["op"] in ("body","mold"):
            from biosoft_geometry import export_model
            parts=[("body",value)] if n["op"]=="body" else list(zip(("tray","cover"),value))
            value={name:export_model(shape,folder,name) for name,shape in parts}
        if n["op"] in ("brep_source","brep_offset","brep_extrude"):
            from biosoft_geometry import export_model
            value=export_model(value,folder,n["op"])
        if n["op"]=="brep_boundary":
            value={"kind":"planar_face","area_mm2":float(value.area),"planar":bool(value.is_planar)}
        (folder/"result.json").write_text(json.dumps(value,indent=2,allow_nan=False),encoding="utf-8")
        reports[k]={"operation":n["op"],"fingerprint":hashes[k],"result":str(Path(k)/"result.json")}
    (a.output/"manifest.json").write_text(json.dumps({"status":"generated","scope":"research geometry and data only","nodes":reports},indent=2),encoding="utf-8")
    print("DESIGN GRAPH GENERATED")
if __name__=="__main__":main()
