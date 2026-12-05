"""Desktop silicone recipe workbench, using the same Core functions as the graph."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import json,webbrowser
from pathlib import Path
from biosoft_recipe import catalog,recipe,dual_recipe

class RecipeLab(tk.Toplevel):
    def __init__(self,parent,on_insert=None):
        super().__init__(parent);self.title("BioSoft | 多材料配方实验室");self.geometry("900x680")
        self.on_insert=on_insert;self.result=None;self.command=None
        self.grades=catalog()
        top=ttk.Frame(self,padding=12);top.pack(fill="x")
        ttk.Label(top,text="多硬度硅胶 / 材料配方",font=("Segoe UI",16,"bold")).pack(anchor="w")
        ttk.Label(top,text="研发试样 · 厂家参考值 · 不作为人体接触或制造放行",wraplength=800).pack(anchor="w")
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill="x",padx=12)
        single=ttk.Frame(self.tabs,padding=8);dual=ttk.Frame(self.tabs,padding=8);self.tabs.add(single,text="单材料配方");self.tabs.add(dual,text="双材料用量")
        self.grade=tk.StringVar(value="ds10");self.mass=tk.StringVar(value="100");self.additive=tk.StringVar(value="0")
        self.inner=tk.StringVar(value="ds10");self.outer=tk.StringVar(value="ef30")
        self.iv=tk.StringVar(value="60000");self.ov=tk.StringVar(value="40000");self.allowance=tk.StringVar(value="5")
        self.field(single,0,"材料牌号",self.grade,list(self.grades));self.field(single,1,"批次总质量 g",self.mass)
        self.field(single,2,"Slacker / B 重量比 (仅 ds10)",self.additive,["0","0.5","1","1.5","2"])
        ttk.Button(single,text="计算单材料",command=lambda:self.calculate("single")).grid(row=3,column=1,sticky="ew",pady=5)
        self.field(dual,0,"内芯牌号",self.inner,list(self.grades));self.field(dual,1,"外层牌号",self.outer,list(self.grades))
        self.field(dual,2,"内芯净体积 mm³",self.iv);self.field(dual,3,"外层净体积 mm³",self.ov)
        self.field(dual,4,"备料余量 %",self.allowance)
        ttk.Button(dual,text="计算双材料",command=lambda:self.calculate("dual")).grid(row=5,column=1,sticky="ew",pady=5)
        bar=ttk.Frame(self,padding=8);bar.pack(fill="x",padx=8)
        for label,fn in (("材料目录",self.show_catalog),("采购搜索",self.buy),("导出 JSON",self.export)):
            ttk.Button(bar,text=label,command=fn).pack(side="left",padx=3)
        if on_insert:ttk.Button(bar,text="添加到设计图",command=self.insert).pack(side="left",padx=3)
        self.out=tk.Text(self,wrap="word",font=("Consolas",10),height=18);self.out.pack(fill="both",expand=True,padx=12,pady=(0,12))
        self.show_catalog()
    def field(self,parent,row,label,var,values=None):
        ttk.Label(parent,text=label).grid(row=row,column=0,sticky="w",padx=4,pady=3)
        w=ttk.Combobox(parent,textvariable=var,values=values,state="readonly",width=28) if values else ttk.Entry(parent,textvariable=var,width=30)
        w.grid(row=row,column=1,sticky="ew",padx=4,pady=3)
    def show(self,s):
        self.out.configure(state="normal");self.out.delete("1.0","end");self.out.insert("end",s);self.out.configure(state="disabled")
    def show_catalog(self):
        self.result=None;self.command=None
        self.show("\n".join(f'{k}: {v["name"]} | Shore {v["shore_scale"]} {v["shore"]} | {v["density_g_cm3"]} g/cm³ | A:B 1:1 | {v["pot_life_min"]} min / {v["cure_hours"]} h @23°C\n{v["source"]}' for k,v in self.grades.items()))
    def calculate(self,mode):
        self.result=None;self.command=None
        try:
            if mode=="single":
                p={"grade_id":self.grade.get(),"mass_g":float(self.mass.get()),"softener_parts":float(self.additive.get())}
                result=recipe(**p);op="silicone_recipe"
            else:
                p={"inner_grade":self.inner.get(),"outer_grade":self.outer.get(),"inner_volume_mm3":float(self.iv.get()),"outer_volume_mm3":float(self.ov.get()),"allowance_percent":float(self.allowance.get())}
                result=dual_recipe(**p);op="composite_recipe"
            self.result=result;self.command=(op,p)
            self.show(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
        except Exception as e:messagebox.showerror("配方输入错误",str(e),parent=self)
    def buy(self):
        # Open a selected raw material search, never place an order.
        grade=self.grade.get() if self.tabs.index(self.tabs.select())==0 else self.inner.get()
        webbrowser.open(self.grades[grade]["procurement_search"])
    def export(self):
        if self.result is None:return messagebox.showinfo("配方","请先计算",parent=self)
        p=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("JSON","*.json")])
        if p:
            try:
                with Path(p).open("x",encoding="utf-8") as f:json.dump(self.result,f,ensure_ascii=False,indent=2,allow_nan=False)
            except Exception as e:messagebox.showerror("导出失败",str(e),parent=self)
    def insert(self):
        if self.command is None:return messagebox.showinfo("配方","请先计算",parent=self)
        try:self.on_insert(*self.command);messagebox.showinfo("设计图","节点已加入。返回工作台计算。",parent=self)
        except Exception as e:messagebox.showerror("节点添加失败",str(e),parent=self)
