"""Local desktop launcher for candidate design pipelines; no shell execution."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import subprocess,sys,threading,queue
CORE=Path(__file__).resolve().parents[1]
ROOT=CORE.parent

class Studio:
    def __init__(self,root):
        self.root=root
        root.title("BioSoft Studio | V0.3 candidate")
        root.geometry("900x620")
        self.events=queue.Queue()
        self.running=False
        self.input=tk.StringVar(value=str(CORE/"examples/outline_demo.json"))
        self.scale=tk.StringVar(value="1")
        self.thickness=tk.StringVar(value="5")
        self.output=tk.StringVar(value=str(CORE/"outputs/studio"))
        f=ttk.Frame(root,padding=16);f.pack(fill="both",expand=True)
        ttk.Label(f,text="BioSoft | Computational Design Studio",font=("Segoe UI",18)).pack(anchor="w")
        ttk.Label(f,text="Local research candidate — geometry only; not a manufacturing release").pack(anchor="w",pady=8)
        for name,var,browse in (("Outline JSON/SVG/DXF",self.input,lambda:filedialog.askopenfilename(filetypes=[("Outline","*.json *.svg *.dxf")])),("Output folder",self.output,filedialog.askdirectory)):
            row=ttk.Frame(f);row.pack(fill="x",pady=4)
            ttk.Label(row,text=name,width=24).pack(side="left")
            ttk.Entry(row,textvariable=var).pack(side="left",fill="x",expand=True)
            ttk.Button(row,text="Browse",command=lambda v=var,b=browse:self.choose(v,b)).pack(side="left")
        row=ttk.Frame(f);row.pack(fill="x",pady=4)
        for name,var in (("Scale mm/unit",self.scale),("Thickness mm",self.thickness)):
            ttk.Label(row,text=name).pack(side="left",padx=4)
            ttk.Entry(row,textvariable=var,width=9).pack(side="left")
        row=ttk.Frame(f);row.pack(fill="x",pady=12)
        self.buttons=[]
        for title,fn in (("Outline + skeleton",lambda:self.pipeline("outline")),("Tray mold",lambda:self.pipeline("fabrication")),("BR-001 flower",lambda:self.example("BioRobot-Studio","BR-001")),("HB-001 coupon",lambda:self.example("HumanBio-Studio","HB-001"))):
            b=ttk.Button(row,text=title,command=fn);b.pack(side="left",padx=3);self.buttons.append(b)
        self.log=tk.Text(f,wrap="word",height=22);self.log.pack(fill="both",expand=True)
        root.after(100,self.poll)
    def choose(self,var,browse):
        p=browse()
        if p:var.set(p)
    def pipeline(self,kind):
        try:
            scale=float(self.scale.get());thickness=float(self.thickness.get())
            import math
            if not all(math.isfinite(x) and x>0 for x in (scale,thickness)):raise ValueError("positive finite dimensions required")
            src=Path(self.input.get()).resolve()
            if not src.is_file():raise ValueError("input missing")
            out=Path(self.output.get()).resolve()/kind
            self.launch([str(CORE/"tools"/(kind+"_cli.py")),str(src),"--scale-mm",str(scale),"--thickness-mm",str(thickness),"--output",str(out)])
        except Exception as e:messagebox.showerror("Input error",str(e))
    def example(self,repo,case):
        self.launch([str(ROOT/repo/"examples"/case/"generate.py")])
    def launch(self,args):
        if self.running:return
        self.running=True
        for b in self.buttons:b.configure(state="disabled")
        self.log.insert("end","\n=== "+str(args[0])+" ===\n")
        def work():
            try:
                p=subprocess.Popen([sys.executable,"-u",*args],cwd=CORE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace")
                for line in p.stdout:self.events.put(("line",line))
                self.events.put(("done",p.wait()))
            except Exception as e:
                self.events.put(("line",str(e)+"\n"));self.events.put(("done",1))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                k,v=self.events.get_nowait()
                if k=="line":self.log.insert("end",v)
                else:
                    self.log.insert("end",f"Exit code: {v}\n")
                    self.running=False
                    for b in self.buttons:b.configure(state="normal")
                self.log.see("end")
        except queue.Empty:pass
        self.root.after(100,self.poll)

if __name__=="__main__":
    root=tk.Tk();Studio(root);root.mainloop()
