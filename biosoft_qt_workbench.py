"""Optional Rhino-inspired Qt/VTK workspace using upstream libraries.
Local result preview and task execution; not an exact CAD editing kernel.
"""
import os,sys,json,hashlib,io
from pathlib import Path
os.environ.setdefault("QT_API","pyside6")
from PySide6 import QtCore,QtWidgets
import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor

from biosoft_qt_commands import CommandMixin

class Workbench(QtWidgets.QMainWindow,CommandMixin):
    def __init__(self,title,base,tasks):
        super().__init__();self.base=Path(base).resolve();self.tasks=tasks;self.pending=[];self.current=None;self.mesh=None;self.source=None;self.original=None;self.auto_result=None;self.nonlinear_report=None
        self.setWindowTitle(title+" | Qt/VTK research preview");self.resize(1440,900)
        self.setStyleSheet("QMainWindow,QWidget{background:#f0f3f6;color:#243649} QToolBar{background:#dfe7ee;border:0;padding:5px} QMenuBar{background:#dfe7ee} QDockWidget::title{background:#d9e3eb;padding:7px} QPushButton,QComboBox,QDoubleSpinBox{background:white;border:1px solid #a4b5c3;padding:6px} QTreeWidget,QPlainTextEdit{background:white;border:1px solid #c9d3db} QStatusBar{background:#dfe7ee}")
        center=QtWidgets.QWidget();layout=QtWidgets.QVBoxLayout(center);layout.setContentsMargins(4,4,4,4)
        self.plot=QtInteractor(center,auto_update=False);layout.addWidget(self.plot.interactor);self.setCentralWidget(center)
        self.plot.set_background("#e7edf2");self.plot.add_axes();self.plot.enable_parallel_projection()
        toolbar=self.addToolBar("Model / View");toolbar.setMovable(False)
        for label,fn in (("Open result",self.open_result),("Run task",self.run),("Fit",self.fit),("Perspective",self.iso),("Top",self.top),("Front",self.front),("Right",self.right),("Four views",self.four_views),("Export 3DM",self.export_3dm)):
            toolbar.addAction(label,fn)
        toolbar.addSeparator()
        self.mode=QtWidgets.QComboBox();self.mode.addItems(["Surface","Mesh","Wireframe","Points","Displacement","Von Mises","Equivalent strain"]);self.mode.currentTextChanged.connect(self.render_mesh);toolbar.addWidget(self.mode)
        self.scale=QtWidgets.QDoubleSpinBox();self.scale.setRange(1,1000);self.scale.setValue(1);self.scale.setPrefix("Deform ×");self.scale.valueChanged.connect(self.render_mesh);toolbar.addWidget(self.scale)
        self.tree=QtWidgets.QTreeWidget();self.tree.setHeaderLabels(["Project / task"])
        groups={}
        for k,t in tasks.items():
            g=t["group"]
            if g not in groups:groups[g]=QtWidgets.QTreeWidgetItem(self.tree,[g])
            item=QtWidgets.QTreeWidgetItem(groups[g],[t["label"]]);item.setData(0,QtCore.Qt.ItemDataRole.UserRole,k)
        self.tree.expandAll();self.tree.currentItemChanged.connect(self.select)
        self.dock("Project browser",self.tree,QtCore.Qt.DockWidgetArea.LeftDockWidgetArea)
        self.props=QtWidgets.QPlainTextEdit();self.props.setReadOnly(True);self.props.setMaximumWidth(420)
        self.dock("Properties / result evidence",self.props,QtCore.Qt.DockWidgetArea.RightDockWidgetArea)
        self.log=QtWidgets.QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumBlockCount(3000);self.log.setMaximumHeight(155)
        self.dock("Calculation messages",self.log,QtCore.Qt.DockWidgetArea.BottomDockWidgetArea)
        self.proc=QtCore.QProcess(self);self.proc.setProcessChannelMode(QtCore.QProcess.ProcessChannelMode.MergedChannels);self.proc.readyReadStandardOutput.connect(self.read_log);self.proc.finished.connect(self.finished);self.proc.errorOccurred.connect(self.process_error)
        self.statusBar().showMessage("LOCAL | SI result data | Research only")
        for name,items in (("File",[("Open result",self.open_result),("Export Rhino 3DM mesh",self.export_3dm),("Exit",self.close)]),("View",[("Fit",self.fit),("Perspective",self.iso),("Top",self.top),("Front",self.front),("Right",self.right),("Four views",self.four_views)]),("Compute",[("Run selected task",self.run)]),("Design",[("Parametric node graph",self.open_graph)])):
            menu=self.menuBar().addMenu(name)
            for label,fn in items:menu.addAction(label,fn)
        self.install_commands()
    def dock(self,title,widget,area):
        d=QtWidgets.QDockWidget(title,self);d.setWidget(widget);self.addDockWidget(area,d)
    def select(self,item,previous=None):
        if item is None or self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning:return
        k=item.data(0,QtCore.Qt.ItemDataRole.UserRole)
        if k not in self.tasks:return
        self.current=k;t=self.tasks[k]
        self.props.setPlainText(t["label"]+"\n\n"+t["description"]+"\n\nOutput: "+t["output"])
    def open_result(self):
        folder=self.base/self.tasks[self.current]["output"] if self.current else self.base
        p,_=QtWidgets.QFileDialog.getOpenFileName(self,"Open local result",str(folder),"BioSoft results (*.glb *.vtk *.vtu)")
        if p:
            try:self.load_result(p)
            except Exception as e:QtWidgets.QMessageBox.warning(self,"Result",str(e))
    def load_result(self,path):
        p=Path(path).resolve(strict=True)
        if p.stat().st_size>100_000_000:raise ValueError("file size limit")
        if p.suffix.lower()==".glb":
            import trimesh
            raw=p.read_bytes();meta=json.loads(p.with_suffix(".json").read_text(encoding="utf-8"));a=meta["artifacts"][p.name]
            if meta["status"]!="PASS" or meta["glb_units"]!="m" or a["size_bytes"]!=len(raw) or a["sha256"]!=hashlib.sha256(raw).hexdigest():raise ValueError("geometry report mismatch")
            m=trimesh.load(io.BytesIO(raw),file_type="glb",force="mesh")
            mesh=pv.PolyData(np.asarray(m.vertices),np.column_stack((np.full(len(m.faces),3),m.faces)).ravel())
        elif p.suffix.lower() in (".vtk",".vtu"):
            meta=json.loads((p.parent/"fea_report.json").read_text(encoding="utf-8"))
            if meta["status"]!="PASS":raise ValueError("FEA report not passed")
            if p.suffix.lower()==".vtk" and meta.get("vtk_sha256") and hashlib.sha256(p.read_bytes()).hexdigest()!=meta["vtk_sha256"]:raise ValueError("FEA result checksum mismatch")
            mesh=pv.read(str(p))
            if not isinstance(mesh,pv.UnstructuredGrid) or not np.all(mesh.celltypes==10) or mesh.n_points!=meta["nodes"] or mesh.n_cells!=meta["tetrahedra"]:raise ValueError("FEA mesh/report mismatch")
            u=np.asarray(mesh.point_data["displacement_m"])
            if u.shape!=(mesh.n_points,3) or not np.all(np.isfinite(u)):raise ValueError("invalid displacement")
            mesh.point_data["Displacement (mm)"]=np.linalg.norm(u,axis=1)*1000
        else:raise ValueError("unsupported result")
        if not 1<=mesh.n_cells<=400000 or not np.all(np.isfinite(mesh.points)):raise ValueError("invalid result size")
        self.original=mesh;self.source=p
        self.props.setPlainText(p.name+"\n\n"+json.dumps(meta,indent=2,ensure_ascii=False))
        self.mode.blockSignals(True);self.mode.setCurrentText("Displacement" if "displacement_m" in mesh.point_data else "Surface");self.mode.blockSignals(False)
        self.render_mesh();self.iso();self.fit()
    def render_mesh(self,*args):
        if self.original is None:return
        cam=self.plot.camera_position
        self.plot.clear();self.plot.add_axes()
        m=self.original.copy();has_u="displacement_m" in m.point_data
        if has_u:m.points=m.points+np.asarray(m.point_data["displacement_m"])*self.scale.value()
        mode=self.mode.currentText()
        kw={"show_edges":mode=="Mesh","color":"#77a99d","smooth_shading":mode=="Surface","reset_camera":False}
        if mode=="Displacement" and has_u:kw.update(scalars="Displacement (mm)",cmap="turbo",show_scalar_bar=True)
        field={"Von Mises":"von_mises_pa","Equivalent strain":"equivalent_strain"}.get(mode)
        if field and field in m.cell_data:
            kw.update(scalars=field,cmap="viridis",show_scalar_bar=True,preference="cell")
        elif field:self.statusBar().showMessage("当前模型无该结果场")
        if mode in ("Wireframe","Points"):kw.update(style=mode.lower(),smooth_shading=False)
        self.plot.add_mesh(m,**kw);self.mesh=m
        self.plot.camera_position=cam
        self.plot.add_text(f"{self.source.name} | SI coordinates | deformation x{self.scale.value():g}" if has_u else f"{self.source.name} | mesh preview | m",position="upper_left",font_size=10,color="#243649")
        self.plot.render()
    def fit(self):self.plot.reset_camera();self.plot.render()
    def iso(self):self.plot.disable_parallel_projection();self.plot.view_isometric();self.plot.render()
    def top(self):self.plot.enable_parallel_projection();self.plot.view_xy();self.plot.render()
    def front(self):self.plot.enable_parallel_projection();self.plot.view_xz();self.plot.render()
    def right(self):self.plot.enable_parallel_projection();self.plot.view_yz();self.plot.render()
    def four_views(self):
        if self.mesh is None:
            QtWidgets.QMessageBox.information(self,"View","Open a local result first.");return
        if getattr(self,"four_window",None) is not None:
            self.four_window.close()
        self.four_window=FourViews(self,self.mesh,self.mode.currentText(),self.source.name)
        self.four_window.show()
    def export_3dm(self):
        if self.source is None or self.source.suffix.lower()!=".glb":QtWidgets.QMessageBox.information(self,"Export","Open a verified GLB first.");return
        p,_=QtWidgets.QFileDialog.getSaveFileName(self,"Export mesh",str(self.source.with_suffix(".3dm")),"Rhino mesh (*.3dm)")
        if p:
            try:
                from biosoft_rhino_exchange import export_glb_3dm
                self.log.appendPlainText(json.dumps(export_glb_3dm(self.source,p)))
            except Exception as e:QtWidgets.QMessageBox.warning(self,"Export",str(e))
    def open_graph(self):
        from biosoft_qt_graph import GraphDialog
        core=Path(__file__).resolve().parent
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,"Open design graph (cancel for demo)",str(self.base),"Design graph (*.json)")
        p=Path(path) if path else core/"examples/design_graph_demo.json"
        try:
            if p.stat().st_size>2_000_000:raise ValueError("graph size limit")
            self.show_graph(json.loads(p.read_text(encoding="utf-8")))
        except Exception as e:QtWidgets.QMessageBox.warning(self,"Graph",str(e))
    def show_graph(self,doc):
        from biosoft_qt_graph import GraphDialog
        self.graph_window=GraphDialog(self,doc,self.execute_graph)
        self.graph=self.graph_window.graph
        self.graph_window.show()
    def execute_graph(self,path):
        import datetime
        from biosoft_graph_document import validate_graph
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:
            QtWidgets.QMessageBox.information(self,"Compute","A calculation is already running.");return
        core=Path(__file__).resolve().parent
        p=Path(path).resolve(strict=True)
        validate_graph(json.loads(p.read_text(encoding="utf-8")))
        out=self.base/"outputs"/"graphs"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.log.clear();self.log.appendPlainText("Graph result: "+str(out))
        self.proc.setWorkingDirectory(str(core))
        self.proc.start(sys.executable,["-u",str(core/"tools/design_cli.py"),str(p),"--output",str(out)])
        self.statusBar().showMessage("Computing validated graph")
    def run(self):
        if self.current is None or self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        self.pending=list(self.tasks[self.current]["steps"]);self.log.clear();self.next_step()
    def next_step(self):
        if not self.pending:self.statusBar().showMessage("Task completed; open result for review");return
        a=self.pending.pop(0);p=(self.base/a[0]).resolve()
        if not p.is_relative_to(self.base) or not p.is_file():self.pending=[];self.log.appendPlainText("Missing script");return
        self.log.appendPlainText("=== "+p.name+" ===");self.proc.setWorkingDirectory(str(self.base));self.proc.start(sys.executable,["-u",str(p),*a[1:]]);self.statusBar().showMessage("Running "+p.name)
    def read_log(self):self.log.appendPlainText(bytes(self.proc.readAllStandardOutput()).decode("utf-8",errors="replace"))
    def finished(self,code,status):
        self.read_log()
        if code or status!=QtCore.QProcess.ExitStatus.NormalExit:self.pending=[];self.auto_result=None;self.nonlinear_report=None;self.statusBar().showMessage("Task failed");return
        if self.nonlinear_report is not None:
            report=self.nonlinear_report;self.nonlinear_report=None
            try:self.show_nonlinear_results(report);self.statusBar().showMessage("非线性基准计算完成；已加载结果")
            except Exception as e:self.log.appendPlainText(str(e));self.statusBar().showMessage("基准报告加载失败")
            return
        if self.auto_result is not None:
            p=self.auto_result;self.auto_result=None
            try:self.load_result(p);self.statusBar().showMessage("Calculation and result load complete")
            except Exception as e:self.log.appendPlainText(str(e));self.statusBar().showMessage("Result load failed")
            return
        self.next_step()
    def process_error(self,error):self.pending=[];self.auto_result=None;self.nonlinear_report=None;self.log.appendPlainText(self.proc.errorString())
    def closeEvent(self,event):
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning:event.ignore();return
        if getattr(self,"four_window",None) is not None:self.four_window.close()
        if getattr(self,"nonlinear_window",None) is not None and self.nonlinear_window.isVisible():self.nonlinear_window.close()
        if getattr(self,"demold_window",None) is not None and self.demold_window.isVisible():self.demold_window.close()
        self.plot.close();super().closeEvent(event)

class FourViews(QtWidgets.QDialog):
    """Shared data snapshot; independent standard cameras using upstream subplots."""
    def __init__(self,parent,mesh,mode,name):
        super().__init__(parent);self.setWindowTitle("Four views | "+name);self.resize(1120,760)
        layout=QtWidgets.QVBoxLayout(self)
        self.plot=QtInteractor(self,shape=(2,2),auto_update=False)
        layout.addWidget(self.plot.interactor)
        self.mesh=mesh.copy()
        for index,(title,view) in enumerate((("Top","xy"),("Perspective","iso"),("Front","xz"),("Right","yz"))):
            self.plot.subplot(index//2,index%2)
            self.plot.set_background("#e7edf2")
            kw={"color":"#77a99d","show_edges":mode=="Mesh","show_scalar_bar":False}
            if mode=="Displacement" and "Displacement (mm)" in self.mesh.point_data:
                kw.update(scalars="Displacement (mm)",cmap="turbo",show_scalar_bar=index==1)
            self.plot.add_mesh(self.mesh,**kw)
            if view=="iso":self.plot.disable_parallel_projection();self.plot.view_isometric()
            else:
                self.plot.enable_parallel_projection();getattr(self.plot,"view_"+view)()
            self.plot.add_text(title,position="upper_left",font_size=12,color="#243649")
            self.plot.add_axes();self.plot.reset_camera()
        self.plot.render()
        layout.addWidget(QtWidgets.QLabel("Read-only snapshot | independent cameras | same model and displayed deformation scale"))
    def closeEvent(self,event):
        self.plot.close();super().closeEvent(event)

def launch(title,base,tasks):
    app=QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    win=Workbench(title,base,tasks);win.show();return app.exec()
