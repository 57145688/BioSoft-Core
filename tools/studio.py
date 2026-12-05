"""Professional-style local research workspace; explicit script dispatch."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import subprocess, sys, threading, queue, math, os, webbrowser, datetime
CORE=Path(__file__).resolve().parents[1]
ROOT=CORE.parent
sys.path.insert(0,str(CORE))
import biosoft_workspace as workspace
from node_editor import NodeEditor
from material_lab import MaterialLab
from recipe_lab import RecipeLab
import json
BG="#e9eef4"; NAV="#213247"; INK="#182b40"; ACC="#166b91"
class Studio:
    def __init__(self,root):
        self.root=root; root.title("BioSoft Design Studio | V0.5 Preview")
        root.geometry("1280x800");root.minsize(940,650)
        self.events=queue.Queue();self.running=False;self.viewer=None
        self.result_viewer=None;self.last_result=None;self.pending_result=None
        self.input=tk.StringVar(value=str(CORE/"examples/outline_demo.json"))
        self.graph=tk.StringVar(value=str(CORE/"examples/design_graph_demo.json"))
        self.output=tk.StringVar(value=str(CORE/"outputs/studio"))
        self.scale=tk.StringVar(value="1");self.thickness=tk.StringVar(value="5")
        self.status=tk.StringVar(value="就绪");self.task=tk.StringVar(value="无运行任务")
        self.buttons=[]
        self.project_path=None; self.saved_state=None; self.recents=[]
        self.recent_file=Path.home()/'.biosoft'/'recent.json'
        try:
            entries=json.loads(self.recent_file.read_text(encoding='utf-8'))
            if isinstance(entries,list):self.recents=[x for x in entries if isinstance(x,str)][:10]
        except (OSError,ValueError):pass
        style=ttk.Style(root);style.theme_use("clam")
        style.configure(".",font=("Microsoft YaHei UI",10))
        style.configure("TFrame",background=BG);style.configure("TLabel",background=BG,foreground=INK)
        style.configure("TButton",padding=(10,7));style.configure("Accent.TButton",background=ACC,foreground="white")
        style.map("Accent.TButton",background=[("disabled","#8297a5"),("active","#125779")])
        style.configure("Treeview",rowheight=29);style.configure("Treeview.Heading",font=("Microsoft YaHei UI",10,"bold"))
        root.configure(bg=BG); self.menus()
        header=tk.Frame(root,bg=NAV,height=66);header.pack(fill="x");header.pack_propagate(False)
        tk.Label(header,text="BioSoft",font=("Segoe UI",23,"bold"),fg="white",bg=NAV).pack(side="left",padx=(20,12))
        tk.Label(header,text="DESIGN STUDIO  /  工程设计工作台",font=("Microsoft YaHei UI",11),fg="#d1e1ef",bg=NAV).pack(side="left")
        tk.Label(header,text="V0.5  ·  RESEARCH PREVIEW",fg="#a7c6dc",bg=NAV).pack(side="right",padx=20)
        bar=ttk.Frame(root,padding=(12,7));bar.pack(fill="x")
        for label,fn in [("打开轮廓",self.open_outline),("打开设计图",self.open_graph),("执行设计图",self.run_graph),("三维查看",self.open_viewer),("运行测试",self.qa),("输出目录",self.open_output)]:
            self.button(bar,label,fn,accent=label=="执行设计图").pack(side="left",padx=3)
        pane=ttk.Panedwindow(root,orient="horizontal");pane.pack(fill="both",expand=True,padx=12,pady=(0,8))
        left=ttk.Frame(pane,padding=8);center=ttk.Frame(pane,padding=8);right=ttk.Frame(pane,padding=8)
        pane.add(left,weight=1);pane.add(center,weight=4);pane.add(right,weight=2)
        ttk.Label(left,text="工程导航",font=("Microsoft YaHei UI",12,"bold")).pack(anchor="w",pady=(0,8))
        tree=ttk.Treeview(left,show="tree",selectmode="browse",height=18);tree.pack(fill="both",expand=True)
        self.nav={}
        for parent,title,items in [("core","公共计算内核",[("outline","轮廓与骨架"),("fabrication","模具设计"),("graph","节点设计图")]),("robot","BioRobot Studio",[("br","BR-001 仿生花"),("br2","BR-002 仿生章鱼腕")]),("human","HumanBio Studio · 本地",[("hb","HB-001 合成试样")]),("review","校核与结果",[("qa","自动回归测试"),("view","三维查看器"),("out","输出目录")])]:
            tree.insert("","end",iid=parent,text=title,open=True)
            for key,label in items:tree.insert(parent,"end",iid=key,text=label)
        self.nav={"outline":lambda:self.tabs.select(self.design_tab),"fabrication":lambda:self.tabs.select(self.design_tab),"graph":lambda:self.tabs.select(self.graph_tab),"br":lambda:self.example("BioRobot-Studio","BR-001"),"br2":lambda:self.example("BioRobot-Studio","BR-002"),"hb":lambda:self.example("HumanBio-Studio","HB-001"),"qa":self.qa,"view":self.open_viewer,"out":self.open_output}
        tree.bind("<Double-1>",lambda e:self.navigate(tree.selection()))
        ttk.Label(left,text="双击打开工作区或运行任务").pack(anchor="w",pady=8)
        self.tabs=ttk.Notebook(center);self.tabs.pack(fill="both",expand=True)
        self.design_tab=ttk.Frame(self.tabs,padding=18);self.graph_tab=ttk.Frame(self.tabs,padding=18);examples=ttk.Frame(self.tabs,padding=18)
        home=ttk.Frame(self.tabs,padding=18);self.tabs.add(home,text="  开始  ");
        self.heading(home,"欢迎使用 BioSoft","本地工程设计工作台 · 研发预览版")
        self.button(home,"新建工作区",self.new_project,True).pack(anchor="w",pady=5)
        self.button(home,"打开工作区",self.open_project).pack(anchor="w",pady=5)
        ttk.Label(home,text="最近工作区").pack(anchor="w",pady=(15,5))
        self.recent_list=tk.Listbox(home,height=7);self.recent_list.pack(fill="x")
        self.recent_list.bind("<Double-1>",lambda e:self.open_recent())
        self.refresh_recent()
        self.tabs.add(self.design_tab,text="  几何与制造  ");self.tabs.add(self.graph_tab,text="  节点设计  ");self.tabs.add(examples,text="  专业算例  ")
        self.heading(self.design_tab,"几何与制造","导入闭合轮廓，生成实体、骨架及铸造试样工具。")
        self.field(self.design_tab,"轮廓文件",self.input,self.open_outline)
        self.field(self.design_tab,"单位比例 · mm / unit",self.scale)
        self.field(self.design_tab,"实体厚度 · mm",self.thickness)
        self.button(self.design_tab,"生成轮廓与骨架",lambda:self.pipeline("outline"),True).pack(anchor="w",pady=8)
        self.button(self.design_tab,"生成凹模与平盖",lambda:self.pipeline("fabrication")).pack(anchor="w")
        self.heading(self.graph_tab,"节点设计执行","通过已注册操作执行 JSON 设计图，输出各节点结果及指纹。")
        self.field(self.graph_tab,"设计图 JSON",self.graph,self.open_graph)
        self.button(self.graph_tab,"执行设计图",self.run_graph,True).pack(anchor="w",pady=8)
        self.button(self.graph_tab,"打开可视化节点编辑器",self.edit_graph).pack(anchor="w",pady=5)
        ttk.Label(self.graph_tab,text="节点可拖动，连接通过类型化端口选择；求解器联调尚未集成。",wraplength=420).pack(anchor="w",pady=10)
        self.heading(examples,"专业算例","调用独立仓库的本地生成脚本。")
        self.button(examples,"BR-001  五瓣仿生花",lambda:self.example("BioRobot-Studio","BR-001")).pack(anchor="w",pady=8)
        self.button(examples,"BR-002  仿生章鱼腕",lambda:self.example("BioRobot-Studio","BR-002")).pack(anchor="w",pady=8)
        self.button(examples,"HB-001  分层合成试样",lambda:self.example("HumanBio-Studio","HB-001")).pack(anchor="w",pady=8)
        ttk.Label(examples,text="私有模型仅在本机生成；网页查看器默认不开放私有模型。",wraplength=400).pack(anchor="w",pady=8)
        ttk.Label(right,text="项目属性",font=("Microsoft YaHei UI",12,"bold")).pack(anchor="w",pady=(0,10))
        for k,v in [("计算环境","本地 Python"),("CAD 长度单位","mm"),("GLB 长度单位","m"),("发布状态","研发候选版"),("制造放行","未放行")]:
            ttk.Label(right,text=k).pack(anchor="w",pady=(8,0));ttk.Label(right,text=v,font=("Microsoft YaHei UI",10,"bold")).pack(anchor="w")
        self.field(right,"输出根目录",self.output,self.choose_output)
        ttk.Separator(right).pack(fill="x",pady=12)
        ttk.Label(right,text="当前任务").pack(anchor="w");ttk.Label(right,textvariable=self.task,wraplength=220).pack(anchor="w",pady=5)
        self.progress=ttk.Progressbar(right,mode="indeterminate");self.progress.pack(fill="x",pady=8)
        logframe=ttk.Frame(root,padding=(12,0,12,8));logframe.pack(fill="x")
        row=ttk.Frame(logframe);row.pack(fill="x")
        ttk.Label(row,text="计算消息 / Output",font=("Microsoft YaHei UI",10,"bold")).pack(side="left")
        ttk.Button(row,text="清空",command=lambda:self.log.delete("1.0","end")).pack(side="right")
        self.log=tk.Text(logframe,height=7,bg="#152231",fg="#dbe8f2",insertbackground="white",font=("Consolas",10),wrap="word",relief="flat",padx=10,pady=6)
        self.log.pack(fill="x");self.log.insert("end","BioSoft Design Studio ready. Research preview; no manufacturing release.\n")
        status=ttk.Frame(root,padding=(14,5));status.pack(fill="x")
        ttk.Label(status,textvariable=self.status).pack(side="left");ttk.Label(status,text="LOCAL  |  mm / m  |  PREVIEW").pack(side="right")
        root.bind("<Control-o>",lambda e:self.open_project());root.bind("<Control-s>",lambda e:self.save_project());root.bind("<Control-n>",lambda e:self.new_project());root.bind("<F5>",lambda e:self.run_graph())
        self.saved_state=self.snapshot()
        root.protocol("WM_DELETE_WINDOW",self.close);root.after(100,self.poll)
    def heading(self,parent,title,desc):
        ttk.Label(parent,text=title,font=("Microsoft YaHei UI",19,"bold")).pack(anchor="w")
        ttk.Label(parent,text=desc,wraplength=500).pack(anchor="w",pady=(5,20))
    def field(self,parent,label,var,browse=None):
        ttk.Label(parent,text=label).pack(anchor="w",pady=(8,3))
        row=ttk.Frame(parent);row.pack(fill="x")
        ttk.Entry(row,textvariable=var).pack(side="left",fill="x",expand=True)
        if browse:ttk.Button(row,text="浏览",command=browse).pack(side="left",padx=(4,0))
    def button(self,parent,label,fn,accent=False):
        b=ttk.Button(parent,text=label,command=fn,style="Accent.TButton" if accent else "TButton")
        self.buttons.append(b);return b
    def menus(self):
        bar=tk.Menu(self.root)
        groups=[("文件",[("新建工作区  Ctrl+N",self.new_project),("打开工作区  Ctrl+O",self.open_project),("保存工作区  Ctrl+S",self.save_project),("另存为",lambda:self.save_project(True)),("导出便携工程",self.export_archive),("恢复便携工程",self.restore_archive),("导入轮廓",self.open_outline),("打开设计图",self.open_graph),("选择输出目录",self.choose_output),("退出",self.close)]),
                ("设计",[("轮廓与骨架",lambda:self.pipeline("outline")),("执行设计图  F5",self.run_graph),("可视化节点编辑器",self.edit_graph)]),
                ("材料",[("材料试样与拟合",self.open_material_lab),("多硬度硅胶配方",lambda:RecipeLab(self.root))]),
                ("制造",[("凹模与平盖",lambda:self.pipeline("fabrication"))]),
                ("专业",[("BR-001",lambda:self.example("BioRobot-Studio","BR-001")),("BR-002 仿生章鱼腕",lambda:self.example("BioRobot-Studio","BR-002")),("HB-001",lambda:self.example("HumanBio-Studio","HB-001"))]),
                ("查看",[("公开算例三维查看",self.open_viewer),("查看最近计算结果",self.view_last_result),("打开结果目录进行三维查看",self.choose_result),("输出目录",self.open_output)]),
                ("工具",[("自动回归测试",self.qa)]),
                ("帮助",[("关于",lambda:messagebox.showinfo("关于 BioSoft","BioSoft Design Studio V0.5 Preview\n本地研发候选版；非正式制造放行。"))])]
        for name,items in groups:
            m=tk.Menu(bar,tearoff=False)
            for label,fn in items:m.add_command(label=label,command=fn)
            bar.add_cascade(label=name,menu=m)
        self.root.config(menu=bar)
    def snapshot(self):
        return dict(version=1,outline=self.input.get(),graph=self.graph.get(),
                    output=self.output.get(),scale=float(self.scale.get()),thickness=float(self.thickness.get()))
    def dirty(self):
        try:return self.snapshot()!=self.saved_state
        except ValueError:return True
    def confirm_change(self):
        if self.running:
            messagebox.showinfo("任务运行中","当前任务结束后再切换工作区");return False
        if not self.dirty():return True
        ans=messagebox.askyesnocancel("未保存的修改","保存当前工作区设置？")
        if ans is None:return False
        return self.save_project() if ans else True
    def apply(self,data):
        for name,key in (("input","outline"),("graph","graph"),("output","output"),("scale","scale"),("thickness","thickness")):
            getattr(self,name).set(str(data[key]))
        self.saved_state=self.snapshot();self.last_result=None
    def refresh_recent(self):
        if hasattr(self,"recent_list"):
            self.recent_list.delete(0,"end")
            for p in self.recents:self.recent_list.insert("end",p)
    def remember(self,p):
        self.recents=workspace.recent(p,self.recents)
        self.refresh_recent()
        try:
            self.recent_file.parent.mkdir(parents=True,exist_ok=True)
            self.recent_file.write_text(json.dumps(self.recents,ensure_ascii=False),encoding="utf-8")
        except OSError:pass
    def new_project(self):
        if not self.confirm_change():return
        self.project_path=None
        self.apply(dict(version=1,outline=str(CORE/"examples/outline_demo.json"),
                        graph=str(CORE/"examples/design_graph_demo.json"),
                        output=str(CORE/"outputs/studio"),scale=1,thickness=5))
        self.root.title("BioSoft Design Studio | 未命名工作区")
        self.tabs.select(self.design_tab)
    def open_recent(self):
        sel=self.recent_list.curselection()
        if sel:self.open_project(self.recents[sel[0]])
    def open_project(self,path=None):
        if not self.confirm_change():return
        p=path or filedialog.askopenfilename(filetypes=[("BioSoft workspace","*.biosoft")])
        if not p:return
        try:
            data=workspace.load(p)
            self.apply(data);self.project_path=Path(p).resolve()
            self.remember(p);self.root.title("BioSoft Design Studio | "+self.project_path.name)
            self.tabs.select(self.design_tab)
        except Exception as e:messagebox.showerror("打开工作区失败",str(e))
    def save_project(self,as_new=False):
        try:
            data=self.snapshot()
            workspace.validate(data)
            p=None if as_new else self.project_path
            if p is None:p=filedialog.asksaveasfilename(defaultextension=".biosoft",filetypes=[("BioSoft workspace","*.biosoft")])
            if not p:return False
            self.project_path=workspace.save(p,data).resolve()
            self.saved_state=data;self.remember(p)
            self.root.title("BioSoft Design Studio | "+self.project_path.name)
            self.status.set("工作区已保存");return True
        except Exception as e:messagebox.showerror("保存失败",str(e));return False
    def export_archive(self):
        from biosoft_project_archive import export_project
        try:
            data=self.snapshot()
            if not messagebox.askyesno("导出工程","归档将包含以下两个本地输入文件：\n"+data["outline"]+"\n"+data["graph"]+"\n不包含计算输出，且不会上传。"):return
            p=filedialog.asksaveasfilename(defaultextension=".biosoftz",filetypes=[("BioSoft portable project","*.biosoftz")])
            if p:export_project(data,p);self.status.set("便携工程已导出")
        except Exception as e:messagebox.showerror("归档失败",str(e))
    def restore_archive(self):
        from biosoft_project_archive import restore_project
        if not self.confirm_change():return
        src=filedialog.askopenfilename(filetypes=[("BioSoft portable project","*.biosoftz")])
        if not src:return
        parent=filedialog.askdirectory(title="选择恢复工程的父目录（将创建新目录）")
        if not parent:return
        try:
            dest=Path(parent)/(Path(src).stem+"-restored")
            p=restore_project(src,dest)
            self.apply(workspace.load(p));self.project_path=p;self.remember(p)
            self.root.title("BioSoft Design Studio | "+p.name)
            self.tabs.select(self.design_tab);self.status.set("已恢复便携工程")
        except Exception as e:messagebox.showerror("恢复失败",str(e))
    def navigate(self,selection):
        if selection and selection[0] in self.nav:self.nav[selection[0]]()
    def open_outline(self):
        p=filedialog.askopenfilename(filetypes=[("轮廓文件","*.json *.svg *.dxf")])
        if p:self.input.set(p)
    def open_graph(self):
        p=filedialog.askopenfilename(filetypes=[("JSON","*.json")])
        if p:self.graph.set(p)
    def choose_output(self):
        p=filedialog.askdirectory()
        if p:self.output.set(p)
    def fresh(self,kind):
        return Path(self.output.get()).resolve()/(kind+"-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    def pipeline(self,kind):
        try:
            scale,thickness=float(self.scale.get()),float(self.thickness.get())
            if not all(math.isfinite(x) and x>0 for x in (scale,thickness)):raise ValueError("参数必须为有限正数")
            src=Path(self.input.get()).resolve()
            if not src.is_file():raise ValueError("轮廓文件不存在")
            out=self.fresh(kind)
            self.launch([str(CORE/"tools"/(kind+"_cli.py")),str(src),"--scale-mm",str(scale),"--thickness-mm",str(thickness),"--output",str(out)],kind,out)
        except Exception as e:messagebox.showerror("输入错误",str(e))
    def edit_graph(self):
        if self.running:return
        editor=None
        try:
            editor=NodeEditor(self.root,self.graph.get(),self.graph.set)
        except Exception as e:
            messagebox.showerror("节点编辑器",str(e))
    def run_graph(self):
        src=Path(self.graph.get()).resolve()
        if not src.is_file():messagebox.showerror("输入错误","设计图不存在");return
        out=self.fresh("graph")
        self.launch([str(CORE/"tools/design_cli.py"),str(src),"--output",str(out)],"设计图",out)
    def example(self,repo,case):
        p=ROOT/repo/"examples"/case/"generate.py"
        if not p.is_file():messagebox.showerror("缺少专业仓库",str(p));return
        self.launch([str(p)],case,p.parent/"outputs")
    def qa(self):self.launch(["-m","unittest","discover","-s","tests","-v"],"自动回归")
    def open_output(self):
        p=Path(self.output.get()).resolve();p.mkdir(parents=True,exist_ok=True)
        try:
            if os.name=="nt":os.startfile(str(p))
            else:webbrowser.open(p.as_uri())
        except Exception as e:messagebox.showerror("打开目录失败",str(e))
    def open_viewer(self):
        if self.viewer is None or self.viewer.poll() is not None:
            try:self.viewer=subprocess.Popen([sys.executable,str(CORE/"tools/serve_viewer.py")],cwd=CORE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except OSError as e:messagebox.showerror("查看器启动失败",str(e));return
        self.root.after(800,self.check_viewer)
    def check_viewer(self):
        if self.viewer is None or self.viewer.poll() is not None:messagebox.showerror("查看器","启动失败，请检查端口8766");return
        webbrowser.open("http://127.0.0.1:8766/")
    def open_material_lab(self):
        MaterialLab(self.root)
    def choose_result(self):
        p=filedialog.askdirectory(title="选择本地计算结果目录")
        if p:self.open_result(p)
    def view_last_result(self):
        if self.last_result is None:messagebox.showinfo("结果查看","尚无本次会话成功的计算结果");return
        self.open_result(self.last_result)
    def open_result(self,p):
        from biosoft_result_index import inventory
        try:
            if not (CORE/"viewer/node_modules/three/package.json").is_file():raise ValueError("请先运行 Setup_Viewer.ps1 安装本地三维库")
            inventory(p)
            if self.result_viewer is not None and self.result_viewer.poll() is None:
                self.result_viewer.terminate();self.result_viewer.wait(timeout=3)
            self.result_viewer=subprocess.Popen([sys.executable,str(CORE/"tools/result_viewer.py"),str(p)],cwd=CORE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.root.after(1000,self.check_result_viewer)
        except Exception as e:messagebox.showerror("结果查看失败",str(e))
    def check_result_viewer(self):
        if self.result_viewer is None or self.result_viewer.poll() is not None:messagebox.showerror("结果查看器","启动失败，请检查本地依赖和端口8767");return
        webbrowser.open("http://127.0.0.1:8767/")
    def launch(self,args,label,result=None):
        if self.running:messagebox.showinfo("任务运行中","请等待当前任务结束");return
        self.pending_result=result;self.running=True;self.status.set("运行中");self.task.set(label);self.progress.start(12)
        for b in self.buttons:b.configure(state="disabled")
        self.log.insert("end","\n=== "+label+" ===\n")
        def work():
            try:
                with subprocess.Popen([sys.executable,"-u",*args],cwd=CORE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace") as p:
                    for line in p.stdout:self.events.put(("line",line))
                    self.events.put(("done",p.wait()))
            except Exception as e:self.events.put(("line",str(e)+"\n"));self.events.put(("done",1))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                k,v=self.events.get_nowait()
                if k=="line":self.log.insert("end",v)
                else:
                    self.log.insert("end",f"Exit code: {v}\n");self.running=False
                    self.progress.stop();self.status.set("任务完成" if v==0 else "任务失败 · 查看日志")
                    if v==0 and self.pending_result is not None:self.last_result=self.pending_result
                    self.pending_result=None
                    for b in self.buttons:b.configure(state="normal")
                self.log.see("end")
        except queue.Empty:pass
        self.root.after(100,self.poll)
    def close(self):
        if self.running:messagebox.showinfo("任务运行中","请等待计算完成后退出");return
        if not self.confirm_change():return
        if self.viewer is not None and self.viewer.poll() is None:self.viewer.terminate()
        if self.result_viewer is not None and self.result_viewer.poll() is None:self.result_viewer.terminate()
        self.root.destroy()
if __name__=="__main__":
    root=tk.Tk();Studio(root);root.mainloop()
