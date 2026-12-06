"""Tk desktop candidate: shared scene, four real projections of computed geometry."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import json,sys,math
from pathlib import Path
CORE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(CORE))
from biosoft_scene import Scene
from biosoft_view_projection import project,new_camera,navigate
from biosoft_construction import WORLD,to_world,command_from_text,nearest_snap
from node_editor import NodeEditor
from recipe_lab import RecipeLab

OPS={"tet_box","linear_material","tet_traction","tet_visual","outline","skeleton","body","mold","material_fit","implicit","implicit_mesh","polyline","silicone_recipe","composite_recipe","recipe_fit","laminate_regions","laminate_recipe"}
VIEWS=("Top","Perspective","Front","Right")


class Workbench:
    def __init__(self,root):
        self.root=root;root.title("BioSoft | CAD Workbench candidate");root.geometry("1260x820")
        self.scene=Scene(graph=json.loads((CORE/"examples/tet_traction_demo.json").read_text()))
        self.saved=self.scene.snapshot();self.maximized=None
        self.cameras={n:new_camera() for n in VIEWS};self.drag=None;self.geometry=[];self.snap=None;self.projectors={}
        bar=ttk.Frame(root);bar.pack(fill="x",padx=6,pady=5)
        for title,fn in (("Open",self.open),("Save As",self.save),("Calculate",self.calculate),("Undo",lambda:self.command({"op":"undo"})),("Redo",lambda:self.command({"op":"redo"})),("Fit",self.fit),("Nodes",self.open_nodes),("Recipes",self.open_recipes)):
            ttk.Button(bar,text=title,command=fn).pack(side="left",padx=2)
        self.snap_mode=tk.StringVar(value="endpoint")
        ttk.Label(bar,text="Shift+click snap:").pack(side="left",padx=(8,2))
        ttk.Combobox(bar,textvariable=self.snap_mode,values=("endpoint","midpoint"),state="readonly",width=10).pack(side="left")
        self.pane=ttk.Panedwindow(root,orient="horizontal");self.pane.pack(fill="both",expand=True)
        self.stage=ttk.Frame(self.pane);self.pane.add(self.stage,weight=4)
        self.panel=ttk.Frame(self.pane,padding=8);self.pane.add(self.panel,weight=1)
        self.views={}
        for i,name in enumerate(VIEWS):
            f=ttk.Frame(self.stage);f.grid(row=i//2,column=i%2,sticky="nsew",padx=1,pady=1)
            title=ttk.Label(f,text=name+"  ·  double-click to maximize");title.pack(fill="x")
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
        ttk.Label(self.panel,text="Objects / layers").pack(anchor="w")
        self.tree=ttk.Treeview(self.panel,columns=("layer","state"),show="tree headings",height=12)
        self.tree.heading("#0",text="Object");self.tree.heading("layer",text="Layer");self.tree.heading("state",text="State")
        self.tree.column("#0",width=130);self.tree.column("layer",width=90);self.tree.column("state",width=75)
        self.tree.pack(fill="both",expand=True)
        self.tree.bind("<<TreeviewSelect>>",self.choose)
        ttk.Label(self.panel,text="Properties / JSON").pack(anchor="w")
        self.properties=tk.Text(self.panel,height=10,width=30,wrap="word",state="disabled");self.properties.pack(fill="both",expand=True)
        self.log=tk.Text(root,height=5,state="disabled",bg="#edf0f4");self.log.pack(fill="x")
        row=ttk.Frame(root);row.pack(fill="x",padx=6,pady=4)
        ttk.Label(row,text="Command:").pack(side="left")
        self.entry=ttk.Entry(row);self.entry.pack(side="left",fill="x",expand=True);self.entry.bind("<Return>",self.enter)
        self.entry.bind("<Escape>",lambda e:self.entry.delete(0,"end"))
        ttk.Button(row,text="Execute",command=self.enter).pack(side="left")
        self.status=tk.StringVar(value="mm | Local | Wheel zoom · Right drag pan · Middle drag orbit")
        ttk.Label(root,textvariable=self.status).pack(anchor="w",padx=6)
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.calculate()
    def message(self,s):
        self.log.configure(state="normal");self.log.insert("end",str(s)+"\n");self.log.see("end");self.log.configure(state="disabled")
    def command(self,c):
        try:self.scene.apply(c,allowed_ops=OPS);self.message(json.dumps(c,ensure_ascii=False));self.refresh()
        except Exception as e:self.message("ERROR: "+str(e))
    def enter(self,event=None):
        s=self.entry.get().strip()
        try:
            if s.lower()=="calculate":self.calculate()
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
        if n:self.properties.insert("end",json.dumps(n,indent=2,ensure_ascii=False))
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
        NodeEditor(self.root,None,None,document=base,on_applied=apply_graph)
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
        allpts=[p for _,rec in objects for p in rec["points_mm"]]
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
            if name!="Perspective":
                step=10**math.floor(math.log10(max(extent/8,1e-6)))
                span=step*10
                try:
                    for j in range(-10,11):
                        for p,q in (([j*step,-span,0],[j*step,span,0]),([-span,j*step,0],[span,j*step,0])):
                            x,y=screen(to_world(plane,p));u,v=screen(to_world(plane,q))
                            c.create_line(x,y,u,v,fill="#919da9" if j==0 else "#b4bac2")
                except ValueError:pass
            for k,rec in objects:
                xy=[(w/2+cam["pan"][0]+x*scale,h/2+cam["pan"][1]-y*scale) for x,y in project(rec["points_mm"],name,center,extent,cam["azimuth"],cam["elevation"])]
                color="#db8b21" if k==self.scene.selection else "#39596e"
                for a,b in rec["edges"]:c.create_line(*xy[a],*xy[b],fill=color,width=2 if k==self.scene.selection else 1,tags=("obj:"+k,))
            if self.snap:
                x,y=screen(self.snap["point_mm"]);c.create_oval(x-4,y-4,x+4,y+4,outline="#bd5722",width=2)
            c.create_text(8,8,anchor="nw",text="CPlane "+plane["plane"],fill="#344555")
            if not objects:c.create_text(w/2,h/2,text="No current visible mesh; Calculate",fill="#44515d")
            else:
                labels=sorted(set(r["representation"] for _,r in objects))
                text=" / ".join(labels)
                if any(r["sampled"] for _,r in objects):text+=" | sampled edges"
                c.create_text(8,h-8,anchor="sw",text=text,fill="#344555")
    def confirm(self):
        return self.scene.snapshot()==self.saved or messagebox.askyesno("Unsaved scene","Discard unsaved scene changes?")
    def close(self):
        if self.confirm():self.root.destroy()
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
            self.scene=candidate;self.saved=candidate.snapshot();self.refresh();self.fit()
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
