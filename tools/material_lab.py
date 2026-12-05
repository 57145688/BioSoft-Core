"""Local material reference workbench; synthetic uniaxial curves only."""
import json,math
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from biosoft_coupon_solver import solve_displacement_coupon
from biosoft_materials import fit_neo_hookean

class MaterialLab(tk.Toplevel):
    def __init__(self,parent):
        super().__init__(parent);self.title("BioSoft | 材料与解析试样");self.geometry("850x600");self.minsize(700,480)
        self.values={k:tk.StringVar(value=v) for k,v in (("mu","25"),("length","100"),("area","100"),("stretch","2"))}
        self.result=None
        panel=ttk.Frame(self,padding=14);panel.pack(side="left",fill="y")
        ttk.Label(panel,text="解析材料实验室",font=("Segoe UI",16,"bold")).pack(anchor="w")
        for key,label in (("mu","剪切模量 kPa"),("length","初始长度 mm"),("area","初始截面积 mm²"),("stretch","最大拉伸比 1–3")):
            ttk.Label(panel,text=label).pack(anchor="w",pady=(10,2));ttk.Entry(panel,textvariable=self.values[key],width=18).pack(anchor="w")
        ttk.Button(panel,text="计算参考曲线",command=self.calculate).pack(fill="x",pady=8)
        ttk.Button(panel,text="导入试样数据拟合",command=self.fit).pack(fill="x")
        ttk.Button(panel,text="导出结果 JSON",command=self.save).pack(fill="x",pady=8)
        ttk.Label(panel,text="合成试样参考模型，非有限元、非材料放行。",wraplength=190).pack(anchor="w",pady=10)
        content=ttk.Frame(self,padding=14);content.pack(side="right",fill="both",expand=True)
        self.canvas=tk.Canvas(content,bg="#fff",highlightthickness=1,highlightbackground="#a0b3c0");self.canvas.pack(fill="both",expand=True)
        self.summary=tk.StringVar(value="等待计算");ttk.Label(content,textvariable=self.summary,wraplength=470).pack(anchor="w",pady=8)
        self.canvas.bind("<Configure>",lambda e:self.draw());self.calculate()
    def calculate(self):
        try:
            mu,L,A,lam=(float(self.values[k].get()) for k in ("mu","length","area","stretch"))
            if not all(math.isfinite(x) and x>0 for x in (mu,L,A)) or not 1<lam<=3:raise ValueError("invalid parameters")
            rows=[solve_displacement_coupon(L,A,mu*1000,L*(lam-1)*i/40) for i in range(41)]
            self.result={"scope":"synthetic homogeneous coupon only","shear_pa":mu*1000,"length_mm":L,"area_mm2":A,"results":rows}
            self.summary.set(f"最大反力 {rows[-1]['reaction_n']:.4g} N  |  名义应力 {rows[-1]['nominal_stress_pa']/1000:.4g} kPa")
            self.draw()
        except Exception as e:messagebox.showerror("材料计算",str(e),parent=self)
    def draw(self):
        c=self.canvas;c.delete("all")
        if not self.result:return
        w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<100:return
        rows=self.result["results"]; xmax=rows[-1]["stretch"]-1;ymax=max(x["nominal_stress_pa"] for x in rows)
        left,top,right,bottom=60,30,w-20,h-42
        for i in range(6):
            y=bottom-(bottom-top)*i/5
            c.create_line(left,y,right,y,fill="#d8e2e9");c.create_text(left-6,y,text=f"{ymax*i/5000:.2g}",anchor="e",fill="#435a6b")
        c.create_line(left,top,left,bottom,right,bottom,fill="#213247",width=2)
        c.create_text(left,12,text="名义应力 (kPa)",anchor="w",fill="#213247")
        c.create_text((left+right)/2,h-12,text="工程应变",fill="#213247")
        pts=[]
        for row in rows:pts.extend((left+(right-left)*(row["stretch"]-1)/xmax,bottom-(bottom-top)*row["nominal_stress_pa"]/ymax))
        c.create_line(*pts,fill="#166b91",width=3)
    def fit(self):
        p=filedialog.askopenfilename(parent=self,filetypes=[("JSON samples","*.json")])
        if not p:return
        try:
            if Path(p).stat().st_size>1_000_000:raise ValueError("input too large")
            r=fit_neo_hookean(json.loads(Path(p).read_text(encoding="utf-8"))["samples"])
            self.values["mu"].set(str(r["shear_pa"]/1000));self.calculate()
            self.summary.set(self.summary.get()+f" | 拟合 RMSE {r['rmse_pa']:.4g} Pa")
            if self.result and self.result["shear_pa"]==r["shear_pa"]:self.result["fit"]=r
        except Exception as e:messagebox.showerror("拟合失败",str(e),parent=self)
    def save(self):
        if not self.result:return
        p=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("JSON","*.json")])
        if p:
            try:Path(p).write_text(json.dumps(self.result,indent=2,allow_nan=False),encoding="utf-8")
            except Exception as e:messagebox.showerror("导出失败",str(e),parent=self)
