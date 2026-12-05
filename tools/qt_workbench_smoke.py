"""Real Qt/VTK render, model exchange, and upstream node canvas smoke."""
import sys,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from PySide6 import QtWidgets
from biosoft_qt_workbench import Workbench
from biosoft_rhino_exchange import export_glb_3dm
from biosoft_geometry import export_model
from build123d import Box
from biosoft_fea import solve_layers
def main():
    out=ROOT/"qt-artifacts";out.mkdir(exist_ok=True)
    data=out/"demo";data.mkdir(exist_ok=True)
    export_model(Box(20,20,20),data,"box")
    solve_layers([{"thickness_mm":10,"young_pa":100000}],divisions=4,output=data)
    report=export_glb_3dm(data/"box.glb",out/"box.3dm")
    assert report["status"]=="PASS"
    app=QtWidgets.QApplication([])
    win=Workbench("BioSoft Professional",ROOT,{})
    win.show();app.processEvents()
    win.load_result(data/"box.glb");app.processEvents();win.plot.screenshot(str(out/"geometry.png"))
    assert win.mesh.n_cells>0
    win.load_result(data/"coupon.vtk");app.processEvents();win.plot.screenshot(str(out/"displacement.png"))
    assert "Displacement (mm)" in win.mesh.point_data
    from biosoft_qt_graph import to_document
    doc=json.loads((ROOT/"examples/design_graph_demo.json").read_text(encoding="utf-8"))
    win.show_graph(doc);app.processEvents()
    assert len(win.graph.all_nodes())==5
    changed=to_document(win.graph)
    assert {n["id"]:n.get("inputs",{}) for n in changed["nodes"]}=={n["id"]:n.get("inputs",{}) for n in doc["nodes"]}
    node=next(n for n in win.graph.all_nodes() if n.name()=="body")
    node.set_property("parameters_json",json.dumps({"thickness_mm":6}))
    edited=to_document(win.graph)
    assert next(n for n in edited["nodes"] if n["id"]=="body")["parameters"]["thickness_mm"]==6
    file=data/"edited_graph.json";file.write_text(json.dumps(edited),encoding="utf-8")
    win.graph_window.grab().save(str(out/"node_graph.png"))
    win.graph_window.close();app.processEvents()
    subprocess.run([sys.executable,str(ROOT/"tools/design_cli.py"),str(file),"--output",str(data/"graph_output")],cwd=ROOT,check=True,timeout=120)
    body=json.loads((data/"graph_output/body/body.json").read_text())
    assert abs(body["brep_volume_mm3"]-10200)<1e-5
    win.load_result(data/"graph_output/body/body.glb");app.processEvents()
    win.grab().save(str(out/"graph_generated_geometry.png"))
    print("NODE GRAPH EDIT TO CAD PASS",body["brep_volume_mm3"])
    win.grab().save(str(out/"workbench.png"))
    win.close()
    print("QT VTK / NODE CANVAS / RHINO MESH ROUNDTRIP PASS",json.dumps(report))
if __name__=="__main__":main()
