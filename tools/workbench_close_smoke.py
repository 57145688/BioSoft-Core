"""Run the actual Tk title-bar close binding, with deterministic dialog answers."""
import tkinter as tk
from contextlib import contextmanager
from unittest.mock import patch

from cad_workbench import Workbench
from node_editor import NodeEditor


def alive(widget):
    try:
        return bool(widget.winfo_exists())
    except tk.TclError:
        return False


@contextmanager
def workbench():
    root = tk.Tk()
    try:
        app = Workbench(root)
        root.update()
        yield app, root
    finally:
        if alive(root):
            root.destroy()


def editor(app, root, raw=None):
    before = set(root.winfo_children())
    app.open_nodes()
    root.update()
    ed, = [w for w in root.winfo_children() if w not in before and isinstance(w, NodeEditor)]
    ed.selected = ed.doc["nodes"][0]["id"]
    ed.refresh()
    if raw is not None:
        ed.params.delete("1.0", "end")
        ed.params.insert("1.0", raw)
        root.update()
    assert ed.winfo_ismapped(), "editor must be visible"
    return ed


def close_titlebar(root):
    callback = root.protocol("WM_DELETE_WINDOW")
    assert callback
    root.tk.eval(callback)


def main():
    with workbench() as (app, root):
        raw = "{ incomplete draft\n "
        ed = editor(app, root, raw)
        scene = app.scene.snapshot()
        assert scene == app.saved
        with patch("node_editor.messagebox.askyesno", return_value=False) as answer:
            close_titlebar(root)
        assert answer.call_count == 1, "main close destroyed draft without asking"
        assert alive(root) and alive(ed)
        assert ed.params.get("1.0", "end-1c") == raw
        assert app.scene.snapshot() == scene
    print("PASS: main close cancelled; exact malformed draft and scene preserved")

    with workbench() as (app, root):
        raws = ["{ first", "{ second\n "]
        first, second = [editor(app, root, value) for value in raws]
        with patch("node_editor.messagebox.askyesno", side_effect=[True, False]) as answer:
            close_titlebar(root)
        assert [c.kwargs["parent"] for c in answer.call_args_list] == [first, second]
        assert alive(root) and all(alive(w) for w in (first, second))
        assert [w.params.get("1.0", "end-1c") for w in (first, second)] == raws
        with patch("node_editor.messagebox.askyesno", return_value=True) as answer:
            close_titlebar(root)
        assert answer.call_count == 2 and not alive(root)
    print("PASS: second editor veto preserved both; explicit approval closed both")

    with workbench() as (app, root):
        ed = editor(app, root, "{ stale")
        app.apply_property(ed.selected, "length_mm", "75")
        assert app.scene.snapshot() != app.saved
        with patch("cad_workbench.messagebox.askyesno", return_value=False) as answer:
            close_titlebar(root)
        assert answer.call_count == 1
        assert answer.call_args.args[0] == "Unsaved scene"
        assert alive(root) and alive(ed)
        assert ed.params.get("1.0", "end-1c") == "{ stale"
    print("PASS: existing scene veto still takes precedence")

    with workbench() as (app, root):
        editor(app, root)
        with patch("node_editor.messagebox.askyesno") as answer:
            close_titlebar(root)
        assert not answer.called and not alive(root)
    print("PASS: clean editor and scene close without prompting")


if __name__ == "__main__":
    main()
