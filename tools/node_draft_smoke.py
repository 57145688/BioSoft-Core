"""Exercise draft protection through real Tk widgets and the Workbench graph transaction."""
import json
import tkinter as tk
from unittest.mock import patch

from cad_workbench import Workbench
from node_editor import NodeEditor


def main():
    root=tk.Tk()
    try:
        app=Workbench(root)
        root.update()
        base=app.scene.snapshot()
        node_id=base["graph"]["nodes"][0]["id"]
        second_id=base["graph"]["nodes"][1]["id"]

        def open_editor():
            app.open_nodes(); root.update()
            return next(w for w in root.winfo_children() if isinstance(w,NodeEditor))

        def select(editor, key):
            editor.selected=key
            editor.refresh()

        def input_text(editor, raw):
            editor.params.delete("1.0","end")
            editor.params.insert("1.0",raw)
            root.update()

        def raw_text(editor):
            return editor.params.get("1.0","end-1c")

        def draft(editor, length):
            select(editor,node_id)
            p=dict(editor.node()["parameters"])
            p["length_mm"]=length
            raw=json.dumps(p,indent=4)+"\n"
            input_text(editor,raw)
            return raw

        ed=open_editor()
        raw=draft(ed,80)
        select(ed,second_id);select(ed,node_id)
        assert raw_text(ed)==raw, "typed JSON was lost on node switch"
        assert app.scene.snapshot()==base, "editor modified the workbench without Apply"
        with patch("node_editor.messagebox.askyesno",return_value=False) as ask:
            ed.close()
            assert ask.called and ed.winfo_exists(), "typed-only edits closed without warning"

        bad="{ unfinished"
        input_text(ed,bad);select(ed,second_id)
        with patch("node_editor.messagebox.showerror") as error:
            ed.save()
            assert error.called and ed.winfo_exists()
        assert app.scene.snapshot()==base, "malformed pending draft changed the scene"
        select(ed,node_id);assert raw_text(ed)==bad, "failed apply discarded the draft"

        draft(ed,80);select(ed,second_id)
        ed.save()
        assert not ed.winfo_exists()
        assert app.scene.snapshot()["graph"]["nodes"][0]["parameters"]["length_mm"]==80
        assert "mesh" in app.scene.stale
        app.calculate()
        assert not app.scene.stale
        assert abs(app.scene.results()["mesh"]["volume_mm3"]-12800)<1e-6

        ed=open_editor(); typed=draft(ed,92)
        app.apply_property(node_id,"length_mm","75")
        edited=app.scene.snapshot()
        with patch("node_editor.messagebox.showerror") as error:
            ed.save()
            assert error.called and ed.winfo_exists()
        assert app.scene.snapshot()==edited and raw_text(ed)==typed
        ed.destroy()

        ed=open_editor(); typed=draft(ed,95)
        previous_scene=app.scene
        # Inject a foreign scene directly to keep the stale-Apply backstop
        # independently tested after UI scene switches gained draft preflight.
        app.scene=type(previous_scene)(document=previous_scene.snapshot())
        assert app.scene is not previous_scene
        changed_scene=app.scene.snapshot()
        with patch("node_editor.messagebox.showerror") as error:
            ed.save()
            assert error.called and ed.winfo_exists()
        assert app.scene.snapshot()==changed_scene and raw_text(ed)==typed
        ed.destroy()
        print("PASS: raw draft retained; close prompted; invalid/foreign/conflicting changes blocked; Apply and recompute verified")
    finally:
        root.destroy()


if __name__=="__main__":
    main()

