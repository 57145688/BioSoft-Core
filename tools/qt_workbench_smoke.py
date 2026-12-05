"""Real Qt/VTK render, model exchange, and upstream node canvas smoke."""
import sys,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from PySide6 import QtCore,QtWidgets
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
    win=Workbench("BioSoft Professional",data,{})
    win.show();app.processEvents()
    win.load_result(data/"box.glb");app.processEvents();win.plot.screenshot(str(out/"geometry.png"))
    assert win.mesh.n_cells>0
    win.load_result(data/"coupon.vtk");app.processEvents();win.plot.screenshot(str(out/"displacement.png"))
    assert "Displacement (mm)" in win.mesh.point_data
    exchange=win.convert_current_mesh();app.processEvents()
    assert exchange["status"]=="PASS" and win.source.suffix==".vtu"
    assert win.mesh.n_points==125 and win.mesh.n_cells==384
    from biosoft_qt_upstream import catalog,NurbsDialog
    assert len(catalog())==10 and sum(bool(r["command"]) for r in catalog())==3
    assert {"NurbsCurve","MeshExchange","SfePyBenchmark","Upstreams","AIResults","Source_sfepy","Source_softrobots","Source_febio"}<=set(win.actions)
    dialog=NurbsDialog(win);dialog.show();app.processEvents()
    assert dialog.result and len(dialog.result["points"])==101
    import math
    assert max(abs(math.hypot(x,y)-30) for x,y,z in dialog.result["points"])<1e-8
    dialog.grab().save(str(out/"nurbs_curve_workbench.png"));dialog.accept();app.processEvents()
    print("UPSTREAM WORKFLOW NURBS / VTK VTU / TEN CATALOG ENTRIES PASS")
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
    assert len(win.menuBar().actions())==15
    assert {"Box","Sphere","Graph","SectionZ","FourViews"}<=set(win.actions)
    win.command.setText("Wireframe");win.dispatch_command();assert win.mode.currentText()=="Wireframe"
    win.command.setText("Shaded");win.dispatch_command();assert win.mode.currentText()=="Surface"
    win.four_views();app.processEvents()
    assert win.four_window.plot.shape==(2,2)
    win.four_window.plot.screenshot(str(out/"four_views.png"))
    win.four_window.close();win.four_window=None;app.processEvents()
    print("FOUR VIEW SNAPSHOT PASS")
    win.create_primitive("box",[10,20,30])
    deadline=time.monotonic()+90
    while win.proc.state()!=QtCore.QProcess.ProcessState.NotRunning and time.monotonic()<deadline:
        app.processEvents();time.sleep(.05)
    app.processEvents()
    assert win.source.name=="box.glb",win.log.toPlainText()
    result=json.loads(win.source.with_suffix(".json").read_text())
    assert abs(result["brep_volume_mm3"]-6000)<1e-6
    assert all(abs(a-b)<1e-4 for a,b in zip(sorted(win.model_statistics()["size_mm"]),[10,20,30]))
    from biosoft_cad_edit import edit
    src=win.source.with_suffix(".step")
    translated=edit("move",src,data/"translated",[5,0,0])
    assert abs(translated["brep_volume_mm3"]-6000)<1e-6
    for op,volume in (("union",9000),("difference",3000),("intersection",3000)):
        result=edit(op,src,data/op,other=data/"translated/move.step")
        assert abs(result["brep_volume_mm3"]-volume)<1e-5
    rotated=edit("rotate",src,data/"rotated",[0,0,90])
    assert abs(rotated["brep_volume_mm3"]-6000)<1e-6
    print("STEP MOVE ROTATE BOOLEAN PASS")
    from biosoft_demold import screen_verified
    from build123d import Pos
    export_model(Box(10,4,10)+Pos(4,0,0)*Box(2,10,10),data,"shoulder")
    screen=screen_verified(data/"shoulder.stl",data/"demold_screen",pitch_mm=.5)
    assert screen["status"]=="SCREEN_HOLD"
    assert "DemoldResults" in win.actions
    win.show_demold_results(data/"demold_screen/demold_report.json");app.processEvents()
    assert win.demold_window.report["blocked_rays"]>0
    win.demold_window.grab().save(str(out/"demold_workbench.png"));win.demold_window.close();app.processEvents()
    print("MOLD SCREEN GUI PASS",screen["blocked_rays"])
    assert "StepFEA" in win.actions
    win.launch_step_fea(src,3,100000,.3,.05)
    deadline=time.monotonic()+90
    while (win.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or win.auto_result is not None) and time.monotonic()<deadline:
        app.processEvents();time.sleep(.05)
    app.processEvents()
    assert win.source.name=="displacement.vtk",win.log.toPlainText()
    fea=json.loads((win.source.parent/"fea_report.json").read_text())
    assert fea["status"]=="PASS" and fea["tetrahedra"]>0
    win.grab().save(str(out/"step_fea_workbench.png"))
    print("MENU STEP FEA AND AUTO RESULT PASS",fea["nodes"],fea["tetrahedra"])
    assert "von_mises_pa" in win.mesh.cell_data
    win.mode.setCurrentText("Von Mises");app.processEvents()
    win.grab().save(str(out/"stress_workbench.png"))
    converted=win.convert_current_mesh();assert "von_mises_pa" in converted["cell_fields"]
    assert "von_mises_pa" in win.mesh.cell_data
    win.load_result(src.with_suffix(".glb"));app.processEvents()
    win.launch_step_fea(src,3,100000,0,.05,"z","z")
    deadline=time.monotonic()+90
    while (win.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or win.auto_result is not None) and time.monotonic()<deadline:
        app.processEvents();time.sleep(.05)
    app.processEvents()
    assert win.source.name=="displacement.vtk",win.log.toPlainText()
    axial=json.loads((win.source.parent/"fea_report.json").read_text())
    import numpy as np
    expected=100000*.05/30
    assert axial["fixed_axis"]=="z" and axial["displacement_axis"]=="z"
    assert abs(axial["tip_reaction_n"]-expected*200e-6)<1e-8
    assert np.allclose(win.mesh.cell_data["von_mises_pa"],expected,rtol=1e-7,atol=1e-5)
    assert abs(axial["root_reaction_n"]+axial["tip_reaction_n"])<1e-8
    print("AXIAL ANALYTIC STRESS AND GLOBAL REACTION PASS",expected,axial["tip_reaction_n"])
    win.load_result(src.with_suffix(".glb"));app.processEvents()
    win.grab().save(str(out/"rhino_style_workbench.png"))
    tools_menu=win.workflow_menus["工具"]
    flow=win.workflow_menu
    assert len(flow.actions())==7
    tools_menu.popup(win.mapToGlobal(QtCore.QPoint(480,35)));app.processEvents()
    win.grab().save(str(out/"workflow_menu.png"));tools_menu.hide()
    print("COMMAND MENU AND BREP PRIMITIVE PASS",len(win.actions))
    win.close()
    print("QT VTK / NODE CANVAS / RHINO MESH ROUNDTRIP PASS",json.dumps(report))
if __name__=="__main__":main()
