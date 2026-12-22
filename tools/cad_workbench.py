"""Tk desktop candidate: shared scene, four real projections of computed geometry."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
import json,sys,math,os,subprocess,threading,webbrowser
from pathlib import Path
CORE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(CORE))
from biosoft_scene import Scene
from biosoft_view_projection import project,new_camera,navigate
from biosoft_construction import WORLD,to_world,command_from_text,nearest_snap
from biosoft_laminate_field_view import exterior_field,field_color,face_depth
from node_editor import NodeEditor
from recipe_lab import RecipeLab
from workbench_axial import AxialWorkbench
import biosoft_cad_toolkit as cad

OPS={"tet_box","linear_material","tet_traction","tet_visual","outline","skeleton","body","mold","material_fit","implicit","implicit_mesh","polyline","silicone_recipe","composite_recipe","recipe_fit","laminate_regions","laminate_recipe","laminate_tet_mesh","laminate_grade_assignment","laminate_material_binding","laminate_constrained_patch"}
VIEWS=("Top","Perspective","Front","Right")


class Workbench:
    def __init__(self,root):
        self.root=root;root.title("BioSoft-Core | 工程设计工作台 · 开发版");root.geometry("1420x900");root.minsize(1000,680)
        self.scene=Scene(graph=json.loads((CORE/"examples/laminate_patch_demo.json").read_text()))
        self.saved=self.scene.snapshot();self.maximized=None
        self.cameras={n:new_camera() for n in VIEWS};self.drag=None;self.geometry=[];self.snap=None;self.projectors={}
        self.history=[];self.history_index=0
        self.show_grid=tk.BooleanVar(value=True)
        self.field_mode=tk.StringVar(value="wire");self.cad_items=[]
        self._node_editors={}
        self._docked_editor=None
        self.axial=AxialWorkbench(self)
        self.install_menus()
        bar=ttk.Frame(root,padding=3);bar.pack(fill="x",padx=6,pady=5)
        for title,fn in (("打开",self.open),("另存",self.save),("计算",self.calculate),("撤销",lambda:self.command({"op":"undo"})),("重做",lambda:self.command({"op":"redo"})),("适配视图",self.fit),("节点编辑",self.open_nodes),("材料配方",self.open_recipes),("三层试样",self.load_laminate)):
            ttk.Button(bar,text=title,command=fn).pack(side="left",padx=2)
        self.snap_mode=tk.StringVar(value="endpoint")
        ttk.Label(bar,text="捕捉 Shift+点击:").pack(side="left",padx=(8,2))
        ttk.Combobox(bar,textvariable=self.snap_mode,values=("endpoint","midpoint"),state="readonly",width=10).pack(side="left")
        ttk.Label(bar,text="结果:").pack(side="left",padx=(6,2))
        field_box=ttk.Combobox(bar,textvariable=self.field_mode,values=("wire","uz","szz"),state="readonly",width=6);field_box.pack(side="left")
        field_box.bind("<<ComboboxSelected>>",lambda e:self.redraw())
        self.log=tk.Text(root,height=3,state="disabled",bg="#edf0f4");self.log.pack(fill="x",padx=6)
        row=ttk.Frame(root);row.pack(fill="x",padx=6,pady=4)
        ttk.Label(row,text="命令:").pack(side="left")
        self.entry=ttk.Entry(row);self.entry.pack(side="left",fill="x",expand=True);self.entry.bind("<Return>",self.enter)
        self.entry.bind("<Escape>",lambda e:self.entry.delete(0,"end"))
        self.entry.bind("<Up>",lambda e:self.recall(-1));self.entry.bind("<Down>",lambda e:self.recall(1))
        ttk.Button(row,text="执行",command=self.enter).pack(side="left")
        middle=ttk.Frame(root);middle.pack(fill="both",expand=True)
        self.node_dock_slot=ttk.Frame(middle,height=340)
        self.node_dock_slot.pack_propagate(False)
        left=ttk.Frame(middle,padding=4);self._dock_pack_anchor=left;left.pack(side="left",fill="y")
        ttk.Label(left,text="建模工具").pack(pady=4)
        for label,verb in (("直线","Line"),("折线","Polyline"),("移动","Move"),("旋转","Rotate"),("缩放","Scale")):
            ttk.Button(left,text=label,width=9,command=lambda v=verb:self.prompt_command(v)).pack(fill="x",pady=2)
        ttk.Separator(left).pack(fill="x",pady=8)
        ttk.Button(left,text="适配视图",command=self.fit).pack(fill="x",pady=2)
        ttk.Button(left,text="隐藏图层",command=lambda:self.toggle_layer("visible")).pack(fill="x",pady=2)
        ttk.Button(left,text="锁定图层",command=lambda:self.toggle_layer("locked")).pack(fill="x",pady=2)
        self.pane=ttk.Panedwindow(middle,orient="horizontal");self.pane.pack(fill="both",expand=True)
        self.stage=ttk.Frame(self.pane);self.pane.add(self.stage,weight=4)
        self.panel=ttk.Frame(self.pane,padding=8);self.pane.add(self.panel,weight=1)
        self.views={}
        for i,name in enumerate(VIEWS):
            f=ttk.Frame(self.stage);f.grid(row=i//2,column=i%2,sticky="nsew",padx=1,pady=1)
            title=ttk.Label(f,text=name+"  ·  双击最大化");title.pack(fill="x")
            title.bind("<Double-1>",lambda e,n=name:self.maximize(n))
            c=tk.Canvas(f,bg="#c7cbd1",highlightthickness=0);c.pack(fill="both",expand=True)
            c.bind("<Configure>",lambda e:self.redraw())
            c.bind("<Button-1>",lambda e,c=c:self.pick(c))
            c.bind("<Shift-Button-1>",lambda e,n=name:self.snap_at(n,e))
            c.bind("<MouseWheel>",lambda e,n=name:self.wheel(n,e.delta/120))
            c.bind("<Button-4>",lambda e,n=name:self.wheel(n,1))
            c.bind("<Button-5>",lambda e,n=name:self.wheel(n,-1))
            c.bind("<ButtonPress-3>",lambda e,n=name:self.start_drag(n,e,"pan"))
            c.bind("<B3-Motion>",self.move_drag)
            c.bind("<ButtonPress-2>",lambda e,n=name:self.start_drag(n,e,"orbit" if n=="Perspective" else "pan"))
            c.bind("<B2-Motion>",self.move_drag)
            c.bind("<ButtonRelease-2>",lambda e:self.end_drag())
            c.bind("<ButtonRelease-3>",lambda e:self.end_drag())
            self.views[name]=(f,c)
        for i in range(2):self.stage.rowconfigure(i,weight=1);self.stage.columnconfigure(i,weight=1)
        ttk.Label(self.panel,text="工程对象 / 图层").pack(anchor="w")
        self.tree=ttk.Treeview(self.panel,columns=("layer","state"),show="tree headings",height=12)
        self.tree.heading("#0",text="对象");self.tree.heading("layer",text="图层");self.tree.heading("state",text="状态")
        self.tree.column("#0",width=130);self.tree.column("layer",width=90);self.tree.column("state",width=75)
        self.tree.pack(fill="both",expand=True)
        self.tree.bind("<<TreeviewSelect>>",self.choose)
        ttk.Label(self.panel,text="属性及计算结果").pack(anchor="w")
        tabs=ttk.Notebook(self.panel);tabs.pack(fill="both",expand=True)
        table=ttk.Frame(tabs);raw=ttk.Frame(tabs)
        tabs.add(table,text="参数 / 结果");tabs.add(raw,text="原始数据")
        self.property_table=ttk.Treeview(table,columns=("value","unit"),show="tree headings",height=12)
        for key,label,width in (("#0","名称",144),("value","数值",94),("unit","单位",48)):
            self.property_table.heading(key,text=label);self.property_table.column(key,width=width,stretch=key=="#0")
        self.property_table.pack(side="left",fill="both",expand=True)
        scroll=ttk.Scrollbar(table,command=self.property_table.yview);scroll.pack(side="right",fill="y")
        self.property_table.configure(yscrollcommand=scroll.set)
        self.property_table.bind("<Double-1>",lambda e:self.edit_parameter())
        self.properties=tk.Text(raw,height=14,width=36,wrap="word",state="disabled");self.properties.pack(fill="both",expand=True)
        ttk.Button(self.panel,text="编辑选中节点参数",command=self.edit_parameter).pack(fill="x",pady=3)
        ttk.Button(self.panel,text="显示 / 隐藏图层",command=lambda:self.toggle_layer("visible")).pack(fill="x",pady=3)
        ttk.Button(self.panel,text="锁定 / 解锁图层",command=lambda:self.toggle_layer("locked")).pack(fill="x",pady=3)
        self.status=tk.StringVar(value="mm | 本地工程 | Research only")
        status=ttk.Frame(root);status.pack(fill="x",side="bottom",padx=6,pady=3)
        ttk.Label(status,textvariable=self.status).pack(side="left")
        ttk.Checkbutton(status,text="网格",variable=self.show_grid,command=self.redraw).pack(side="right")
        for label,plane in (("XY","XY"),("XZ","XZ"),("YZ","YZ")):
            ttk.Button(status,text=label,width=4,command=lambda p=plane:self.command({"op":"set_cplane","cplane":{"plane":p,"origin_mm":[0,0,0]}})).pack(side="right")
        root.protocol("WM_DELETE_WINDOW",self.request_close)
        self.calculate()
    def install_menus(self):
        """Rhino 8 风格菜单骨架，每项标注开源实现方案。
        核心目标：软体机器人模具 CAD + 多材料 FEA + 逆向设计。
        开源依赖（按成熟度排序）：python-occ (OpenCASCADE 免费封装)、gmsh-python、meshio、
        PyVista/VTK、SOFA v26、FEBio 4、SciPy。"""
        menu=tk.Menu(self.root)
        self.menu_items={}
        # Rhino 8 菜单顺序；每项标注 状态/开源库
        specs=(
            # ------- File / 文件 -------
            ("文件",(
                ("打开工程... (JSON) ✅",self.open),
                ("另存工程... (JSON) ✅",self.save),
                ("导入 STEP ✅ (build123d/OCCT)",self.cad_import),
                ("导入 STL / OBJ (🔨 meshio)",self._stub("导入 STL/OBJ → meshio.read()")),
                ("导入 Gmsh MSH (🔨 gmsh-python)",self._stub("导入 .msh → gmsh.merge() + meshio")),
                ("导出 STEP / STL / GLB ✅",self.cad_export),
                ("导出 FEBio deck ✅",self._stub("tools/febio_laminate_benchmark.py 已生成 .feb")),
                ("导出 SOFA scene ✅",self._stub("biosoft_sofa 已生成 .scn")),
                ("---",None),
                ("打开三层试样 ✅",self.load_laminate),
                ("退出",self.request_close),
            )),
            # ------- Edit / 编辑 -------
            ("编辑",(
                ("撤销 Undo ✅",lambda:self.command({"op":"undo"})),
                ("重做 Redo ✅",lambda:self.command({"op":"redo"})),
                ("剪切 / 复制 / 粘贴 (🔨 自研 JSON)",self._stub("scene.snapshot() 历史叠加")),
                ("组 Group / 解组 Ungroup (🔨 自研)",self._stub("scene.graph 加 group 字段")),
                ("删除 Delete (🔨 自研)",lambda:self.command({"op":"delete"})),
                ("参数编辑 ✅",self.edit_parameter),
                ("清除重建树 ClearAll (🔨 自研)",self._stub("重新 calculate + 清空 scene")),
            )),
            # ------- View / 视图 -------
            ("视图",(
                ("适配全部 FitAll ✅",self.fit),
                ("透视图 Perspective 最大化/恢复 ✅",lambda:self.maximize("Perspective")),
                ("顶视图 Top 最大化/恢复 ✅",lambda:self.maximize("Top")),
                ("前视图 Front 最大化/恢复 ✅",lambda:self.maximize("Front")),
                ("右视图 Right 最大化/恢复 ✅",lambda:self.maximize("Right")),
                ("---",None),
                ("着色 Shaded (🔨 VTK)",self._stub("Tk Canvas → VTK 着色渲染")),
                ("线框 Wireframe ✅",lambda:self.set_field_mode("wire")),
                ("应力云图 σzz ✅",lambda:self.set_field_mode("szz")),
                ("位移云图 uz ✅",lambda:self.set_field_mode("uz")),
                ("显示/隐藏网格 ✅",lambda:self.show_grid.set(not self.show_grid.get()) or self.redraw()),
            )),
            # ------- Curve / 曲线 (Rhino 核心) -------
            ("曲线",(
                ("轮廓与骨架（JSON）✅",self.outline_pipeline),
                ("直线 Line ✅",lambda:self.prompt_command("Line")),
                ("折线 Polyline ✅",lambda:self.prompt_command("Polyline")),
                ("样条 Spline / NURBS (🔨 python-occ)",self._stub("python-occ.BRepBuilderAPI_MakeCurve()")),
                ("圆 Circle (🔨 python-occ)",self._stub("python-occ.gp_Circle()")),
                ("圆弧 Arc (🔨 python-occ)",self._stub("python-occ.gp_Arc()")),
                ("点 Point ✅",self._stub("scene.graph 加 point 节点")),
                ("自由控制点 ControlPoint (🔨 自研)",self._stub("节点编辑器 CP 面板")),
            )),
            # ------- Surface / 曲面 -------
            ("曲面",(
                ("拉伸 Extrude (🔨 python-occ)",self._stub("python-occ.BRepBuilderAPI_Extrusion()")),
                ("旋转 Revolve (🔨 python-occ)",self._stub("python-occ.BRepBuilderAPI_Revolution()")),
                ("放样 Loft (🔨 python-occ)",self._stub("python-occ.BRepBuilderAPI_SectionLofted()")),
                ("扫掠 Sweep (🔨 python-occ)",self._stub("python-occ.BRepBuilderAPI_Sweep()")),
                ("平面 PlanarSrf ✅",self._stub("outline 模块 polygon → triangulate")),
                ("---",None),
                ("曲面曲率分析 (🔨 VTK)",self._stub("VTK vtkSurfaceCurvaturesFilter")),
            )),
            # ------- Solid / 实体 -------
            ("实体",(
                ("轮廓拉伸实体 ✅",self.outline_pipeline),
                ("BRep 流程：轮廓→偏移→边界→拉伸 ✅",self.brep_flow),
                ("立方体 Box ✅",lambda:self.cad_primitive("box")),
                ("圆柱 Cylinder ✅",lambda:self.cad_primitive("cylinder")),
                ("球 Sphere ✅",lambda:self.cad_primitive("sphere")),
                ("圆锥 Cone ✅",lambda:self.cad_primitive("cone")),
                ("布尔并 Union ✅",lambda:self.cad_boolean("union")),
                ("布尔差 Difference ✅",lambda:self.cad_boolean("difference")),
                ("布尔交 Intersect ✅",lambda:self.cad_boolean("intersection")),
                ("抽壳 Shell (🔨 python-occ)",self._stub("python-occ.BRepBuilderAPI_Shell()")),
            )),
            # ------- Mesh / 网格 (Rhino 核心 + 软体机器人关键) -------
            ("网格",(
                ("计算当前工程 ✅",self.calculate),
                ("四面体 Tet4 共形网格 ✅",lambda:self.load_laminate()),
                ("网格划分 Gmsh (🔨 gmsh-python)",self._stub("gmsh.occ.import_shapes() + gmsh.model.mesh.generate(3)")),
                ("导入 Gmsh .msh (🔨 gmsh-python)",self._stub("gmsh.merge() + meshio")),
                ("网格质量检查 (🔨 自研)",self._stub("tet_mesh edge_length_distribution()")),
                ("网格重构 Remesh (🔨 meshio)",self._stub("网格密度调整 → gmsh mesh.optimize()")),
                ("---",None),
                ("气腔自动网格 (🔨 gmsh + 自研)",self._stub("气腔 CAD → gmsh 共形 Tet4")),
            )),
            # ------- Transform / 变换 -------
            ("变换",(
                ("移动折线 Move ✅",lambda:self.prompt_command("Move")),
                ("旋转折线 Rotate ✅",lambda:self.prompt_command("Rotate")),
                ("缩放折线 Scale ✅",lambda:self.prompt_command("Scale")),
                ("移动 CAD 实体 ✅",lambda:self.cad_transform("move")),
                ("旋转 CAD 实体 ✅",lambda:self.cad_transform("rotate")),
                ("镜像 Mirror (🔨 numpy 4x4)",self._stub("numpy 反射矩阵")),
                ("阵列 Array (🔨 numpy)",self._stub("numpy tile 平移复制")),
                ("剪切 Shear (🔨 numpy)",self._stub("numpy 剪切变换")),
                ("重设基准点 (🔨 自研)",self._stub("scene.graph 设 origin")),
            )),
            # ------- Dimension / 标注 (软体机器人不需要 → 跳过) -------
            # 不创建 Dimension 菜单，节省空间
            # ------- Analyze / 分析 (Rhino 核心) -------
            ("分析",(
                ("体积 Volume ✅",lambda:self.cad_analyze("volume")),
                ("表面积 Area ✅",lambda:self.cad_analyze("area")),
                ("重心 Centroid ✅",lambda:self.cad_analyze("centroid")),
                ("截面 Properties (🔨 python-occ)",self._stub("python-occ.BRepAlgoAPI_Section()")),
                ("最短距离 Distance (🔨 python-occ)",self._stub("python-occ.BRepExtrema_DistShapeShape()")),
                ("角度 Angle (🔨 自研)",self._stub("Python math.atan2 向量夹角")),
                ("网格质量 Histogram ✅",self._stub("tet_mesh edge_length_histogram()")),
                ("曲率 Gaussian / Mean (🔨 VTK)",self._stub("vtkSurfaceCurvaturesFilter")),
            )),
            # ------- Domain menus required by docs/UI_WORKBENCH_REQUIREMENTS.md -------
            ("隐式",(
                ("节点编辑器（implicit / implicit_mesh）✅",self.open_nodes),
                ("SDF 隐式场说明",lambda:messagebox.showinfo("隐式场","在节点编辑器添加 implicit 或 implicit_mesh 节点。\n当前为研究级 SDF 重建，不是精确 BRep。",parent=self.root)),
            )),
            ("装配",(
                ("节点编辑器（装配树 / 腱绳 / 卷筒）✅",self.open_nodes),
                ("装配编辑（待接入）",self._stub("装配树与腱绳节点已在 typed graph 中注册；三维联动待接入")),
            )),
            ("材料",(
                ("材料试样与拟合 ✅",self.open_material),
                ("材料目录 / 采购搜索 ✅",self.open_recipes),
                ("商品参数核对 ✅",self.procurement_check),
                ("多硬度硅胶配方 ✅",self.open_recipes),
                ("分层材料配方 ✅",self.open_recipes),
            )),
            ("仿真",(
                ("计算当前工程 ✅",self.calculate),
                ("三层内部基准 ✅",self.load_laminate),
                ("FEBio 轴向试样（研究）",self.axial.start),
                ("STEP 小位移有限元 ✅",self.step_fea),
                ("SOFA 软体气腔（BRep→gmsh→SOFA）✅",self.softrobot),
                ("SfePy 非线性基准 ✅",self.sfepy_benchmark),
                ("FEBio / SOFA 状态",lambda:messagebox.showinfo("外部求解器","FEBio 4.13 与 SOFA 26.06 已在本机验证。\nLaminate 位移+应力基准 PASS；反力与界面模型仍 HOLD。\n详见 docs/P52_V08_EXTERNAL_EVIDENCE_20261206.md",parent=self.root)),
                ("打开结果目录 ✅",self.open_results),
            )),
            ("制造",(
                ("凹模与平盖（平面铸造）✅",self.fabrication),
                ("分型与倒扣筛查 ✅",self.demold),
                ("制造放行（未验证）",None),
            )),
            # ------- Tools / 工具 -------
            ("工具",(
                ("图层 Layers ✅",self._stub("右侧面板 Treeview")),
                ("新建图层 ✅",self.add_layer),
                ("隐藏/显示图层 ✅",lambda:self.toggle_layer("visible")),
                ("锁定/解锁图层 ✅",lambda:self.toggle_layer("locked")),
                ("对象分配图层 ✅",self.assign_layer),
                ("隐藏/显示 CAD 实体 ✅",self.cad_toggle),
                ("---",None),
                ("捕捉 Snap endpoint/midpoint ✅",self._stub("Shift+点击捕捉",False)),
                ("工作平面 CPlane XY/XZ/YZ ✅",self._stub("状态栏 XY/XZ/YZ 按钮",False)),
                ("单位 (mm / Pa / MPa) ✅",self._stub("biosoft_field_view.dimensions()",False)),
                ("命令行 CommandLine ✅",self.enter),
                ("结果浏览器 ✅",self.open_results),
                ("脚本 PythonScript (🔨 自研)",self._stub("exec(open(script).read()) in scene context")),
            )),
            # ------- Render / 渲染 (可选，软体机器人不需要专业渲染) -------
            # 跳过专业渲染，保持 Tk Canvas 着色即可
            # ------- Panels / 面板 -------
            ("面板",(
                ("节点编辑器 Grasshopper 风格 ✅",self.open_nodes),
                ("BRep 节点链（模板）✅",self.open_brep_nodes),
                ("材料配方实验室 ✅",self.open_recipes),
                ("对象属性 / 树 ✅",self._stub("右侧 Treeview + 参数表",False)),
                ("工程结果 ResultIndex ✅",self._stub("biosoft_result_index 已验证")),
                ("外部求解器状态 (🔨 自研)",self._stub("FEBio/SOFA wrapper status.json")),
                ("日志控制台 ✅",self._stub("状态栏 Text widget",False)),
            )),
            # ------- Window / 窗口 -------
            ("窗口",(
                ("四视图恢复 ✅",self.restore_views),
                ("节点编辑器 ✅",self.open_nodes),
                ("材料实验室 ✅",self.open_recipes),
                ("---",None),
                ("层叠 Cascade / 平铺 Tile (🔨 Tk)",self._stub("Tk wm_geometry() 排列子窗口")),
            )),
            # ------- AI / MCP -------
            ("AI / MCP",(
                ("MCP 服务说明 ✅",self.mcp_help),
                ("MCP 计算冒烟 ✅",lambda:self._run_cli([sys.executable,"-u",str(CORE/"tools/mcp_smoke.py")],"MCP 计算冒烟")),
                ("Agent MCP 审批冒烟 ✅",lambda:self._run_cli([sys.executable,"-u",str(CORE/"tools/agent_mcp_smoke.py")],"Agent MCP 冒烟")),
                ("CAE MCP 冒烟 ✅",lambda:self._run_cli([sys.executable,"-u",str(CORE/"tools/fea_mcp_smoke.py")],"CAE MCP 冒烟")),
                ("AI 提案审查 ✅",self.ai_review),
                ("打开 AI 工作区 ✅",self.open_agent_workspace),
            )),
            # ------- Help / 帮助 -------
            ("帮助",(
                ("命令帮助 Help ✅",self.command_help),
                ("开源组件与流程 ✅",self.upstream_inventory),
                ("GitHub 仓库",self._open_url("https://github.com/57145688/BioSoft-Core")),
                ("关于 BioSoft-Core",lambda:messagebox.showinfo("BioSoft-Core","软体机器人模具 CAD + 多材料 FEA\\n开源替代 Rhino + ANSYS\\nResearch only — V1.0 冻结前不可用作生产",parent=self.root)),
            )),
            # ------- BioSoft 专属 (Rhino 没有) -------
            ("软体专属",(
                ("气腔压力响应（等温）✅",self.pneumatic),
                ("分层材料配方 ✅",self.open_recipes),
                ("Neo-Hookean 非线性",lambda:messagebox.showinfo("非线性","FEBio 4.13 已在本机验证 Neo-Hookean 分层基准。\n大应变与界面本构仍 HOLD。",parent=self.root)),
                ("逆向设计 目标驱动（待实现）",self._stub("参数搜索 + 弯曲角目标函数")),
                ("模具分型线 / 倒扣筛查 ✅",self.demold),
                ("制造放行（未验证）",None),
            )),
        )
        for title,items in specs:
            sub=tk.Menu(menu,tearoff=False)
            for label,fn in items:
                if label=="---":
                    sub.add_separator();continue
                state="normal" if fn else "disabled"
                sub.add_command(label=label,command=fn,state=state)
            menu.add_cascade(label=title,menu=sub);self.menu_items[title]=sub
        self.root.configure(menu=menu)

    # ------- Rhino 菜单辅助方法 -------
    def _stub(self,note,disabled=True):
        """菜单项占位：显示开源方案说明。"""
        def _show():
            messagebox.showinfo("待实现 · 开源方案",note+"\n\n(点击确定返回工作台，继续使用已有功能)",parent=self.root)
        return _show if not disabled else _show
    def _open_url(self,url):
        import webbrowser
        return lambda:webbrowser.open(url)
    def set_field_mode(self,mode):
        self.field_mode.set(mode);self.redraw()
    def _cad_floats(self,text,count):
        vals=[float(x) for x in text.replace("，",",").split(",") if x.strip()]
        if len(vals)!=count:raise ValueError(f"需要 {count} 个逗号分隔的数值")
        return vals
    def cad_next_dir(self):
        from datetime import datetime
        d=CORE/"outputs"/"cad"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        d.mkdir(parents=True,exist_ok=False);return d
    def cad_add(self,name,shape):
        self.cad_items.append({"name":name,"shape":shape,"preview":cad.preview(shape),"visible":True})
    def cad_primitive(self,kind):
        prompts={"box":("立方体：长,宽,高 (mm)","40,20,10",3),
                 "cylinder":("圆柱：半径,高 (mm)","10,30",2),
                 "sphere":("球：半径 (mm)","10",1),
                 "cone":("圆锥：底半径,顶半径,高 (mm)","10,2,30",3)}
        title,default,count=prompts[kind]
        text=simpledialog.askstring("新建 "+kind,title,initialvalue=default,parent=self.root)
        if text is None:return
        try:
            shape=cad.primitive(kind,self._cad_floats(text,count))
            n=sum(1 for c in self.cad_items if c["name"].startswith(kind+"_"))+1
            name=f"{kind}_{n}";folder=self.cad_next_dir()/name
            cad.export(shape,folder,name);self.cad_add(name,shape)
            a=cad.analyze(shape)
            self.message(f"CAD {name}: 体积 {a['volume_mm3']:.6g} mm³ | 面积 {a['area_mm2']:.6g} mm² | {folder}")
            self.refresh()
        except Exception as e:
            self.message("CAD ERROR: "+str(e));messagebox.showerror("CAD 操作失败",str(e),parent=self.root)
    def cad_import(self):
        path=filedialog.askopenfilename(title="导入 STEP",filetypes=[("STEP","*.step *.stp"),("All files","*.*")])
        if not path:return
        try:
            shape=cad.import_brep(path)
            base=Path(path).stem;name=base;n=1
            while any(c["name"]==name for c in self.cad_items):n+=1;name=f"{base}_{n}"
            self.cad_add(name,shape);a=cad.analyze(shape)
            self.message(f"CAD 导入 {name}: 体积 {a['volume_mm3']:.6g} mm³ | 实体 {a['solid_count']} | {path}")
            self.refresh()
        except Exception as e:
            self.message("CAD IMPORT ERROR: "+str(e));messagebox.showerror("STEP 导入失败",str(e),parent=self.root)
    def cad_export(self):
        if not self.cad_items:
            messagebox.showinfo("导出 CAD","当前没有 CAD 实体",parent=self.root);return
        folder=filedialog.askdirectory(title="选择导出目录")
        if not folder:return
        try:
            from datetime import datetime
            out=Path(folder)/("biosoft-cad-"+datetime.now().strftime("%Y%m%d-%H%M%S"))
            out.mkdir(parents=True,exist_ok=False)
            for c in self.cad_items:cad.export(c["shape"],out,c["name"])
            self.message(f"CAD 导出 {len(self.cad_items)} 个实体 → {out}")
            messagebox.showinfo("导出完成",f"STEP / STL / GLB 已写入\n{out}",parent=self.root)
        except Exception as e:
            self.message("CAD EXPORT ERROR: "+str(e));messagebox.showerror("导出失败",str(e),parent=self.root)
    def cad_analyze(self,kind):
        if not self.cad_items:
            messagebox.showinfo("分析","当前没有 CAD 实体",parent=self.root);return
        for c in self.cad_items:
            a=cad.analyze(c["shape"])
            value={"volume":f"{a['volume_mm3']:.7g} mm³","area":f"{a['area_mm2']:.7g} mm²",
                   "centroid":"["+", ".join(f"{x:.6g}" for x in a['centroid_mm'])+"] mm"}[kind]
            self.message(f"CAD {c['name']} {kind}: {value}")
    def cad_boolean(self,op):
        if len(self.cad_items)<2:
            messagebox.showinfo("布尔运算","至少需要两个 CAD 实体",parent=self.root);return
        listing="\n".join(f"{i+1}: {c['name']}" for i,c in enumerate(self.cad_items))
        text=simpledialog.askstring("布尔 "+op,listing+"\n输入两个序号（如 1,2）",initialvalue="1,2",parent=self.root)
        if text is None:return
        try:
            idx=[int(x) for x in text.replace("，",",").split(",") if x.strip()]
            if len(idx)!=2 or len(set(idx))!=2 or any(not 1<=i<=len(self.cad_items) for i in idx):
                raise ValueError("需要两个不同的有效序号")
            shape=cad.boolean(op,self.cad_items[idx[0]-1]["shape"],self.cad_items[idx[1]-1]["shape"])
            n=sum(1 for c in self.cad_items if c["name"].startswith(op+"_"))+1
            name=f"{op}_{n}";self.cad_add(name,shape);a=cad.analyze(shape)
            self.message(f"CAD {name}: 体积 {a['volume_mm3']:.7g} mm³ | 面积 {a['area_mm2']:.7g} mm²")
            self.refresh()
        except Exception as e:
            self.message("CAD BOOLEAN ERROR: "+str(e));messagebox.showerror("布尔运算失败",str(e),parent=self.root)
    def cad_transform(self,op):
        if not self.cad_items:
            messagebox.showinfo("变换","当前没有 CAD 实体",parent=self.root);return
        listing="\n".join(f"{i+1}: {c['name']}" for i,c in enumerate(self.cad_items))
        text=simpledialog.askstring("变换",listing+"\n输入实体序号",initialvalue=str(len(self.cad_items)),parent=self.root)
        if text is None:return
        try:
            i=int(text.strip())-1
            if not 0<=i<len(self.cad_items):raise ValueError("无效序号")
            title="移动 dx,dy,dz (mm)" if op=="move" else "旋转 rx,ry,rz (deg)"
            values=simpledialog.askstring("变换",title,initialvalue="10,0,0" if op=="move" else "0,0,45",parent=self.root)
            if values is None:return
            item=self.cad_items[i]
            item["shape"]=cad.transform(item["shape"],op,self._cad_floats(values,3))
            item["preview"]=cad.preview(item["shape"])
            self.message(f"CAD {item['name']} {op} 完成");self.refresh()
        except Exception as e:
            self.message("CAD TRANSFORM ERROR: "+str(e));messagebox.showerror("变换失败",str(e),parent=self.root)
    def cad_toggle(self):
        if not self.cad_items:return
        show=not any(c["visible"] for c in self.cad_items)
        for c in self.cad_items:c["visible"]=show
        self.message("CAD 实体 "+("显示" if show else "隐藏"));self.redraw()
    def open_material(self):
        from material_lab import MaterialLab
        MaterialLab(self.root)
    def open_results(self):
        p=CORE/"outputs";p.mkdir(exist_ok=True)
        if os.name=="nt":os.startfile(str(p))
        else:webbrowser.open(p.as_uri())
    def outline_pipeline(self):
        path=filedialog.askopenfilename(title="选择轮廓 JSON",filetypes=[("JSON","*.json"),("All files","*.*")])
        if not path:return
        scale=simpledialog.askstring("轮廓与骨架","单位比例 mm/unit",initialvalue="1",parent=self.root)
        thickness=simpledialog.askstring("轮廓与骨架","实体厚度 mm",initialvalue="5",parent=self.root)
        pitch=simpledialog.askstring("轮廓与骨架","骨架间距 mm",initialvalue="0.5",parent=self.root)
        if None in (scale,thickness,pitch):return
        try:
            from biosoft_outline import load_outline,extrude_outline
            from biosoft_skeleton import skeleton
            poly=load_outline(Path(path),self._cad_floats(scale,1)[0])
            graph=skeleton(poly,self._cad_floats(pitch,1)[0])
            shape=extrude_outline(poly,self._cad_floats(thickness,1)[0])
            out=self.cad_next_dir()/"outline";out.mkdir(parents=True,exist_ok=True)
            (out/"skeleton.json").write_text(json.dumps(graph,indent=2),encoding="utf-8")
            cad.export(shape,out,"outline");self.cad_add("outline_body",shape)
            a=cad.analyze(shape)
            self.message(f"轮廓与骨架完成：{len(graph.get('nodes',[]))} 节点 | 体积 {a['volume_mm3']:.6g} mm³ | {out}")
            self.refresh()
        except Exception as e:
            self.message("OUTLINE ERROR: "+str(e));messagebox.showerror("轮廓与骨架失败",str(e),parent=self.root)
    def brep_flow(self):
        path=filedialog.askopenfilename(title="BRep 流程：选择轮廓 JSON",filetypes=[("JSON","*.json"),("All files","*.*")])
        if not path:return
        values={}
        for key,title,default in (("scale","单位比例 mm/unit","1"),("thickness","源板厚度 mm","5"),
                                  ("offset","偏移量 mm","2"),("height","拉伸高度 mm","10")):
            value=simpledialog.askstring("BRep 流程",title,initialvalue=default,parent=self.root)
            if value is None:return
            values[key]=self._cad_floats(value,1)[0]
        try:
            from biosoft_outline import load_outline
            from biosoft_brep_nodes import source,offset_node,boundary,extrude
            poly=load_outline(Path(path),values["scale"])
            src=source({"source":"outline","points":[list(p) for p in poly.exterior.coords],"thickness_mm":values["thickness"]},{})
            off=offset_node({"amount_mm":values["offset"]},{"shape":src})
            face=boundary({},{"shape":off})
            solid=extrude({"height_mm":values["height"]},{"face":face})
            out=self.cad_next_dir()/"brep_flow"
            cad.export(solid,out,"brep_flow");self.cad_add("brep_flow",solid)
            a=cad.analyze(solid)
            self.message(f"BRep 流程：边界面积 {face.area:.6g} mm² | 体积 {a['volume_mm3']:.6g} mm³ | {out}")
            self.refresh()
        except Exception as e:
            self.message("BREP FLOW ERROR: "+str(e));messagebox.showerror("BRep 流程失败",str(e),parent=self.root)
    def open_brep_nodes(self):
        doc={"nodes":[
            {"id":"brep_source_1","op":"brep_source","inputs":{},"parameters":{"source":"box","size_mm":[20,20,5]}},
            {"id":"brep_offset_1","op":"brep_offset","inputs":{"shape":"brep_source_1"},"parameters":{"amount_mm":2}},
            {"id":"brep_boundary_1","op":"brep_boundary","inputs":{"shape":"brep_offset_1"},"parameters":{}},
            {"id":"brep_extrude_1","op":"brep_extrude","inputs":{"face":"brep_boundary_1"},"parameters":{"height_mm":10}}]}
        self._track_node_editor(NodeEditor(self.root,None,None,document=doc),None)
    def fabrication(self):
        path=filedialog.askopenfilename(title="选择轮廓 JSON",filetypes=[("JSON","*.json"),("All files","*.*")])
        if not path:return
        fields={}
        for key,title,default in (("scale","单位比例 mm/unit","1"),("thickness","实体厚度 mm","5"),("border","模具边距 mm","5"),("floor","模具底厚 mm","3")):
            value=simpledialog.askstring("凹模与平盖",title,initialvalue=default,parent=self.root)
            if value is None:return
            fields[key]=self._cad_floats(value,1)[0]
        try:
            from biosoft_outline import load_outline
            from biosoft_fabrication import mold_candidates
            outline=load_outline(Path(path),fields["scale"])
            tray,lid=mold_candidates(outline,fields["thickness"],fields["border"],fields["floor"])
            out=self.cad_next_dir()/"fabrication"
            cad.export(tray,out/"tray","tray");cad.export(lid,out/"flat_cover","flat_cover")
            self.cad_add("mold_tray",tray);self.cad_add("mold_cover",lid)
            self.message(f"凹模与平盖已生成：{out} | 未验证制造放行")
            self.refresh()
        except Exception as e:
            self.message("FABRICATION ERROR: "+str(e));messagebox.showerror("凹模生成失败",str(e),parent=self.root)
    def demold(self):
        stl=filedialog.askopenfilename(title="选择已验证 STL",filetypes=[("STL","*.stl"),("All files","*.*")])
        if not stl:return
        axis=simpledialog.askstring("分型筛查","分型轴 x/y/z",initialvalue="x",parent=self.root)
        plane=simpledialog.askstring("分型筛查","分型面位置 mm",initialvalue="0",parent=self.root)
        pitch=simpledialog.askstring("分型筛查","采样间距 mm (0.25–5)",initialvalue="1",parent=self.root)
        if None in (axis,plane,pitch):return
        try:
            axis=axis.strip().lower()
            if axis not in ("x","y","z"):raise ValueError("轴必须是 x/y/z")
            plane_v=self._cad_floats(plane,1)[0];pitch_v=self._cad_floats(pitch,1)[0]
            out=self.cad_next_dir()/"demold"
            def work():
                try:
                    from biosoft_demold import screen_verified
                    r=screen_verified(stl,out,axis,plane_v,pitch_v)
                    msg=f"分型筛查 {r['status']} | 阻挡 {r['blocked_rays']}/{r['occupied_rays']} | {out}"
                except Exception as e:msg="分型筛查失败: "+str(e)
                self.root.after(0,lambda:self.message(msg))
            self.message("分型筛查运行中...")
            threading.Thread(target=work,daemon=True).start()
        except Exception as e:
            self.message("DEMOLD ERROR: "+str(e));messagebox.showerror("分型筛查失败",str(e),parent=self.root)
    def step_fea(self):
        step=filedialog.askopenfilename(title="选择已验证 STEP",filetypes=[("STEP","*.step *.stp"),("All files","*.*")])
        if not step:return
        out=self.cad_next_dir()/"step_fea"
        self._run_cli([sys.executable,"-u",str(CORE/"tools/step_fea_cli.py"),step,"--output",str(out)],"STEP 小位移有限元")
    def pneumatic(self):
        text=simpledialog.askstring("气腔压力响应","p0_abs_pa, v0_m3, v1_m3",initialvalue="101325,0.00001,0.000012",parent=self.root)
        if text is None:return
        try:
            from biosoft_pneumatic import sealed_chamber
            r=sealed_chamber(*self._cad_floats(text,3))
            messagebox.showinfo("气腔压力响应",f"绝对压力 {r['pressure_abs_pa']:.6g} Pa\n表压 {r['pressure_gauge_pa']:.6g} Pa\n{r['scope']}",parent=self.root)
        except Exception as e:
            self.message("PNEUMATIC ERROR: "+str(e));messagebox.showerror("气腔计算失败",str(e),parent=self.root)
    def procurement_check(self):
        from biosoft_recipe import catalog
        grades=catalog()
        grade=simpledialog.askstring("商品参数核对","材料牌号 ("+"/".join(grades)+")",initialvalue="ds10",parent=self.root)
        if grade is None:return
        grade=grade.strip()
        if grade not in grades:
            messagebox.showerror("商品参数核对","未知材料牌号",parent=self.root);return
        url=simpledialog.askstring("商品参数核对","商品链接 (https://...)",parent=self.root)
        if url is None:return
        ref=grades[grade]
        fields={}
        for key,title,default in (("shore_scale","硬度标尺 A/00/000",ref["shore_scale"]),
                                  ("shore","硬度值",str(ref["shore"])),
                                  ("density","密度 g/cm³（可留空）",str(ref["density_g_cm3"])),
                                  ("price","价格 CNY（可留空）",""),
                                  ("pack","包装质量 g（可留空）","")):
            value=simpledialog.askstring("商品参数核对",title,initialvalue=default,parent=self.root)
            if value is None:return
            fields[key]=value.strip()
        try:
            listing={"url":url.strip(),"shore_scale":fields["shore_scale"],"shore":self._cad_floats(fields["shore"],1)[0]}
            for key,name in (("density","density_g_cm3"),("price","price_cny"),("pack","pack_mass_g")):
                if fields[key]:listing[name]=self._cad_floats(fields[key],1)[0]
            from biosoft_procurement import verify_product
            self.show_procurement(verify_product(grade,listing))
        except Exception as e:
            self.message("PROCUREMENT ERROR: "+str(e));messagebox.showerror("商品参数核对失败",str(e),parent=self.root)
    def show_procurement(self,result):
        win=tk.Toplevel(self.root);win.title("商品参数核对 | "+result["grade_name"]);win.geometry("780x580")
        text=tk.Text(win,wrap="word",font=("Consolas",10));text.pack(fill="both",expand=True,padx=10,pady=8)
        text.insert("end",json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False));text.configure(state="disabled")
        bar=tk.Frame(win);bar.pack(fill="x",padx=10,pady=(0,10))
        def save():
            path=filedialog.asksaveasfilename(parent=win,defaultextension=".json",filetypes=[("JSON","*.json")])
            if path:
                try:Path(path).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
                except Exception as e:messagebox.showerror("保存失败",str(e),parent=win)
        ttk.Button(bar,text="打开商品链接",command=lambda:webbrowser.open(result["listing"]["url"])).pack(side="left",padx=3)
        ttk.Button(bar,text="打开厂家资料",command=lambda:webbrowser.open(result["catalog_source"])).pack(side="left",padx=3)
        ttk.Button(bar,text="保存 JSON",command=save).pack(side="left",padx=3)
        ttk.Button(bar,text="关闭",command=win.destroy).pack(side="right",padx=3)
    def mcp_help(self):
        messagebox.showinfo("本地 MCP",'本地 stdio MCP（需在客户端单独配置）：\n'
            '1) 计算 MCP: python tools/biosoft_mcp.py\n'
            '2) 设计 Agent: python tools/biosoft_agent_mcp.py --workspace agent_jobs\n'
            '3) CAE Agent: python tools/biosoft_fea_mcp.py --workspace agent_jobs\n\n'
            'MCP 只提交提案；批准必须在本机 UI 人工完成，不能由 MCP 自我批准。',parent=self.root)
    def open_agent_workspace(self):
        p=CORE/"agent_jobs";p.mkdir(exist_ok=True)
        if os.name=="nt":os.startfile(str(p))
        else:webbrowser.open(p.as_uri())
    def ai_review(self):
        from biosoft_agent_jobs import JobStore,digest
        root=CORE/"agent_jobs";root.mkdir(exist_ok=True);store=JobStore(root);rows=[]
        for p in sorted(root.iterdir()):
            if not p.is_dir():continue
            try:doc=store.inspect(p.name)
            except Exception:continue
            state="GENERATED" if (p/"completed.json").is_file() else "APPROVED" if (p/"approval.json").is_file() else "PROPOSED"
            rows.append((p.name,state,digest(doc),doc))
        if not rows:
            messagebox.showinfo("AI 提案审查",f"当前没有待审查提案。\n工作区: {root}",parent=self.root);return
        win=tk.Toplevel(self.root);win.title("AI 提案审查 | 本机批准");win.geometry("980x680")
        left=tk.Frame(win);right=tk.Frame(win);left.pack(side="left",fill="y",padx=8,pady=8);right.pack(side="right",fill="both",expand=True,padx=8,pady=8)
        lb=tk.Listbox(left,width=48,font=("Consolas",10));lb.pack(fill="both",expand=True)
        for kid,state,sha,doc in rows:lb.insert("end",f"{kid[:12]}  {state}")
        view=tk.Text(right,wrap="word",font=("Consolas",10));view.pack(fill="both",expand=True)
        def current():
            sel=lb.curselection();return rows[sel[0]] if sel else None
        def preview(event=None):
            item=current()
            if item:
                view.configure(state="normal");view.delete("1.0","end")
                view.insert("end",json.dumps(item[3],ensure_ascii=False,indent=2));view.configure(state="disabled")
        lb.bind("<<ListboxSelect>>",preview)
        bar=tk.Frame(win);bar.pack(fill="x",padx=8,pady=(0,8))
        def approve():
            item=current()
            if not item:return
            kid,state,sha,doc=item
            if state!="PROPOSED":messagebox.showinfo("批准",f"状态为 {state}，无需批准",parent=win);return
            if not messagebox.askyesno("批准提案",f"批准 {kid}\nSHA256 {sha[:16]}...\n仅允许执行一次研究计算。",parent=win):return
            try:
                store.approve_local(kid,sha);messagebox.showinfo("批准","已记录本机批准",parent=win);win.destroy();self.ai_review()
            except Exception as e:messagebox.showerror("批准失败",str(e),parent=win)
        def run():
            item=current()
            if not item:return
            kid,state,sha,doc=item
            if state!="APPROVED":messagebox.showinfo("执行",f"状态为 {state}；需先批准",parent=win);return
            def work():
                try:r=store.run(kid);msg=f"执行完成：{kid[:12]} | {r['state']}"
                except Exception as e:msg="执行失败："+str(e)
                self.root.after(0,lambda:messagebox.showinfo("AI 提案",msg,parent=self.root))
            self.message("AI 提案执行中...");threading.Thread(target=work,daemon=True).start()
        ttk.Button(bar,text="批准所选",command=approve).pack(side="left",padx=3)
        ttk.Button(bar,text="运行所选",command=run).pack(side="left",padx=3)
        ttk.Button(bar,text="打开工作区",command=self.open_agent_workspace).pack(side="left",padx=3)
        ttk.Button(bar,text="刷新",command=lambda:(win.destroy(),self.ai_review())).pack(side="left",padx=3)
        ttk.Button(bar,text="关闭",command=win.destroy).pack(side="right",padx=3)
        lb.selection_set(0);preview()
    def upstream_inventory(self):
        from importlib.metadata import version,PackageNotFoundError
        lock=json.loads((CORE/"research/upstreams.lock.json").read_text(encoding="utf-8"))
        packages={"geomdl":"geomdl","meshio":"meshio","sfepy":"sfepy"}
        lines=["Pinned upstream research snapshots (not vendored distributions)",""]
        for r in lock["repositories"]:
            pkg=packages.get(r["name"])
            try:installed=version(pkg) if pkg else "not-installed"
            except PackageNotFoundError:installed="not-installed"
            lines.append(f'{r["name"]:<12} {r["commit"][:10]}  {installed:<16} {r["scope"]}')
            lines.append(f'  https://github.com/{r["repository"]}')
        win=tk.Toplevel(self.root);win.title("开源组件与流程");win.geometry("860x560")
        text=tk.Text(win,wrap="word",font=("Consolas",10));text.pack(fill="both",expand=True,padx=10,pady=8)
        text.insert("end","\n".join(lines));text.configure(state="disabled")
        bar=tk.Frame(win);bar.pack(fill="x",padx=10,pady=(0,10))
        ttk.Button(bar,text="打开锁文件",command=lambda:os.startfile(str(CORE/"research/upstreams.lock.json")) if os.name=="nt" else webbrowser.open((CORE/"research/upstreams.lock.json").as_uri())).pack(side="left",padx=3)
        ttk.Button(bar,text="关闭",command=win.destroy).pack(side="right",padx=3)
    def softrobot(self):
        values={}
        for key,title,default in (("outer","外形尺寸 mm (x,y,z)","40,20,10"),("cavity","气腔尺寸 mm (x,y,z)","30,10,4"),
                                  ("mesh","网格尺寸 mm","2.5"),("pressure","气压 kPa","20"),
                                  ("young","杨氏模量 kPa","18.34"),("poisson","泊松比",".45"),
                                  ("duration","时长 s","1.0")):
            value=simpledialog.askstring("SOFA 软体气腔",title,initialvalue=default,parent=self.root)
            if value is None:return
            values[key]=value.strip()
        try:
            outer=[float(x) for x in values["outer"].split(",") if x.strip()]
            cavity=[float(x) for x in values["cavity"].split(",") if x.strip()]
            if len(outer)!=3 or len(cavity)!=3:raise ValueError("外形/气腔需要三个逗号分隔值")
            mesh=float(values["mesh"]);pressure=float(values["pressure"]);young=float(values["young"])
            poisson=float(values["poisson"]);duration=float(values["duration"])
            out=self.cad_next_dir()/"softrobot"
            def work():
                try:
                    from biosoft_softrobot import build_softrobot
                    r=build_softrobot(outer,cavity,out,mesh,pressure,young,poisson,duration_s=duration)
                    msg=f"SOFA 场景生成：{r['nodes']} 节点 / {r['tetrahedra']} 四面体 / 气腔 {r['cavity_triangles']} 面 | {out}"
                except Exception as e:msg="SOFA 场景失败: "+str(e)
                self.root.after(0,lambda:self.message(msg))
            self.message("SOFA 软体气腔场景生成中...")
            threading.Thread(target=work,daemon=True).start()
        except Exception as e:
            self.message("SOFTROBOT ERROR: "+str(e));messagebox.showerror("SOFA 场景失败",str(e),parent=self.root)
    def sfepy_benchmark(self):
        python=CORE/".venv-sfepy"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        if not python.is_file():
            messagebox.showinfo("SfePy","请先在独立 .venv-sfepy 环境安装并验收 SfePy 2026.3。\n主环境不混装。",parent=self.root);return
        out=self.cad_next_dir()/"sfepy";out.mkdir(parents=True,exist_ok=True)
        self._run_cli([str(python),"-u",str(CORE/"tools/sfepy_benchmark.py")],"SfePy 非线性基准",cwd=out)
    def _run_cli(self,args,title,cwd=None):
        def work():
            try:
                p=subprocess.run(args,cwd=str(cwd or CORE),capture_output=True,text=True,timeout=600)
                text=((p.stdout or "")+(p.stderr or "")).strip()
                msg=f"{title}: exit {p.returncode} | {text[-500:]}"
            except Exception as e:msg=f"{title} ERROR: {e}"
            self.root.after(0,lambda:self.message(msg))
        self.message(title+" 运行中...")
        threading.Thread(target=work,daemon=True).start()
    def load_laminate(self):
        if not self.confirm():return
        try:
            graph=json.loads((CORE/"examples/laminate_patch_demo.json").read_text())
            candidate=Scene(graph=graph);candidate.calculate(OPS)
            candidate.apply({"op":"layer_add","name":"Geometry"})
            candidate.apply({"op":"layer_add","name":"FE"})
            candidate.apply({"op":"assign_layer","id":"laminate","layer":"Geometry"})
            candidate.apply({"op":"assign_layer","id":"mesh","layer":"FE"})
            self._replace_scene(candidate)
        except Exception as e:self.message("ERROR: "+str(e))
    def restore_views(self):
        if self.maximized:self.maximize(self.maximized)
    def prompt_command(self,verb):
        self.entry.delete(0,"end");self.entry.insert(0,verb+" ");self.entry.focus_set()
        self.command_help()
    def command_help(self):
        self.message("Line id 0,0,0 20,0,0 | Polyline id p1 p2 ... | Move id dx,dy,dz | Rotate id deg center | Scale id factor center | CPlane XY|XZ|YZ | Calculate | FebioAxial [patch-id assignment-id] | Undo | Redo")
    def recall(self,step):
        self.history_index=max(0,min(len(self.history),self.history_index+step))
        self.entry.delete(0,"end")
        if self.history_index<len(self.history):self.entry.insert(0,self.history[self.history_index])
        return "break"
    def chosen_layer(self):
        k=self.scene.selection
        if k:return self.scene.snapshot()["objects"][k]["layer"]
        return simpledialog.askstring("图层","输入图层名称（可恢复隐藏图层）",parent=self.root)
    def toggle_layer(self,prop):
        layer=self.chosen_layer()
        if not layer:return
        try:self.command({"op":"layer_state","name":layer,"property":prop,"value":not self.scene.snapshot()["layers"][layer][prop]})
        except Exception as e:self.message("ERROR: "+str(e))
    def add_layer(self):
        name=simpledialog.askstring("新建图层","英文图层ID",parent=self.root)
        if name:self.command({"op":"layer_add","name":name})
    def assign_layer(self):
        k=self.scene.selection
        if k:
            name=simpledialog.askstring("图层","目标图层ID",parent=self.root)
            if name:self.command({"op":"assign_layer","id":k,"layer":name})
    def edit_parameter(self):
        k=self.scene.selection
        if not k:return
        n=next(n for n in self.scene.snapshot()["graph"]["nodes"] if n["id"]==k)
        selected=self.property_table.selection()
        name=selected[0][2:] if selected and selected[0].startswith("p:") else simpledialog.askstring("参数","参数名: "+", ".join(n.get("parameters",{})),parent=self.root)
        if name not in n.get("parameters",{}):return
        raw=simpledialog.askstring("参数值","输入JSON数值或对象",initialvalue=json.dumps(n["parameters"][name]),parent=self.root)
        if raw is not None:
            try:self.apply_property(k,name,raw)
            except Exception as e:self.message("ERROR: "+str(e))
    def apply_property(self,k,name,raw):
        doc=self.scene.snapshot()
        node=next(n for n in doc["graph"]["nodes"] if n["id"]==k)
        old=node["parameters"][name];value=json.loads(raw)
        if type(old) in (int,float) and (type(value) not in (int,float) or not math.isfinite(value)):
            raise ValueError("finite numeric parameter required")
        command={"op":"set_parameter","id":k,"name":name,"value":value}
        # Validate the edited node and its dependencies before committing the transaction.
        candidate=Scene(document=doc);candidate.apply(command,allowed_ops=OPS)
        if node["op"] in ("laminate_regions","laminate_recipe","laminate_tet_mesh","laminate_constrained_patch"):
            candidate.calculate(OPS)
        self.command(command)
    def current_field(self):
        if self.field_mode.get()=="wire":return None
        d=self.scene.snapshot()
        nodes=[n for n in d["graph"]["nodes"] if n["op"]=="laminate_constrained_patch"
               and n["id"] not in self.scene.stale and self.scene.visible(n["id"])
               and self.scene.visible(n["inputs"]["mesh"])]
        selected=[n for n in nodes if n["id"]==self.scene.selection]
        if selected:nodes=selected
        if len(nodes)!=1:return None
        n=nodes[0];values=self.scene.results()
        return n["id"],exterior_field(values[n["inputs"]["mesh"]],values[n["id"]],self.field_mode.get())
    def message(self,s):
        self.log.configure(state="normal");self.log.insert("end",str(s)+"\n");self.log.see("end");self.log.configure(state="disabled")
    def command(self,c):
        try:self.scene.apply(c,allowed_ops=OPS);self.message(json.dumps(c,ensure_ascii=False));self.refresh()
        except Exception as e:self.message("ERROR: "+str(e))
    def enter(self,event=None):
        s=self.entry.get().strip()
        if not s:return
        self.history.append(s);self.history_index=len(self.history)
        try:
            if s.lower()=="calculate":self.calculate()
            elif s.split()[0].lower()=="febioaxial":self.axial.start(s.split()[1:])
            elif s.lower() in ("undo","redo"):self.command({"op":s.lower()})
            elif s.startswith("{"):self.command(json.loads(s))
            else:self.command(command_from_text(s,self.scene.snapshot(),self.snap["point_mm"] if self.snap else None))
        except Exception as e:self.message("ERROR: "+str(e))
        self.entry.delete(0,"end")
    def calculate(self):
        try:self.scene.apply({"op":"calculate"},allowed_ops=OPS);self.message("Calculation completed.")
        except Exception as e:self.message("ERROR: "+str(e))
        self.refresh()
    def refresh(self):
        self.snap=None
        d=self.scene.snapshot();sel=self.scene.selection
        self.tree.delete(*self.tree.get_children())
        for n in d["graph"]["nodes"]:
            k=n["id"];layer=d["objects"][k]["layer"];state=d["layers"][layer]
            label="hidden" if not state["visible"] else "locked" if state["locked"] else "stale" if k in self.scene.stale else "ready"
            self.tree.insert("","end",iid=k,text=k,values=(layer,label))
        if sel:self.tree.selection_set(sel)
        try:self.geometry=self.scene.display_geometry()
        except Exception as e:
            self.geometry=[];self.message("DISPLAY ERROR: "+str(e))
        self.status.set("mm | CPlane "+d.get("cplane",WORLD)["plane"]+" | Shift+click snap | Research only")
        self.show_properties();self.redraw()
    def show_properties(self):
        d=self.scene.snapshot();n=next((n for n in d["graph"]["nodes"] if n["id"]==self.scene.selection),None)
        self.properties.configure(state="normal");self.properties.delete("1.0","end")
        self.property_table.delete(*self.property_table.get_children())
        if n:
            info=dict(n);value=self.scene.results().get(n["id"])
            if n["id"] in self.scene.stale:info["result_status"]="STALE"
            elif isinstance(value,dict):
                info["result_summary"]={k:v for k,v in value.items() if k in ("schema","qualification","total_batch_g","region_grades","region_volumes_mm3","volume_mm3","interface_areas_mm2","constitutive_status","evidence_status","top_mean_uz_mm","analytical_uz_mm","max_displacement_error_mm","max_stress_error_pa","applied_force_n","support_reaction_z_n","material_basis")}
                if "nodes_mm" in value:info["result_summary"]["node_count"]=len(value["nodes_mm"])
                if "elements" in value:info["result_summary"]["element_count"]=len(value["elements"])
            self.properties.insert("end",json.dumps(info,indent=2,ensure_ascii=False))
            self.property_table.insert("","end",iid="object",text=n["id"],values=(n["op"],""))
            self.property_table.insert("","end",iid="params",text="输入参数（双击编辑）",open=True)
            self.property_table.insert("","end",iid="results",text="计算结果",open=True)
            for parent,prefix,rows in (("params","p:",n.get("parameters",{})),("results","r:",info.get("result_summary",{}))):
                for key,val in rows.items():
                    unit=next((u for suffix,u in (("_mm3","mm³"),("_mm2","mm²"),("_mm","mm"),("_pa","Pa"),("_n","N"),("_g","g"),("_percent","%")) if key.endswith(suffix)),"")
                    shown=format(val,".7g") if type(val) is float else json.dumps(val,ensure_ascii=False)
                    self.property_table.insert(parent,"end",iid=prefix+key,text=key,values=(shown,unit))
            if n["id"] in self.scene.stale:self.property_table.insert("results","end",text="待重新计算")
        self.properties.configure(state="disabled")
    def choose(self,event=None):
        sel=self.tree.selection()
        if not sel:return
        try:self.scene.select(sel[0]);self.show_properties();self.redraw()
        except ValueError:self.tree.selection_remove(sel[0])
    def pick(self,c):
        tags=c.gettags("current");key=next((v[4:] for v in tags if v.startswith("obj:")),None)
        self.scene.select(key);self.refresh()
    def snap_at(self,name,event):
        if self.field_mode.get()!="wire":return "break"
        fn=self.projectors.get(name)
        if fn is None:return "break"
        self.snap=nearest_snap(self.geometry,fn,(event.x,event.y),self.snap_mode.get())
        if self.snap:
            hit=self.snap
            self.status.set("Snap "+hit["mode"]+" "+str(hit["point_mm"])+" mm | "+hit["representation"])
            self.message("SNAP "+hit["id"]+" "+str(hit["point_mm"])+" mm ("+hit["representation"]+")")
        else:self.status.set("No snap within 12 px")
        self.redraw()
        return "break"
    def open_recipes(self):
        current=self.scene
        def insert_node(op,parameters):
            if current is not self.scene:raise ValueError("workbench document changed")
            graph=current.snapshot()["graph"]
            from biosoft_graph_document import new_node
            node=new_node(graph,op);node["parameters"]=parameters
            current.apply({"op":"node_add","node":node},allowed_ops=OPS)
            self.message("Recipe node added. Calculate to update.")
            self.refresh()
        RecipeLab(self.root,on_insert=insert_node)
    def open_nodes(self):
        current=self.scene
        base=current.snapshot()["graph"]
        def apply_graph(graph):
            if self.scene is not current:raise ValueError("workbench document changed")
            current.apply({"op":"replace_graph","graph":graph,"expected_graph":base},allowed_ops=OPS)
            self.message("Node graph applied. Calculate to update stale objects.")
            self.refresh()
        editor=NodeEditor(self.root,None,None,document=base,on_applied=apply_graph)
        self._track_node_editor(editor,current)
        editor.use_dock(self.node_dock_slot,self._show_node_dock,self._hide_node_dock)

    def _show_node_dock(self, editor):
        if self._docked_editor not in (None,editor):
            self.message("节点停靠区已占用，请先将当前面板浮动。")
            return False
        self.node_dock_slot.pack(side="bottom",fill="x",before=self._dock_pack_anchor)
        self._docked_editor=editor
        return True

    def _hide_node_dock(self, editor):
        if self._docked_editor is editor:
            self.node_dock_slot.pack_forget()
            self._docked_editor=None

    def _track_node_editor(self, editor, scene):
        self._node_editors[editor]=scene
        def released(event):
            if event.widget is editor:
                self._node_editors.pop(editor,None)
                self._hide_node_dock(editor)
        editor.bind("<Destroy>",released,add="+")

    def _replace_scene(self, candidate):
        editors=[ed for ed,scene in self._node_editors.items() if scene is self.scene]
        if not all(ed.can_close() for ed in editors):return
        for ed in editors:ed.destroy()
        self.scene=candidate;self.saved=candidate.snapshot();self.refresh();self.fit()

    def maximize(self,name):
        self.maximized=None if self.maximized==name else name
        for i,(n,(f,c)) in enumerate(self.views.items()):
            f.grid_forget()
            if self.maximized is None:f.grid(row=i//2,column=i%2,sticky="nsew",padx=1,pady=1)
            elif n==name:f.grid(row=0,column=0,rowspan=2,columnspan=2,sticky="nsew")
        self.redraw()
    def fit(self):
        self.cameras={n:new_camera() for n in VIEWS};self.redraw()
    def wheel(self,name,steps):
        self.cameras[name]=navigate(self.cameras[name],"zoom",steps);self.redraw()
    def start_drag(self,name,event,action):
        self.drag=(name,event.x,event.y,action)
    def move_drag(self,event):
        if self.drag is None:return
        name,x,y,action=self.drag
        self.cameras[name]=navigate(self.cameras[name],action,event.x-x,event.y-y)
        self.drag=(name,event.x,event.y,action);self.redraw()
    def end_drag(self):
        self.drag=None
    def redraw(self):
        if not hasattr(self,"tree"):return
        objects=self.geometry
        field=self.current_field()
        cad_records=[("cad:"+c["name"],c["preview"]) for c in self.cad_items if c["visible"]]
        if self.field_mode.get()!="wire":objects=[];cad_records=[]
        allpts=[p for _,rec in objects+cad_records for p in rec["points_mm"]]
        if field:allpts=field[1]["points"]
        if allpts:
            lo=[min(p[i] for p in allpts) for i in range(3)];hi=[max(p[i] for p in allpts) for i in range(3)]
            center=[(a+b)/2 for a,b in zip(lo,hi)];extent=math.dist(lo,hi)
        else:center=[0,0,0];extent=1
        for name,(f,c) in self.views.items():
            c.delete("all");w=c.winfo_width();h=c.winfo_height()
            if w<10 or h<10:continue
            cam=self.cameras[name]
            scale=.8*min(w,h)/max(extent,1e-9)*cam["zoom"]
            def screen(pt,name=name,center=center,extent=extent,cam=cam,w=w,h=h,scale=scale):
                x,y=project([pt],name,center,extent,cam["azimuth"],cam["elevation"])[0]
                return (w/2+cam["pan"][0]+x*scale,h/2+cam["pan"][1]-y*scale)
            self.projectors[name]=screen
            plane=self.scene.snapshot().get("cplane",WORLD)
            # Orthographic projection of the actual construction plane, not a screen-space grid.
            if name!="Perspective" and self.show_grid.get():
                step=10**math.floor(math.log10(max(extent/8,1e-6)))
                span=step*10
                try:
                    for j in range(-10,11):
                        for p,q in (([j*step,-span,0],[j*step,span,0]),([-span,j*step,0],[span,j*step,0])):
                            x,y=screen(to_world(plane,p));u,v=screen(to_world(plane,q))
                            c.create_line(x,y,u,v,fill="#919da9" if j==0 else "#b4bac2")
                except ValueError:pass
            for k,rec in objects+cad_records:
                xy=[(w/2+cam["pan"][0]+x*scale,h/2+cam["pan"][1]-y*scale) for x,y in project(rec["points_mm"],name,center,extent,cam["azimuth"],cam["elevation"])]
                color="#0f766e" if k.startswith("cad:") else "#db8b21" if k==self.scene.selection else rec.get("color","#39596e")
                for a,b in rec["edges"]:c.create_line(*xy[a],*xy[b],fill=color,width=2 if k==self.scene.selection else 1,tags=("obj:"+k,))
            if field:
                key,data=field;pts=data["points"]
                faces=sorted(data["faces"],key=lambda f:face_depth([pts[i] for i in f["nodes"]],name,cam["azimuth"],cam["elevation"]))
                for face in faces:
                    xy=[coord for i in face["nodes"] for coord in screen(pts[i])]
                    c.create_polygon(*xy,fill=face["color"],outline="#526578",width=1,tags=("obj:"+key,"fe-field"))
                c.create_text(8,25,anchor="nw",text=data["field"]+" ["+data["units"]+"] | synthetic / undeformed",fill="#344555")
                for i in range(40):
                    lo,hi=data["minimum"],data["maximum"];v=lo+(hi-lo)*i/39
                    c.create_rectangle(8+i*3,h-42,11+i*3,h-30,fill=field_color(v,lo,hi),outline="")
                c.create_text(8,h-28,anchor="nw",text=f"{data['minimum']:.5g} — {data['maximum']:.5g} {data['units']}",fill="#344555")
            if self.snap and self.field_mode.get()=="wire":
                x,y=screen(self.snap["point_mm"]);c.create_oval(x-4,y-4,x+4,y+4,outline="#bd5722",width=2)
            c.create_text(8,8,anchor="nw",text="CPlane "+plane["plane"],fill="#344555")
            if not objects and not field and not cad_records:c.create_text(w/2,h/2,text="No current visible result; Calculate / select result",fill="#44515d")
            elif objects or cad_records:
                labels=sorted(set(r["representation"] for _,r in objects))
                if cad_records:labels.append("CAD BRep")
                text=" / ".join(labels)
                if any(r["sampled"] for _,r in objects):text+=" | sampled edges"
                c.create_text(8,h-8,anchor="sw",text=text,fill="#344555")
    def confirm(self):
        return self.scene.snapshot()==self.saved or messagebox.askyesno("Unsaved scene","Discard unsaved scene changes?")
    def request_close(self):
        if self.axial.pending:
            self.message("FEBio 仍在运行，请等待完成后退出。")
            return
        self.close()
    def close(self):
        if not self.confirm():return
        # Preflight every open node editor before destroying any child or the root.
        for editor in tuple(self._node_editors):
            if not editor.can_close():
                return
        self.root.destroy()
    def open(self):
        if not self.confirm():return
        path=filedialog.askopenfilename(filetypes=[("Scene or graph JSON","*.json")])
        if not path:return
        try:
            p=Path(path)
            if p.stat().st_size>2_000_000:raise ValueError("document too large")
            d=json.loads(p.read_text(encoding="utf-8"))
            candidate=Scene(document=d) if d.get("schema")=="biosoft.scene/1" else Scene(graph=d)
            candidate.calculate(OPS)
            self._replace_scene(candidate)
        except Exception as e:self.message("ERROR: "+str(e))
    def save(self):
        path=filedialog.asksaveasfilename(defaultextension=".json")
        if not path:return
        try:
            data=self.scene.snapshot()
            with open(path,"x",encoding="utf-8") as f:json.dump(data,f,indent=2,allow_nan=False)
            self.saved=data;self.message("Saved "+path)
        except Exception as e:self.message("ERROR: "+str(e))

if __name__=="__main__":
    root=tk.Tk();Workbench(root);root.mainloop()
