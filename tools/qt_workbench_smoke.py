"""Real Qt/VTK render, model exchange, and upstream node canvas smoke."""
import sys,json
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
    win.open_graph();app.processEvents();assert len(win.graph.all_nodes())==2
    win.graph_window.close();app.processEvents()
    win.grab().save(str(out/"workbench.png"))
    win.close()
    print("QT VTK / NODE CANVAS / RHINO MESH ROUNDTRIP PASS",json.dumps(report))
if __name__=="__main__":main()
