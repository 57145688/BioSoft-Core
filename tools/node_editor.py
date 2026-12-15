"""Local graph canvas; connections are edited through typed slot selectors."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import json,os,tempfile,copy
from biosoft_graph_document import SLOTS,new_node,connect,validate_graph

class NodeEditor(tk.Toplevel):
    def __init__(self,parent,path,on_saved,*,document=None,on_applied=None):
        source=Path(path) if path is not None else None
        if document is None:
            if source.stat().st_size>2_000_000:raise ValueError("graph too large")
            doc=json.loads(source.read_text(encoding="utf-8"))
        else:doc=copy.deepcopy(document)
        validate_graph(doc,False)
        self.on_applied=on_applied
        super().__init__(parent);self.title("BioSoft | 节点设计器");self.geometry("1080x680");self.minsize(760,480)
        self.on_saved=on_saved;self.path=source;self.doc=doc
        self.pos={n["id"]:(30+(i%3)*190,40+(i//3)*105) for i,n in enumerate(self.doc["nodes"])}
        self.selected=None;self.drag=None;self.changed=False
        self._drafts={};self._shown_node=None;self._shown_parameters=""
        self.kind=tk.StringVar(value="outline");self.slot=tk.StringVar();self.source=tk.StringVar()
        bar=ttk.Frame(self,padding=8);bar.pack(fill="x")
        ttk.Combobox(bar,textvariable=self.kind,values=list(SLOTS),state="readonly",width=18).pack(side="left")
        for label,cmd in [("添加节点",self.add),("删除节点",self.delete),("校核",self.check),("应用到工作台" if on_applied else "另存并应用",self.save)]:
            ttk.Button(bar,text=label,command=cmd).pack(side="left",padx=4)
        self.toolbar=bar
        pane=ttk.Panedwindow(self,orient="horizontal");pane.pack(fill="both",expand=True)
        frame=ttk.Frame(pane);panel=ttk.Frame(pane,padding=12);pane.add(frame,weight=4);pane.add(panel,weight=2)
        self.canvas=tk.Canvas(frame,bg="#182838",highlightthickness=0,scrollregion=(0,0,2200,1800))
        self.canvas.grid(row=0,column=0,sticky="nsew")
        for orient,cmd,r,c,sticky in [("horizontal",self.canvas.xview,1,0,"ew"),("vertical",self.canvas.yview,0,1,"ns")]:
            sb=ttk.Scrollbar(frame,orient=orient,command=cmd);sb.grid(row=r,column=c,sticky=sticky)
            self.canvas.configure(**{("x" if orient=="horizontal" else "y")+"scrollcommand":sb.set})
        frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
        self.info=tk.StringVar(value="选择节点");ttk.Label(panel,textvariable=self.info).pack(anchor="w")
        ttk.Label(panel,text="参数 JSON").pack(anchor="w",pady=(12,4))
        self.params=tk.Text(panel,height=13,width=30);self.params.pack(fill="both",expand=True)
        ttk.Button(panel,text="应用参数",command=self.apply_params).pack(fill="x",pady=5)
        ttk.Label(panel,text="目标端口").pack(anchor="w")
        self.slot_box=ttk.Combobox(panel,textvariable=self.slot,state="readonly");self.slot_box.pack(fill="x")
        self.slot_box.bind("<<ComboboxSelected>>",lambda e:self.sources())
        ttk.Label(panel,text="来源节点").pack(anchor="w")
        self.source_box=ttk.Combobox(panel,textvariable=self.source,state="readonly");self.source_box.pack(fill="x")
        ttk.Button(panel,text="连接 / 替换",command=self.link).pack(fill="x",pady=4)
        ttk.Button(panel,text="断开端口",command=self.unlink).pack(fill="x")
        self.canvas.bind("<ButtonPress-1>",self.press);self.canvas.bind("<B1-Motion>",self.move);self.canvas.bind("<ButtonRelease-1>",lambda e:setattr(self,"drag",None))
        self._close_cmd=self.register(self.close)
        self._bind_window_close()
        self.redraw()

    def _bind_window_close(self):
        # wm forget discards the native protocol list. Reuse one Tcl command.
        self.tk.call("wm","protocol",self._w,"WM_DELETE_WINDOW",self._close_cmd)

    def use_dock(self, slot, show, hide):
        """Opt into the Workbench dock; standalone editors remain floating."""
        self._dock_slot=slot
        self._show_slot=show
        self._hide_slot=hide
        self._docked=False
        self.dock_button=ttk.Button(self.toolbar,text="停靠",command=self.toggle_dock)
        self.dock_button.pack(side="left",padx=4)
        self.dock_close_button=ttk.Button(self.toolbar,text="关闭",command=self.close)

    def toggle_dock(self):
        scroll=(self.canvas.xview()[0],self.canvas.yview()[0])
        if self._docked:
            self.tk.call("pack","forget",self._w)
            self.tk.call("wm","manage",self._w)
            self.title("BioSoft | 节点设计器")
            self.minsize(760,480)
            self.geometry(self._float_geometry)
            self._bind_window_close()
            self.deiconify()
            self._hide_slot(self)
            self.dock_button.configure(text="停靠")
            self.dock_close_button.pack_forget()
            self._docked=False
        elif self._show_slot(self):
            self._float_geometry=self.geometry()
            self.tk.call("wm","forget",self._w)
            self.tk.call("pack",self._w,"-in",self._dock_slot._w,"-fill","both","-expand",1)
            self.dock_button.configure(text="浮动")
            self.dock_close_button.pack(side="left",padx=4)
            self._docked=True
        self.update_idletasks()
        self.canvas.xview_moveto(scroll[0])
        self.canvas.yview_moveto(scroll[1])
    def node(self):
        return next((n for n in self.doc["nodes"] if n["id"]==self.selected),None)
    def redraw(self):
        c=self.canvas;c.delete("all")
        for n in self.doc["nodes"]:
            x,y=self.pos[n["id"]]
            for src in n.get("inputs",{}).values():
                a,b=self.pos[src];c.create_line(a+156,b+32,x,y+32,fill="#65b8a8",width=2,arrow="last")
        for n in self.doc["nodes"]:
            k=n["id"];x,y=self.pos[k];tag="node:"+k
            c.create_rectangle(x,y,x+156,y+64,fill="#30465a",outline="#80d4bd" if k==self.selected else "#688299",width=2,tags=(tag,))
            c.create_text(x+8,y+16,text=k,anchor="w",fill="white",tags=(tag,))
            c.create_text(x+8,y+44,text=n["op"],anchor="w",fill="#bfd2e2",tags=(tag,))
        if self.pos:c.configure(scrollregion=(0,0,max(2200,max(x for x,y in self.pos.values())+190),max(1800,max(y for x,y in self.pos.values())+100)))
    def press(self,e):
        tags=self.canvas.gettags("current");key=next((t[5:] for t in tags if t.startswith("node:")),None)
        if key:
            self.selected=key;x,y=self.pos[key];self.drag=(self.canvas.canvasx(e.x)-x,self.canvas.canvasy(e.y)-y);self.refresh()
    def move(self,e):
        if self.drag and self.selected:
            a,b=self.drag;self.pos[self.selected]=(max(0,self.canvas.canvasx(e.x)-a),max(0,self.canvas.canvasy(e.y)-b));self.redraw()
    def _capture_draft(self):
        if self._shown_node is None:return
        raw=self.params.get("1.0","end-1c")
        if raw==self._shown_parameters:self._drafts.pop(self._shown_node,None)
        else:self._drafts[self._shown_node]=raw

    @staticmethod
    def _parse_parameters(raw):
        p=json.loads(raw)
        if not isinstance(p,dict):raise ValueError("expected JSON object")
        json.dumps(p,allow_nan=False)
        return p

    def _candidate(self):
        """Validate a copy; failed Apply leaves both workbench and drafts intact."""
        self._capture_draft()
        candidate=copy.deepcopy(self.doc)
        for n in candidate["nodes"]:
            key=n["id"]
            if key in self._drafts:
                try:n["parameters"]=self._parse_parameters(self._drafts[key])
                except (TypeError,ValueError) as e:raise ValueError(f"{key}: {e}") from e
        validate_graph(candidate)
        return candidate

    def refresh(self):
        self._capture_draft()
        n=self.node();self.info.set(n["id"]+"  /  "+n["op"] if n else "选择节点")
        self.params.delete("1.0","end");self.slot.set("");self.source.set("")
        slots=list(SLOTS[n["op"]]) if n else []
        self.slot_box.configure(values=slots)
        self._shown_node=n["id"] if n else None
        self._shown_parameters=json.dumps(n.get("parameters",{}),indent=2,ensure_ascii=False) if n else ""
        self.params.insert("1.0",self._drafts.get(self._shown_node,self._shown_parameters))
        if slots:self.slot.set(slots[0])
        self.sources();self.redraw()
    def sources(self):
        n=self.node();kind=SLOTS[n["op"]].get(self.slot.get()) if n else None
        self.source_box.configure(values=[x["id"] for x in self.doc["nodes"] if x["op"]==kind and x["id"]!=self.selected])
        self.source.set(n.get("inputs",{}).get(self.slot.get(),"") if n else "")
    def add(self):
        if len(self.doc["nodes"])>=100:return
        n=new_node(self.doc,self.kind.get());i=len(self.doc["nodes"])-1;self.pos[n["id"]]=(30+i%3*190,40+i//3*105);self.selected=n["id"];self.changed=True;self.refresh()
    def delete(self):
        if not self.selected:return
        k=self.selected;self.doc["nodes"]=[n for n in self.doc["nodes"] if n["id"]!=k]
        for n in self.doc["nodes"]:n["inputs"]={a:b for a,b in n.get("inputs",{}).items() if b!=k}
        self._drafts.pop(k,None)
        if self._shown_node==k:self._shown_node=None
        self.pos.pop(k,None);self.selected=None;self.changed=True;self.refresh()
    def apply_params(self):
        n=self.node()
        if not n:return
        try:
            raw=self.params.get("1.0","end-1c")
            n["parameters"]=self._parse_parameters(raw)
            self._shown_parameters=raw
            self._drafts.pop(n["id"],None)
            self.changed=True
        except Exception as e:messagebox.showerror("参数错误",str(e),parent=self)
    def link(self):
        try:connect(self.doc,self.selected,self.slot.get(),self.source.get());self.changed=True;self.refresh()
        except Exception as e:messagebox.showerror("连接错误",str(e),parent=self)
    def unlink(self):
        n=self.node()
        if n:n.get("inputs",{}).pop(self.slot.get(),None);self.changed=True;self.refresh()
    def check(self):
        try:self._candidate();messagebox.showinfo("结构校核","通过。参数的物理有效性仍需实际求解检查。",parent=self)
        except Exception as e:messagebox.showerror("结构校核",str(e),parent=self)
    def save(self):
        try:
            candidate=self._candidate()
            if self.on_applied is not None:
                self.on_applied(candidate);self.changed=False;self.destroy();return
            p=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Design graph","*.json")])
            if not p:return
            target=Path(p);temp=None
            try:
                with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=target.parent,delete=False) as f:
                    temp=Path(f.name);json.dump(candidate,f,ensure_ascii=False,indent=2,allow_nan=False)
                    f.flush();os.fsync(f.fileno())
                os.replace(temp,target)
            finally:
                if temp is not None and temp.exists():temp.unlink()
            self.path=Path(p);self.changed=False;self.on_saved(str(self.path));self.destroy()
        except Exception as e:messagebox.showerror("保存失败",str(e),parent=self)
    def can_close(self):
        """Check permission to discard without deleting a buffer or closing a window."""
        self._capture_draft()
        return (not self.changed and not self._drafts) or messagebox.askyesno("关闭","放弃未保存的节点修改？",parent=self)

    def close(self):
        if self.can_close():self.destroy()
