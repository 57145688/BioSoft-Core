"""Live Tk Workbench host transitions and scene-switch draft preflight."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from workbench_close_smoke import alive, close_titlebar, editor, workbench
from node_editor import NodeEditor


def assert_view_order(app):
    assert app.entry.winfo_rooty() < app.stage.winfo_rooty()
    assert app.stage.winfo_rooty() < app.node_dock_slot.winfo_rooty()


def main():
    with workbench() as (app, root), TemporaryDirectory() as tmp:
        print("Tk",root.tk.call("info","patchlevel"))
        before=app.scene.snapshot()
        old=app.scene
        raw="{ invalid\n draft   "
        ed=editor(app,root)
        first=ed.selected
        second=ed.doc["nodes"][1]["id"]
        text=ed.params
        text.delete("1.0","end");text.insert("1.0",'{"length_mm": 82}')
        ed.selected=second;ed.refresh()
        text.delete("1.0","end");text.insert("1.0",raw);text.mark_set("insert","2.3")
        ed.pos[second]=(620,510);ed.redraw()
        can=ed.canvas
        can.xview_moveto(.2);can.yview_moveto(.19)
        root.update()
        origin=(can.canvasx(0),can.canvasy(0))
        initial_protocol=ed.protocol("WM_DELETE_WINDOW")
        for _ in range(2):
            ed.dock_button.invoke()
            root.update()
            assert ed._docked and app._docked_editor is ed and ed.winfo_ismapped()
            assert root.tk.call("winfo","manager",ed._w)=="pack"
            assert_view_order(app)
            ed.dock_button.invoke()
            root.update()
            assert not ed._docked and app._docked_editor is None and ed.winfo_ismapped()
            assert ed.protocol("WM_DELETE_WINDOW")==initial_protocol
            assert ed.minsize()==(760,480) and ed.title()=="BioSoft | 节点设计器"
            with patch("node_editor.messagebox.askyesno",return_value=False) as choice:
                close_titlebar(ed)
                assert choice.call_count==1
            assert alive(ed) and ed.canvas is can and ed.params is text
            assert text.get("1.0","end-1c")==raw and text.index("insert")=="2.3"
            assert ed.selected==second and ed.pos[second]==(620,510)
            assert ed._drafts[first]=='{"length_mm": 82}'
            assert all(abs(x-y)<=2 for x,y in zip(origin,(can.canvasx(0),can.canvasy(0))))
            assert app.scene is old and app.scene.snapshot()==before
        print("PASS: two real dock/float cycles and Tcl close veto preserve editor and scene")

        ed.dock_button.invoke();root.update()
        other=editor(app,root,"{ other")
        other.dock_button.invoke();root.update()
        assert not other._docked and app._docked_editor is ed
        with patch("node_editor.messagebox.askyesno",side_effect=[True,False]) as choice:
            close_titlebar(root)
            assert choice.call_count==2
        assert alive(ed) and alive(other) and alive(root)
        assert text.get("1.0","end-1c")==raw

        invalid=Path(tmp)/"invalid.json"
        invalid.write_text("{not json",encoding="utf-8")
        valid=Path(tmp)/"valid.json"
        valid.write_text(json.dumps(before),encoding="utf-8")
        for path in ("",str(invalid)):
            with patch("cad_workbench.filedialog.askopenfilename",return_value=path), patch("node_editor.messagebox.askyesno") as choice:
                app.open()
                assert not choice.called and app.scene is old and alive(ed) and alive(other)
        with patch("cad_workbench.filedialog.askopenfilename",return_value=str(valid)), patch("node_editor.messagebox.askyesno",side_effect=[True,False]) as choice:
            app.open()
            assert choice.call_count==2 and app.scene is old and alive(ed) and alive(other)
        assert text.get("1.0","end-1c")==raw and app.scene.snapshot()==before

        app.open_brep_nodes()
        root.update()
        standalone,=[w for w in root.winfo_children() if isinstance(w,NodeEditor) and w not in (ed,other)]
        with patch("cad_workbench.filedialog.askopenfilename",return_value=str(valid)), patch("node_editor.messagebox.askyesno",return_value=True) as choice:
            app.open()
            assert choice.call_count==2
        assert not alive(ed) and not alive(other) and alive(standalone)
        assert app.scene is not old and app._docked_editor is None
        ed=editor(app,root,"{ sample change");ed.dock_button.invoke();root.update()
        old=app.scene
        with patch("node_editor.messagebox.askyesno",return_value=False):
            app.load_laminate()
        assert app.scene is old and alive(ed)
        with patch("node_editor.messagebox.askyesno",return_value=True):
            app.load_laminate()
        assert app.scene is not old and not alive(ed) and alive(standalone)
        print("PASS: mixed hosts, occupied dock, invalid/cancel/open/sample guards, unrelated BRep survives")


if __name__=="__main__":
    main()
