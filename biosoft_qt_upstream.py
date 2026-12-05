"""Workflow menu adapters for reused upstream packages.
Research-only source snapshots are never executed by this module.
"""
import datetime,json,math,itertools
from pathlib import Path
from importlib.metadata import version,PackageNotFoundError
from PySide6 import QtCore,QtGui,QtWidgets
CORE=Path(__file__).resolve().parent

CATALOG={
    "geomdl":("曲线","NURBS-Python","geomdl","数值曲线求值、控制点参数及采样；非精确 BRep 编辑","NurbsCurve"),
    "meshio":("网格","meshio","meshio","四面体网格及位移场 VTK/VTU 交换","MeshExchange"),
    "freecad-mcp":("实体","FreeCAD MCP",None,"外部 CAD 适配；源码研究，未连接服务",None),
    "cadpilot":("编辑","CADPilot",None,"特征和会话管理；源码研究",None),
    "rhinomcp":("工具","RhinoMCP",None,"Rhino 外部接口；需商业软件及单独适配",None),
    "rhino-gh-mcp":("工具","Rhino-GH-MCP",None,"Grasshopper 外部接口；需独立适配",None),
    "sfepy":("求解","SfePy","sfepy","已验证官方超弹性圆柱扭转基准；独立环境，专业适配尚未放行","SfePyBenchmark"),
    "sofa":("求解","SOFA",None,"非线性动力学；源码研究，未连接求解器",None),
    "softrobots":("求解","SoftRobots",None,"柔性驱动仿真；需 SOFA 插件及验证",None),
    "febio":("求解","FEBio",None,"生物力学求解；需运行与许可审查",None),
}

def catalog():
    lock=json.loads((CORE/"research/upstreams.lock.json").read_text(encoding="utf-8"))
    rows=[]
    for r in lock["repositories"]:
        if r["name"] not in CATALOG:continue
        menu,title,package,description,command=CATALOG[r["name"]]
        installed=None
        if package:
            try:installed=version(package)
            except PackageNotFoundError:pass
        rows.append(dict(r,menu=menu,title=title,description=description,command=command,installed=installed))
    return rows

def default_curve():
    return {"points":[[30,0,0],[30,30,0],[0,30,0]],"weights":[1,math.sqrt(.5),1],"degree":2,"knots":[0,0,0,1,1,1],"count":101}

class NurbsDialog(QtWidgets.QDialog):
    """Editable JSON parameters, upstream numeric evaluator and actual VTK preview."""
    def __init__(self,parent):
        super().__init__(parent);self.setWindowTitle("NURBS-Python | 参数化曲线");self.resize(1050,650)
        from pyvistaqt import QtInteractor
        layout=QtWidgets.QVBoxLayout(self)
        layout.addWidget(QtWidgets.QLabel("控制点单位 mm；权重、阶次、节点向量。仅采样曲线，不是精确 BRep 或曲面。"))
        split=QtWidgets.QSplitter();layout.addWidget(split,1)
        self.editor=QtWidgets.QPlainTextEdit();self.editor.setPlainText(json.dumps(default_curve(),indent=2));split.addWidget(self.editor)
        self.plot=QtInteractor(self,auto_update=False);split.addWidget(self.plot.interactor);split.setSizes([380,650])
        row=QtWidgets.QHBoxLayout();layout.addLayout(row)
        self.status=QtWidgets.QLabel("");row.addWidget(self.status,1)
        for label,fn in (("重新计算",self.recalculate),("导出采样 JSON",self.save),("关闭",self.accept)):
            b=QtWidgets.QPushButton(label);b.clicked.connect(fn);row.addWidget(b)
        self.result=None
        self.recalculate()
        self.finished.connect(lambda _:self.plot.close())
    def recalculate(self):
        try:
            import numpy as np
            import pyvista as pv
            from biosoft_exchange import sample_nurbs
            raw=self.editor.toPlainText()
            if len(raw)>100000:raise ValueError("曲线参数过大")
            params=json.loads(raw)
            result=sample_nurbs(**params)
            points=np.asarray(result["points"])
            controls=np.asarray(params["points"])
            self.plot.clear();self.plot.set_background("#e7edf2")
            self.plot.add_mesh(pv.lines_from_points(points),color="#167e92",line_width=4)
            self.plot.add_mesh(pv.lines_from_points(controls),color="#83909e",line_width=1)
            self.plot.add_points(controls,color="#b47f42",point_size=12,render_points_as_spheres=True)
            self.plot.add_axes();self.plot.view_xy();self.plot.reset_camera();self.plot.render()
            self.result=dict(result,parameters=params)
            self.status.setText(f"计算完成：{len(points)} 个采样点")
            return self.result
        except Exception as e:
            self.result=None;self.status.setText("计算失败："+str(e)[:150]);return None
    def save(self):
        if self.result is None:return
        path,_=QtWidgets.QFileDialog.getSaveFileName(self,"Export sampled curve","","JSON (*.json)")
        if path:
            try:
                with Path(path).open("x",encoding="utf-8") as f:json.dump(self.result,f,ensure_ascii=False,indent=2,allow_nan=False)
            except Exception as e:QtWidgets.QMessageBox.warning(self,"导出",str(e))

class UpstreamMixin:
    def demold_results(self):
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,"选择分型筛查报告",str(self.base/"examples/BR-002/outputs/demold"),"Demold report (demold_report.json)")
        if path:
            try:self.show_demold_results(path)
            except Exception as e:QtWidgets.QMessageBox.warning(self,"制造筛查",str(e))
    def show_demold_results(self,path):
        from biosoft_qt_demold import DemoldDialog
        if getattr(self,"demold_window",None) is not None and self.demold_window.isVisible():self.demold_window.close()
        self.demold_window=DemoldDialog(self,path);self.demold_window.show()
    def step_fea(self):
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        if self.source is None or self.source.suffix.lower()!=".glb":
            QtWidgets.QMessageBox.information(self,"STEP FEA","请先打开具有配套 STEP 与几何报告的 GLB 模型。");return
        source=self.source.with_suffix(".step")
        if not source.is_file():QtWidgets.QMessageBox.warning(self,"STEP FEA","缺少配套 STEP");return
        dialog=QtWidgets.QDialog(self);dialog.setWindowTitle("STEP 小位移有限元基准")
        layout=QtWidgets.QFormLayout(dialog)
        label=QtWidgets.QLabel("固定所选轴的最小坐标端面，对最大坐标端面施加指定方向位移；合成均质线弹性材料，不是气压或人体接触模拟。")
        label.setWordWrap(True);layout.addRow(label)
        fixed=QtWidgets.QComboBox();fixed.addItems(["x","y","z"]);fixed.setCurrentText("z");layout.addRow("固定端面法向轴",fixed)
        axis=QtWidgets.QComboBox();axis.addItems(["x","y","z"]);layout.addRow("指定位移方向",axis)
        fields=[]
        for title,lo,hi,value,dec in (("网格尺寸 mm",.8,6,3,2),("杨氏模量 Pa",1000,1e9,100000,0),("泊松比",0,.45,.3,3),("指定正向位移 mm",.001,.1,.05,3)):
            w=QtWidgets.QDoubleSpinBox();w.setDecimals(dec);w.setRange(lo,hi);w.setValue(value);layout.addRow(title,w);fields.append(w)
        buttons=QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok|QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addRow(buttons)
        if dialog.exec()==QtWidgets.QDialog.DialogCode.Accepted:self.launch_step_fea(source,*[w.value() for w in fields],fixed.currentText(),axis.currentText())
    def launch_step_fea(self,source,size,young,poisson,displacement,fixed_axis="z",displacement_axis="x"):
        import sys
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        target=self.base/"outputs"/"step_fea"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.auto_result=target/"displacement.vtk"
        self.log.clear();self.log.appendPlainText("STEP FEA: "+str(source))
        self.proc.setWorkingDirectory(str(CORE))
        self.proc.start(sys.executable,["-u",str(CORE/"tools/step_fea_cli.py"),str(source),"--output",str(target),"--size-mm",str(size),"--young-pa",str(young),"--poisson",str(poisson),"--displacement-mm",str(displacement),"--fixed-axis",fixed_axis,"--displacement-axis",displacement_axis])
        self.statusBar().showMessage("STEP 有限元计算中")
    def sfepy_benchmark(self):
        """Run only the verified upstream example from a separately provisioned environment."""
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        import os
        env=CORE/".venv-sfepy"
        python=env/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        if not python.is_file():
            QtWidgets.QMessageBox.information(self,"SfePy","请先在独立 .venv-sfepy 环境安装并验收 SfePy 2026.3。\n参考 docs/UPSTREAM_WORKFLOW_MENU.md；不改动主 Qt 环境。")
            return
        target=self.base/"outputs"/"solver_benchmarks"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        target.mkdir(parents=True,exist_ok=False)
        self.auto_result=None
        self.nonlinear_report=target/"sfepy-benchmark/report.json"
        self.log.clear()
        self.log.appendPlainText("SfePy 官方超弹性基准；成果目录："+str(target))
        self.proc.setWorkingDirectory(str(target))
        self.proc.start(str(python),["-u",str(CORE/"tools/sfepy_benchmark.py")])
        self.statusBar().showMessage("SfePy benchmark running — not professional model simulation")
    def open_nonlinear_results(self):
        from biosoft_qt_nonlinear import NonlinearDialog
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,"选择 SfePy 基准报告",str(self.base/"outputs/solver_benchmarks"),"Benchmark report (report.json)")
        if path:
            try:self.show_nonlinear_results(path)
            except Exception as e:QtWidgets.QMessageBox.warning(self,"SfePy",str(e))
    def show_nonlinear_results(self,path):
        from biosoft_qt_nonlinear import NonlinearDialog
        if getattr(self,"nonlinear_window",None) is not None and self.nonlinear_window.isVisible():self.nonlinear_window.close()
        self.nonlinear_window=NonlinearDialog(self,path)
        self.nonlinear_window.show()
    def nurbs_curve(self):
        try:
            d=NurbsDialog(self);d.exec()
        except Exception as e:QtWidgets.QMessageBox.warning(self,"NURBS-Python",str(e))
    def convert_current_mesh(self):
        """Convert a selected, already validated local FE result to a separate VTU result."""
        from biosoft_exchange import convert_tetra_vtu
        if self.source is None or self.source.suffix.lower()!=".vtk" or self.original is None or "displacement_m" not in self.original.point_data:raise ValueError("请先打开经过报告校验的 VTK 有限元结果")
        source=self.source
        meta=json.loads((source.parent/"fea_report.json").read_text(encoding="utf-8"))
        if meta["status"]!="PASS" or meta["nodes"]!=self.original.n_points or meta["tetrahedra"]!=self.original.n_cells:raise ValueError("FEA report mismatch")
        out=self.base/"outputs"/"mesh_exchange"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        out.mkdir(parents=True,exist_ok=False)
        report=convert_tetra_vtu(source,out/"converted.vtu")
        (out/"fea_report.json").write_text(json.dumps(meta,indent=2,allow_nan=False),encoding="utf-8")
        (out/"exchange_report.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
        self.load_result(out/"converted.vtu")
        return report
    def mesh_exchange(self):
        try:
            report=self.convert_current_mesh();self.log.appendPlainText("meshio: "+json.dumps(report));self.statusBar().showMessage("VTK → VTU 校验通过；已显示转换结果")
        except Exception as e:QtWidgets.QMessageBox.warning(self,"meshio",str(e))
    def upstream_detail(self,name):
        r=next(r for r in catalog() if r["name"]==name)
        dialog=QtWidgets.QDialog(self);dialog.setWindowTitle(r["title"]+" | 开源集成状态");dialog.resize(640,320)
        layout=QtWidgets.QVBoxLayout(dialog)
        status="已接通本地命令；运行时仍需依赖" if r["command"] else "源码已锁定；本软件未放行直接调用"
        label=QtWidgets.QLabel(f'{r["title"]}\n\n{r["description"]}\n\n{status}\n\n源码提交：{r["commit"]}\n本机包版本：{r["installed"] or "未检测 / 不适用"}')
        label.setWordWrap(True);label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse);layout.addWidget(label,1)
        button=QtWidgets.QPushButton("查看锁定的上游源码")
        button.clicked.connect(lambda:QtGui.QDesktopServices.openUrl(QtCore.QUrl("https://github.com/"+r["repository"]+"/tree/"+r["commit"])))
        layout.addWidget(button)
        if r["command"]:
            b=QtWidgets.QPushButton("调用已接入功能");b.clicked.connect(lambda:(dialog.accept(),self.actions[r["command"]].trigger()));layout.addWidget(b)
        close=QtWidgets.QPushButton("关闭");close.clicked.connect(dialog.accept);layout.addWidget(close);dialog.exec()
    def upstream_catalog(self):
        dialog=QtWidgets.QDialog(self);dialog.setWindowTitle("开源组件 / 工程流程");dialog.resize(1060,520)
        layout=QtWidgets.QVBoxLayout(dialog)
        layout.addWidget(QtWidgets.QLabel("已接入工具可调用；研究候选仅查看版本及上游资料。双击组件查看详细状态。"))
        table=QtWidgets.QTreeWidget();table.setHeaderLabels(["工程菜单","组件","调用状态","本机包版本","锁定源码"]);layout.addWidget(table)
        for r in catalog():
            item=QtWidgets.QTreeWidgetItem([r["menu"],r["title"],"已接入" if r["command"] else "研究 / HOLD",r["installed"] or "—",r["commit"][:12]])
            item.setData(0,QtCore.Qt.ItemDataRole.UserRole,r["name"]);table.addTopLevelItem(item)
        for i in range(5):table.resizeColumnToContents(i)
        table.itemDoubleClicked.connect(lambda item,col:self.upstream_detail(item.data(0,QtCore.Qt.ItemDataRole.UserRole)))
        close=QtWidgets.QPushButton("关闭");close.clicked.connect(dialog.accept);layout.addWidget(close);dialog.exec()
    def approved_results(self):
        from biosoft_agent_jobs import JobStore
        store=JobStore(self.base/"agent_jobs")
        key,ok=QtWidgets.QInputDialog.getText(self,"AI计算成果","输入已完成的提案ID")
        if not ok:return
        try:
            job=store.directory(key);store.read(job/"completed.json")
            root=(job/"result").resolve(strict=True)
            if not root.is_relative_to(job.resolve()):raise ValueError("invalid result directory")
            paths=[p for p in itertools.islice(root.rglob("*"),5000) if p.is_file() and p.suffix.lower() in (".glb",".vtk",".vtu") and p.resolve().is_relative_to(root)][:200]
            if not paths:raise ValueError("没有可显示成果")
            names=[str(p.relative_to(root)) for p in paths]
            name,ok=QtWidgets.QInputDialog.getItem(self,"AI计算成果","选择模型或有限元结果",names,0,False)
            if ok:self.load_result(root/name)
        except Exception as e:QtWidgets.QMessageBox.warning(self,"AI计算成果",str(e))
