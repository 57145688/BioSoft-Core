"""Shared UI shell for separately installed professional applications.
Each domain supplies its own local task registry; no network or cross-domain imports.
"""
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
import subprocess,sys,threading,queue,os,webbrowser

class ProfessionalStudio:
    def __init__(self,root,title,subtitle,domain_root,tasks):
        self.root=root;self.base=Path(domain_root).resolve();self.tasks=tasks
        self.busy=False;self.events=queue.Queue();self.selected=None;self.viewer=None
        root.title(title+" | Research Preview");root.geometry("1200x760");root.minsize(850,580)
        s=ttk.Style(root);s.theme_use("clam");s.configure(".",font=("Microsoft YaHei UI",10))
        s.configure("TButton",padding=7);s.configure("Treeview",rowheight=32)
        nav=tk.Frame(root,bg="#213247");nav.pack(fill="x")
        tk.Label(nav,text=title,font=("Segoe UI",22,"bold"),bg="#213247",fg="white").pack(anchor="w",padx=18,pady=(12,0))
        tk.Label(nav,text=subtitle,bg="#213247",fg="#bcd2e1").pack(anchor="w",padx=20,pady=(0,12))
        bar=tk.Menu(root);m=tk.Menu(bar,tearoff=False);m.add_command(label="打开成果目录",command=self.open_output);m.add_command(label="查看本地三维成果",command=self.view_result);m.add_separator();m.add_command(label="退出",command=self.close);bar.add_cascade(label="文件",menu=m)
        m=tk.Menu(bar,tearoff=False);m.add_command(label="运行选中任务",command=self.run);bar.add_cascade(label="计算",menu=m)
        m=tk.Menu(bar,tearoff=False);m.add_command(label="关于",command=lambda:messagebox.showinfo(title,"独立专业研发预览版；非制造或临床放行"));bar.add_cascade(label="帮助",menu=m);root.configure(menu=bar)
        pane=ttk.Panedwindow(root,orient="horizontal");pane.pack(fill="both",expand=True,padx=12,pady=12)
        left=ttk.Frame(pane,padding=8);right=ttk.Frame(pane,padding=14);pane.add(left,weight=1);pane.add(right,weight=3)
        ttk.Label(left,text="专业设计工作区",font=("Microsoft YaHei UI",12,"bold")).pack(anchor="w",pady=(0,8))
        self.tree=ttk.Treeview(left,show="tree",selectmode="browse");self.tree.pack(fill="both",expand=True)
        groups={}
        for key,task in tasks.items():
            group=task["group"]
            if group not in groups:
                groups[group]="group_"+str(len(groups));self.tree.insert("","end",iid=groups[group],text=group,open=True)
            self.tree.insert(groups[group],"end",iid=key,text=task["label"])
        self.tree.bind("<<TreeviewSelect>>",lambda e:self.select(self.tree.selection()))
        self.heading=tk.StringVar(value="选择专业任务");self.description=tk.StringVar();self.status=tk.StringVar(value="就绪")
        ttk.Label(right,textvariable=self.heading,font=("Microsoft YaHei UI",18,"bold")).pack(anchor="w")
        ttk.Label(right,textvariable=self.description,wraplength=560).pack(anchor="w",pady=12)
        row=ttk.Frame(right);row.pack(fill="x")
        self.go=ttk.Button(row,text="运行设计 / 计算",command=self.run);self.go.pack(side="left")
        ttk.Button(row,text="打开成果目录",command=self.open_output).pack(side="left",padx=8)
        ttk.Button(row,text="三维成果",command=self.view_result).pack(side="left",padx=4)
        self.info=tk.StringVar();ttk.Label(right,textvariable=self.info,wraplength=680).pack(anchor="w",pady=(14,0))
        ttk.Label(right,text="任务步骤 / 本地计算日志",font=("Microsoft YaHei UI",10,"bold")).pack(anchor="w",pady=(12,2))
        self.progress=ttk.Progressbar(right,mode="indeterminate");self.progress.pack(fill="x",pady=12)
        self.log=tk.Text(right,bg="#152231",fg="#dce9f4",font=("Consolas",10),wrap="word",height=18);self.log.pack(fill="both",expand=True)
        ttk.Label(root,textvariable=self.status).pack(anchor="w",padx=12,pady=(0,8))
        root.protocol("WM_DELETE_WINDOW",self.close);root.after(100,self.poll)
        first=next(iter(tasks));self.tree.selection_set(first);self.select((first,))
    def select(self,selection):
        if self.busy or not selection or selection[0] not in self.tasks:return
        self.selected=selection[0];task=self.tasks[self.selected]
        self.heading.set(task["label"]);self.description.set(task["description"])
        self.info.set("成果目录： "+task["output"]+"  |  计算步骤："+str(len(task["steps"])))
        self.log.delete("1.0","end")
        self.log.insert("end","READY — 尚未执行本次任务\n\n"+"\n".join(f"{i+1:02d}  {a[0]}" for i,a in enumerate(task["steps"]))+"\n")
    def open_output(self):
        if not self.selected:return
        p=(self.base/self.tasks[self.selected]["output"]).resolve()
        if not p.is_dir():messagebox.showinfo("成果目录","请先成功完成计算");return
        if os.name=="nt":os.startfile(str(p))
        else:webbrowser.open(p.as_uri())
    def view_result(self):
        if not self.selected:return
        p=(self.base/self.tasks[self.selected]["output"]).resolve()
        core=Path(__file__).resolve().parent
        try:
            from biosoft_result_index import inventory
            inventory(p)
            if not (core/"viewer/node_modules/three/package.json").is_file():raise ValueError("请先安装本地三维依赖 Setup_Viewer.ps1")
            if self.viewer is not None and self.viewer.poll() is None:self.viewer.terminate();self.viewer.wait(timeout=3)
            self.viewer=subprocess.Popen([sys.executable,str(core/"tools/result_viewer.py"),str(p)],cwd=core,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.root.after(1000,self.check_viewer)
        except Exception as e:messagebox.showerror("成果查看",str(e))
    def check_viewer(self):
        if self.viewer is None or self.viewer.poll() is not None:messagebox.showerror("成果查看","启动失败，请检查端口8767");return
        webbrowser.open("http://127.0.0.1:8767/")
    def run(self):
        if self.busy or self.selected is None:return
        task=self.tasks[self.selected];self.busy=True;self.go.configure(state="disabled");self.progress.start(12);self.status.set("计算中")
        def work():
            try:
                for args in task["steps"]:
                    script=(self.base/args[0]).resolve()
                    if not script.is_relative_to(self.base) or not script.is_file():raise ValueError("missing local task script")
                    self.events.put(("line","\n=== "+script.name+" ===\n"))
                    with subprocess.Popen([sys.executable,"-u",str(script),*args[1:]],cwd=self.base,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace") as p:
                        for line in p.stdout:self.events.put(("line",line))
                        code=p.wait()
                    if code:raise RuntimeError("task failed: "+str(code))
                self.events.put(("done",0))
            except Exception as e:self.events.put(("line",str(e)+"\n"));self.events.put(("done",1))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="line":self.log.insert("end",value);self.log.see("end")
                else:
                    self.busy=False;self.progress.stop();self.go.configure(state="normal");self.status.set("计算完成" if value==0 else "计算失败 · 查看日志")
        except queue.Empty:pass
        self.root.after(100,self.poll)
    def close(self):
        if self.busy:messagebox.showinfo("任务运行中","请等待当前任务完成");return
        if self.viewer is not None and self.viewer.poll() is None:self.viewer.terminate()
        self.root.destroy()
