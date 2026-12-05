"""Rhino-inspired command registry, menus and toolbars for the real local workbench."""
import datetime,json,sys
from pathlib import Path
from PySide6 import QtCore,QtGui,QtWidgets

from biosoft_qt_upstream import UpstreamMixin, catalog

class CommandMixin(UpstreamMixin):
    def install_commands(self):
        self.actions={}
        # A single registry powers the menus, toolbars and command line.
        def add(key,label,fn,shortcut=None):
            a=QtGui.QAction(label,self);a.setObjectName(key);a.triggered.connect(lambda checked=False:fn())
            if shortcut:a.setShortcut(QtGui.QKeySequence(shortcut))
            self.actions[key]=a
        for key,label,fn,shortcut in (
            ("Open","打开计算成果",self.open_result,"Ctrl+O"),
            ("Reload","重新读取模型",self.reload_result,"Ctrl+R"),
            ("Clear","关闭当前模型",self.clear_result,None),
            ("Export3DM","导出 3DM 网格",self.export_3dm,None),
            ("ExportImage","导出视窗截图",self.save_view,None),
            ("Exit","退出",self.close,"Ctrl+Q"),
            ("CopyReport","复制属性报告",lambda:QtWidgets.QApplication.clipboard().setText(self.props.toPlainText()),"Ctrl+Shift+C"),
            ("Fit","缩放至模型",self.fit,"F"),
            ("Perspective","透视图",self.iso,None),
            ("Top","俯视图",self.top,None),("Front","正视图",self.front,None),("Right","右视图",self.right,None),
            ("FourViews","四视图",self.four_views,None),
            ("Shaded","着色",lambda:self.mode.setCurrentText("Surface"),None),
            ("Mesh","网格边线",lambda:self.mode.setCurrentText("Mesh"),None),
            ("Wireframe","线框",lambda:self.mode.setCurrentText("Wireframe"),None),
            ("Points","节点",lambda:self.mode.setCurrentText("Points"),None),
            ("Displacement","位移云图",lambda:self.mode.setCurrentText("Displacement"),None),
            ("VonMises","等效应力 (Pa)",lambda:self.mode.setCurrentText("Von Mises"),None),
            ("EquivalentStrain","等效应变",lambda:self.mode.setCurrentText("Equivalent strain"),None),
            ("Bounds","模型尺寸与统计",self.model_statistics,None),
            ("SectionX","X 向截面",lambda:self.section("x"),None),
            ("SectionY","Y 向截面",lambda:self.section("y"),None),
            ("SectionZ","Z 向截面",lambda:self.section("z"),None),
            ("ResetDeform","恢复真实位移比例",lambda:self.scale.setValue(1),None),
            ("Run","执行当前专业任务",self.run,"F5"),
            ("Graph","参数化节点设计",self.open_graph,None),
            ("Results","成果浏览器",self.browse_results,None),
            ("NurbsCurve","NURBS 曲线参数与预览",self.nurbs_curve,None),
            ("MeshExchange","VTK → VTU 网格转换",self.mesh_exchange,None),
            ("StepFEA","STEP 小位移有限元",self.step_fea,None),
            ("SfePyBenchmark","SfePy 非线性基准计算",self.sfepy_benchmark,None),
            ("SfePyResults","SfePy 多阶段结果回放",self.open_nonlinear_results,None),
            ("DemoldResults","分型与倒扣筛查结果",self.demold_results,None),
            ("Upstreams","开源组件与流程",self.upstream_catalog,None),
            ("AIResults","已批准的 AI 计算成果",self.approved_results,None),
            ("AIReview","AI提案审查与批准",self.review_ai_proposal,None),
            ("AIHelp","AI / MCP 本地连接说明",self.ai_help,None),
            ("Help","命令帮助",self.command_help,"F1"),
            ("About","关于",lambda:QtWidgets.QMessageBox.information(self,"BioSoft","Rhino-inspired research workbench | OCCT / Qt / VTK / NodeGraphQt. Not production qualified."),None),
        ):add(key,label,fn,shortcut)
        for key,label,kind,params in (
            ("Box","长方体","box",[("长 mm",20),("宽 mm",20),("高 mm",20)]),
            ("Cylinder","圆柱体","cylinder",[("半径 mm",10),("高度 mm",30)]),
            ("Sphere","球体","sphere",[("半径 mm",10)]),
            ("Cone","圆锥台","cone",[("底半径 mm",10),("顶半径 mm",3),("高度 mm",30)])
        ):add(key,label,lambda k=kind,p=params:self.primitive_dialog(k,p))
        for key,label,op in (("Move","平移实体","move"),("Rotate","绕原点旋转实体","rotate"),("BooleanUnion","布尔并集","union"),("BooleanDifference","布尔差集","difference"),("BooleanIntersection","布尔交集","intersection")):
            add(key,label,lambda op=op:self.edit_dialog(op))
        # Menu sections follow CAD task groups, not a clone of Rhino assets.
        groups=[
            ("文件",["Open","Reload","Clear","Export3DM","ExportImage","Exit"]),
            ("编辑",["CopyReport"]),
            ("视图",["Fit","Perspective","Top","Front","Right","FourViews","Shaded","Wireframe","Points"]),
            ("曲线",["NurbsCurve","Graph"]),("曲面",[]),
            ("实体",["Box","Cylinder","Sphere","Cone","BooleanUnion","BooleanDifference","BooleanIntersection","Graph"]),
            ("网格",["Mesh","Points","MeshExchange"]),
            ("标注",["Bounds"]),("变换",["Move","Rotate"]),
            ("分析",["Bounds","SectionX","SectionY","SectionZ","Displacement","VonMises","EquivalentStrain","ResetDeform","SfePyResults"]),
            ("制造",["DemoldResults"]),("求解",["Run","StepFEA","SfePyBenchmark"]),("工具",["Graph","Results","AIReview","AIResults","AIHelp","Upstreams","Help"]),
            ("窗口",[]),("帮助",["Help","About"])]
        self.menuBar().clear()
        menus={}
        self.workflow_menus=menus
        for title,keys in groups:
            m=self.menuBar().addMenu(title);menus[title]=m
            for key in keys:m.addAction(self.actions[key])
        # Domain-specific tasks share the same executable task dispatch.
        for key,t in self.tasks.items():
            name="制造" if "制造" in t["group"] or "BioSkin" in t["group"] else "求解" if "有限元" in t["group"] else "实体"
            cmd="Task_"+key
            add(cmd,t["label"],lambda k=key:self.run_named(k))
            menus[name].addAction(self.actions[cmd])
        for r in catalog():
            if r["menu"] not in menus:continue
            key="Source_"+r["name"].replace("-","_")
            add(key,r["title"]+(" · 接入状态" if r["command"] else " · 研究 / HOLD"),lambda n=r["name"]:self.upstream_detail(n))
            menus[r["menu"]].addAction(self.actions[key])
        flow=menus["工具"].addMenu("工程工作流程")
        self.workflow_menu=flow
        stages={}
        self.workflow_stages=stages
        for number,title,keys in ((1,"设计与参数",["NurbsCurve","Graph"]),(2,"几何建模",["Box","Cylinder","Move","Rotate","BooleanUnion","BooleanDifference"]),(3,"功能结构",[]),(4,"网格与求解",["Mesh","MeshExchange","Run","StepFEA","SfePyBenchmark"]),(5,"制造设计",["DemoldResults"]),(6,"后处理与交换",["Displacement","VonMises","EquivalentStrain","SectionZ","FourViews","Export3DM","SfePyResults"]),(7,"AI 变更与校核",["AIReview","AIResults","Upstreams"])):
            stage=flow.addMenu(f"{number:02d} {title}");stages[number]=stage
            for key in keys:stage.addAction(self.actions[key])
        for key,t in self.tasks.items():
            group=t["group"]
            number=5 if "制造" in group or "BioSkin" in group else 4 if "有限元" in group else 3 if "功能" in group else 2
            stages[number].addAction(self.actions["Task_"+key])
        for number in (3,5):
            if not stages[number].actions():
                a=stages[number].addAction("当前工作区无对应专业任务");a.setEnabled(False)
        for title,labels in {"曲线":["NURBS 控制点编辑","曲线裁剪与连接"],"曲面":["放样与扫掠","曲面缝合与修剪"],"变换":["精确实体缩放"],"制造":["脱模 / 工艺放行（未验收）"]}.items():
            for label in labels:
                a=menus[title].addAction(label+" · 待集成");a.setEnabled(False)
        for d in self.findChildren(QtWidgets.QDockWidget):menus["窗口"].addAction(d.toggleViewAction())
        top=self.addToolBar("标准工具");top.setObjectName("StandardTools")
        for k in ("Open","Reload","Export3DM","Graph","Run","Fit","FourViews"):top.addAction(self.actions[k])
        side=QtWidgets.QToolBar("建模 / 分析",self);side.setObjectName("ModelingTools")
        self.addToolBar(QtCore.Qt.ToolBarArea.LeftToolBarArea,side)
        for k in ("Box","Cylinder","Sphere","Cone","Mesh","Bounds","SectionX","SectionY","SectionZ"):side.addAction(self.actions[k])
        menus["窗口"].addAction(top.toggleViewAction());menus["窗口"].addAction(side.toggleViewAction())
        command=QtWidgets.QWidget();row=QtWidgets.QHBoxLayout(command);row.setContentsMargins(6,2,6,2)
        row.addWidget(QtWidgets.QLabel("Command:"))
        self.command=QtWidgets.QLineEdit();self.command.setPlaceholderText("Fit / Box / Graph / Mesh / FourViews / Help")
        self.command.setCompleter(QtWidgets.QCompleter(sorted(self.actions),self.command))
        self.command.returnPressed.connect(self.dispatch_command);row.addWidget(self.command,1)
        b=QtWidgets.QPushButton("执行");b.clicked.connect(self.dispatch_command);row.addWidget(b)
        self.dock("命令行",command,QtCore.Qt.DockWidgetArea.TopDockWidgetArea)
        menus["窗口"].addAction(self.findChildren(QtWidgets.QDockWidget)[-1].toggleViewAction())
        self.statusBar().showMessage("LOCAL | CAD mm / result m | Research preview")
    def dispatch_command(self):
        key=self.command.text().strip()
        found=next((a for k,a in self.actions.items() if k.lower()==key.lower()),None)
        if found is None or not found.isEnabled():self.statusBar().showMessage("Unknown or unavailable command: "+key);return
        self.command.clear();found.trigger()
    def command_help(self):
        QtWidgets.QMessageBox.information(self,"Commands","\n".join(k+" — "+a.text() for k,a in self.actions.items()))
    def run_named(self,key):
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        iterator=QtWidgets.QTreeWidgetItemIterator(self.tree)
        while iterator.value():
            item=iterator.value()
            if item.data(0,QtCore.Qt.ItemDataRole.UserRole)==key:
                self.tree.setCurrentItem(item);self.select(item);self.run();return
            iterator+=1
    def clear_result(self):
        self.original=None;self.mesh=None;self.source=None
        self.plot.clear();self.plot.add_axes();self.plot.render();self.props.clear()
    def reload_result(self):
        if self.source is not None:
            try:self.load_result(self.source)
            except Exception as e:QtWidgets.QMessageBox.warning(self,"Reload",str(e))
    def save_view(self):
        p,_=QtWidgets.QFileDialog.getSaveFileName(self,"Save viewport","","PNG (*.png)")
        if p:
            try:self.plot.screenshot(p)
            except Exception as e:QtWidgets.QMessageBox.warning(self,"Screenshot",str(e))
    def model_statistics(self):
        if self.mesh is None:return
        m=self.mesh; b=m.bounds
        info={"scope":"display mesh; not exact BRep dimensions; undeformed geometry","points":int(self.original.n_points),"cells":int(self.original.n_cells),"size_mm":[float((self.original.bounds[2*i+1]-self.original.bounds[2*i])*1000) for i in range(3)]}
        self.props.setPlainText(json.dumps(info,indent=2));return info
    def section(self,axis):
        if self.mesh is None:return
        cut=self.mesh.slice(normal=axis)
        if cut.n_cells==0:return
        from pyvistaqt import QtInteractor
        dialog=QtWidgets.QDialog(self);dialog.setWindowTitle("Section "+axis.upper()+" | display mesh");dialog.resize(850,620)
        layout=QtWidgets.QVBoxLayout(dialog);plot=QtInteractor(dialog,auto_update=False);layout.addWidget(plot.interactor)
        plot.set_background("#e7edf2");plot.add_mesh(cut,color="#498d9b",show_edges=True);plot.enable_parallel_projection()
        getattr(plot,"view_"+{"x":"yz","y":"xz","z":"xy"}[axis])();plot.reset_camera();plot.render()
        layout.addWidget(QtWidgets.QLabel("Read-only section at mesh center; current display deformation scale."))
        dialog.finished.connect(lambda _:plot.close());dialog.exec()
    def browse_results(self):
        root=(self.base/self.tasks[self.current]["output"] if self.current else self.base/"outputs").resolve()
        if not root.is_relative_to(self.base) or not root.is_dir():QtWidgets.QMessageBox.information(self,"Results","No local results yet.");return
        import itertools
        paths=[p for p in itertools.islice(root.rglob("*"),10000) if p.is_file() and p.suffix.lower() in (".glb",".vtk") and p.resolve().is_relative_to(root)][:200]
        if not paths:QtWidgets.QMessageBox.information(self,"Results","No GLB / VTK results found.");return
        name,ok=QtWidgets.QInputDialog.getItem(self,"Results","Select a result",[str(p.relative_to(root)) for p in paths],0,False)
        if ok:
            try:self.load_result(root/name)
            except Exception as e:QtWidgets.QMessageBox.warning(self,"Result",str(e))
    def primitive_dialog(self,kind,params):
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        dialog=QtWidgets.QDialog(self);dialog.setWindowTitle("Create "+kind+" | BRep")
        layout=QtWidgets.QFormLayout(dialog);fields=[]
        for label,value in params:
            w=QtWidgets.QDoubleSpinBox();w.setDecimals(3);w.setRange(.01,1000);w.setValue(value);layout.addRow(label,w);fields.append(w)
        buttons=QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok|QtWidgets.QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addRow(buttons)
        if dialog.exec()!=QtWidgets.QDialog.DialogCode.Accepted:return
        self.create_primitive(kind,[w.value() for w in fields])
    def create_primitive(self,kind,values):
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        core=Path(__file__).resolve().parent
        out=self.base/"outputs"/"primitives"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.auto_result=out/(kind+".glb")
        self.log.clear();self.proc.setWorkingDirectory(str(core))
        self.proc.start(sys.executable,["-u",str(core/"biosoft_cad_primitives.py"),kind,*map(str,values),"--output",str(out)])
        self.statusBar().showMessage("Generating exact BRep "+kind)

    def edit_dialog(self,op):
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        if self.source is None or self.source.suffix.lower()!=".glb":
            QtWidgets.QMessageBox.information(self,"Edit","Open a verified GLB with its original STEP first.");return
        source=self.source.with_suffix(".step")
        if not source.is_file():QtWidgets.QMessageBox.warning(self,"Edit","Matching STEP missing.");return
        if op in ("move","rotate"):
            dialog=QtWidgets.QDialog(self);dialog.setWindowTitle(op+" | exact STEP")
            layout=QtWidgets.QFormLayout(dialog);fields=[]
            for axis in "XYZ":
                field=QtWidgets.QDoubleSpinBox();field.setRange(-1000,1000);field.setDecimals(3);field.setSuffix(" mm" if op=="move" else " °");fields.append(field);layout.addRow(axis,field)
            buttons=QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok|QtWidgets.QDialogButtonBox.StandardButton.Cancel)
            buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addRow(buttons)
            if dialog.exec()!=QtWidgets.QDialog.DialogCode.Accepted:return
            self.create_edit(op,source,[f.value() for f in fields])
        else:
            other,_=QtWidgets.QFileDialog.getOpenFileName(self,"Choose second verified STEP",str(source.parent),"STEP (*.step)")
            if other:self.create_edit(op,source,other=other)
    def create_edit(self,op,source,values=(),other=None):
        if self.proc.state()!=QtCore.QProcess.ProcessState.NotRunning or self.pending:return
        core=Path(__file__).resolve().parent
        out=self.base/"outputs"/"edits"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        args=["-u",str(core/"biosoft_cad_edit.py"),op,str(source),"--output",str(out)]
        if values:args.extend(["--values",*map(str,values)])
        if other:args.extend(["--other",str(other)])
        self.auto_result=out/(op+".glb")
        self.log.clear();self.proc.setWorkingDirectory(str(core));self.proc.start(sys.executable,args)
        self.statusBar().showMessage("Editing verified STEP: "+op)

    def ai_help(self):
        script=next((self.base/name for name in ("biorobot_agent.py","humanbio_agent.py") if (self.base/name).is_file()),Path(__file__).resolve().parent/"tools/biosoft_agent_mcp.py")
        QtWidgets.QMessageBox.information(self,"BioSoft AI / MCP","本地 MCP 服务（需单独配置客户端）。\nWorkspace: "+str(self.base/"agent_jobs")+"\nServer: "+str(script)+" --workspace <workspace>\nAI 提案、人工确认后执行一次。\n无任意命令或设备控制。")
    def review_ai_proposal(self):
        from biosoft_agent_jobs import JobStore,digest
        try:
            store=JobStore(self.base/"agent_jobs")
            key,ok=QtWidgets.QInputDialog.getText(self,"AI proposal","Proposal ID (32 hexadecimal characters)")
            if not ok:return
            doc=store.inspect(key);sha=digest(doc)
            dialog=QtWidgets.QDialog(self);dialog.setWindowTitle("Review AI candidate — local approval");dialog.resize(800,650)
            layout=QtWidgets.QVBoxLayout(dialog)
            layout.addWidget(QtWidgets.QLabel("Review the full graph. Approval authorizes one research computation, not manufacturing release."))
            view=QtWidgets.QPlainTextEdit();view.setReadOnly(True);view.setPlainText(json.dumps(doc,ensure_ascii=False,indent=2));layout.addWidget(view)
            layout.addWidget(QtWidgets.QLabel("SHA256: "+sha))
            check=QtWidgets.QCheckBox("I reviewed this exact proposal and authorize one local calculation.");layout.addWidget(check)
            buttons=QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok|QtWidgets.QDialogButtonBox.StandardButton.Cancel)
            approve=buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok);approve.setText("Approve exact proposal");approve.setEnabled(False)
            check.toggled.connect(approve.setEnabled);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
            if dialog.exec()==QtWidgets.QDialog.DialogCode.Accepted and check.isChecked():
                store.approve_local(key,sha);self.statusBar().showMessage("Local approval recorded: "+key)
        except Exception as e:QtWidgets.QMessageBox.warning(self,"AI proposal",str(e))
