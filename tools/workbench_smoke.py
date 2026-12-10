"""Real Tk desktop smoke test. Screenshots come from the live X11 display, not a mockup."""
import argparse,json,subprocess,sys
from pathlib import Path
import tkinter as tk
from tkinter import simpledialog
from cad_workbench import Workbench,VIEWS

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--capture-x11",action="store_true")
    a=parser.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    root=tk.Tk()
    checks=[]
    def check(name,condition):
        if not condition:raise AssertionError(name)
        checks.append(name)
    def menu_index(menu,text):
        """Locate a menu entry by label instead of a fragile positional index."""
        for i in range(menu.index("end")+1):
            try:label=menu.entrycget(i,"label")
            except tk.TclError:continue
            if text in label:return i
        raise AssertionError("menu item not found: "+text)
    def capture(name):
        root.update_idletasks();root.update()
        if a.capture_x11:
            subprocess.run(["import","-window","root",str(out/name)],check=True,timeout=30)
    def procurement_via_menu(app, observed, expected):
        """Drive the live modal dialogs and read the text of the actual result window."""
        fields=[("材料牌号","ds20"),("商品链接","https://example.com/observed")]
        fields += list(zip(("制造商","完整型号","硬度标尺","硬度值","密度"),observed))
        fields += [("价格",None),("包装质量",None)]
        pending=list(fields)
        seen=[]
        errors=[]
        initial_windows=set(root.winfo_children())

        def fill_dialog():
            dialog=root.grab_current()
            if not isinstance(dialog,simpledialog._QueryString):
                callback[0]=root.after(10,fill_dialog)
                return
            if not pending:
                errors.append("unexpected extra dialog")
                dialog.cancel()
                return
            key,value=pending.pop(0)
            labels=[label.cget("text") for frame in dialog.winfo_children()
                    for label in frame.winfo_children() if isinstance(label,tk.Label)]
            if not any(key in label for label in labels):
                errors.append(f"expected {key}; got {labels}")
                dialog.cancel()
                return
            seen.append((key,dialog.entry.get()))
            if value is not None:
                dialog.entry.delete(0,"end")
                dialog.entry.insert(0,value)
            callback[0]=root.after(10,fill_dialog)
            dialog.ok()

        callback=[root.after(10,fill_dialog)]
        try:
            menu=app.menu_items["材料"]
            menu.invoke(menu_index(menu,"商品参数核对"))
        finally:
            root.after_cancel(callback[0])
        root.update()
        check("procurement used all live prompts: "+expected,not pending and not errors)
        check("listing prompts had no reference defaults: "+expected,
              all(value=="" for _,value in seen[1:]))
        result_window=next(w for w in root.winfo_children()
                           if w not in initial_windows and isinstance(w,tk.Toplevel))
        result_text=next(w for w in result_window.winfo_children() if isinstance(w,tk.Text))
        result=json.loads(result_text.get("1.0","end"))
        check("live result status: "+expected,result["status"]==expected)
        check("live result does not approve procurement: "+expected,not result["procurement_verified"])
        result_window.destroy()
        return result

    try:
        app=Workbench(root);root.update()
        check("initial calculation",not app.scene.stale)
        for menu,label in (("隐式","SDF 隐式场"),("装配","装配编辑"),("材料","商品参数核对"),("仿真","SOFA 软体气腔"),("仿真","SfePy 非线性基准"),("制造","凹模与平盖"),("实体","BRep 流程"),("面板","BRep 节点链"),("AI / MCP","AI 提案审查"),("帮助","开源组件与流程"),("软体专属","气腔压力响应")):
            try:menu_index(app.menu_items[menu],label);found=True
            except Exception:found=False
            check(f"domain menu {menu}: {label}",found)
        app.menu_items["文件"].invoke(menu_index(app.menu_items["文件"],"打开三层试样"));root.update()
        check("file menu opens laminate example",not app.scene.stale and "FE" in app.scene.snapshot()["layers"])
        check("four mapped viewports",all(app.views[v][1].winfo_ismapped() for v in VIEWS))
        check("computed mesh displayed",len([r for k,r in app.geometry if k=="mesh"])==3)
        check("all views draw actual mesh edges",all(app.views[v][1].find_withtag("obj:mesh") for v in VIEWS))
        app.menu_items["视图"].invoke(menu_index(app.menu_items["视图"],"透视图"));root.update()
        check("maximize",app.maximized=="Perspective" and app.views["Perspective"][1].winfo_ismapped() and not app.views["Top"][1].winfo_ismapped())
        app.menu_items["窗口"].invoke(menu_index(app.menu_items["窗口"],"四视图恢复"));root.update()
        check("restore four views",all(app.views[v][1].winfo_ismapped() for v in VIEWS))
        app.tree.selection_set("mesh");root.update()
        check("tree selection shared",app.scene.selection=="mesh")
        app.menu_items["工具"].invoke(menu_index(app.menu_items["工具"],"隐藏/显示图层"));root.update()
        check("menu toggles actual layer",not app.scene.snapshot()["layers"]["FE"]["visible"])
        app.menu_items["编辑"].invoke(menu_index(app.menu_items["编辑"],"撤销"));root.update()
        check("undo restores layer",app.scene.snapshot()["layers"]["FE"]["visible"])
        app.menu_items["曲线"].invoke(menu_index(app.menu_items["曲线"],"直线"));
        check("line menu prepares command",app.entry.get()=="Line ")
        app.entry.insert("end","smoke_line 0,0,0 20,0,0");app.enter()
        app.menu_items["网格"].invoke(menu_index(app.menu_items["网格"],"计算当前工程"));root.update()
        check("line command creates computed geometry",any(k=="smoke_line" for k,r in app.geometry))
        app.menu_items["编辑"].invoke(menu_index(app.menu_items["编辑"],"撤销"));app.calculate();root.update()
        check("undo deletes line",not any(n["id"]=="smoke_line" for n in app.scene.snapshot()["graph"]["nodes"]))
        app.tree.selection_set("laminate");root.update()
        check("editable parameter table",app.property_table.exists("p:length_mm"))
        try:app.apply_property("laminate","length_mm","-5")
        except ValueError:pass
        else:raise AssertionError("invalid geometry accepted")
        check("invalid parameter leaves document unchanged",app.scene.snapshot()["graph"]["nodes"][0]["parameters"]["length_mm"]==60)
        app.apply_property("laminate","length_mm","80")
        check("dependent mesh invalidation","mesh" in app.scene.stale)
        app.calculate()
        check("computed changed volume",abs(app.scene.results()["mesh"]["volume_mm3"]-12800)<1e-6)
        app.command({"op":"undo"});app.calculate()
        check("undo restores computed volume",abs(app.scene.results()["mesh"]["volume_mm3"]-9600)<1e-6)
        app.tree.selection_set("patch");root.update()
        check("result panel reports actual FE value","analytical_uz_mm" in app.properties.get("1.0","end"))
        check("result table with units",app.property_table.item("r:analytical_uz_mm","values")[1]=="mm")
        capture("workbench.png")
        app.field_mode.set("uz");app.redraw();root.update()
        check("displacement field draws exterior polygons",all(app.views[v][1].find_withtag("fe-field") for v in VIEWS))
        data=app.current_field()[1]
        check("displacement field range matches actual result",abs(data["maximum"]-.05)<1e-10 and data["minimum"]==0)
        capture("displacement-field.png")
        app.field_mode.set("szz");app.redraw();root.update()
        data=app.current_field()[1]
        check("stress field magnitude and constant legend",abs(data["minimum"]-10000)<1e-5 and data["minimum"]==data["maximum"])
        capture("stress-field.png")
        app.apply_property("laminate","length_mm","80");root.update()
        check("stale result not displayed",app.current_field() is None and not any(app.views[v][1].find_withtag("fe-field") for v in VIEWS))
        app.command({"op":"undo"});app.calculate();app.field_mode.set("wire");app.redraw();root.update()
        app.menu_items["面板"].invoke(menu_index(app.menu_items["面板"],"节点编辑器"));root.update()
        editor=next(w for w in root.winfo_children() if type(w).__name__=="NodeEditor")
        check("node editor opens",editor.winfo_ismapped() and len(editor.doc["nodes"])==5)
        capture("node-editor.png")
        editor.destroy()
        app.menu_items["面板"].invoke(menu_index(app.menu_items["面板"],"材料配方实验室"));root.update()
        lab=next(w for w in root.winfo_children() if type(w).__name__=="RecipeLab")
        check("material recipe lab opens",lab.winfo_ismapped())
        capture("recipe-lab.png")
        lab.destroy()
        result=procurement_via_menu(app,[None]*5,"MISMATCH_HOLD")
        check("URL-only observations remain null",all(c["observed"] is None for c in result["checks"]))
        result=procurement_via_menu(app,["Smooth-On","Dragon Skin 20 NV","A","20","1.09"],"MISMATCH_HOLD")
        check("variant mismatch isolated from matching physical specs",
              {c["field"] for c in result["checks"] if not c["pass"]}=={"product_grade"})
        result=procurement_via_menu(app,["Smooth-On","Dragon Skin 20","A","20","1.08"],"MATCH_REVIEW_REQUIRED")
        check("matching declared fields remain review only",all(c["pass"] for c in result["checks"]))
        check("no logged errors","ERROR:" not in app.log.get("1.0","end"))
        (out/"smoke.json").write_text(json.dumps({"status":"PASS","checks":checks,"scope":"Tk Linux GUI smoke; not Windows P52 release acceptance"},indent=2),encoding="utf-8")
        print(json.dumps(checks,ensure_ascii=False))
    finally:root.destroy()
if __name__=="__main__":main()
