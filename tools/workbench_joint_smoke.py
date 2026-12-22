"""Real Tk joint dock/exit/worker regression; synthetic completion, NEVER solver evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
from unittest.mock import patch

from cad_workbench import CORE
from workbench_close_smoke import alive, close_titlebar, editor, workbench
from biosoft_laminate_deck_job import canonical


def main():
    with workbench() as (app, root), TemporaryDirectory() as temp:
        print("Tk", root.tk.call("info", "patchlevel"), "SYNTHETIC WORKER / NO SOLVER")
        folder = Path(temp)
        graph = CORE / "examples/laminate_febio_research.json"
        reports, prompts, calls = [], [], []
        started, release = threading.Event(), threading.Event()
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)

        def menu(name, label):
            m = app.menu_items[name]
            idx = next(i for i in range(m.index("end") + 1)
                       if m.type(i) == "command" and label in m.entrycget(i, "label"))
            m.invoke(idx)
            assert not errors, errors

        def wait(check):
            end = time.monotonic() + 20
            while not check():
                assert time.monotonic() < end, "worker wait timed out"
                root.update()
                time.sleep(.01)
            root.update()
            assert not errors, errors

        def open_graph():
            with patch("cad_workbench.filedialog.askopenfilename", return_value=str(graph)):
                menu("文件", "打开工程")
            root.update()

        def config():
            prompts.append(True)
            return folder / "NEVER_EXECUTED", "0" * 64, "4.13", folder

        def synthetic(job, deck, attempt, *unused):
            calls.append((deck, attempt))
            started.set()
            if not release.wait(20):
                raise RuntimeError("synthetic gate timed out")
            # Only the UI polling payload is substituted. No fabricated native file or receipt.
            return {"review": {"resultant_n": -1.2, "step": 10, "time": 1.0}}

        app.axial.pick_configuration = config
        raw = '{ malformed\n  draft  '
        exits = (lambda: close_titlebar(root), lambda: menu("文件", "退出"))
        log = lambda: app.log.get("1.0", "end")
        try:
            with patch("workbench_axial.execute", side_effect=synthetic), patch(
                    "workbench_axial.messagebox.showinfo", side_effect=lambda *a, **k: reports.append(a)):
                menu("仿真", "FEBio 轴向试样")
                assert not prompts and not app.axial.pending and "未启动" in log()
                open_graph()
                before = app.scene.snapshot()
                old = app.scene
                epoch = old.graph_revision
                ed = editor(app, root, raw)
                ed.dock_button.invoke()
                root.update()
                selected, params = ed.selected, ed.params
                assert ed._docked and app._docked_editor is ed

                def preserved():
                    assert alive(root) and alive(ed) and app._docked_editor is ed
                    assert ed.params is params and params.get("1.0", "end-1c") == raw
                    assert ed.selected == selected and app.scene is old
                    assert old.snapshot() == before and old.graph_revision == epoch

                menu("仿真", "FEBio 轴向试样")
                wait(started.is_set)
                assert calls[0][0].parent.joinpath("project.json").read_bytes() == canonical(before["graph"])
                for close in exits:
                    count = log().count("等待完成后退出")
                    with patch("node_editor.messagebox.askyesno", return_value=False) as choice:
                        close()
                        assert not choice.called
                    assert app.axial.pending and log().count("等待完成后退出") == count + 1
                    preserved()
                menu("仿真", "FEBio 轴向试样")
                assert len(prompts) == 1 and len(calls) == 1
                release.set()
                wait(lambda: app.axial.pending is None)
                assert len(reports) == 1 and "-1.200000 N" in reports[0][1]
                for close in exits:
                    with patch("node_editor.messagebox.askyesno", return_value=False) as choice:
                        close()
                        assert choice.call_count == 1 and choice.call_args.kwargs["parent"] is ed
                    preserved()
                print("PASS: both real exit paths block while pending without prompting; afterward both veto and preserve exact docked draft")

                started.clear()
                release.clear()
                app.entry.insert(0, "FebioAxial patch assignment")
                app.enter()
                wait(started.is_set)
                with patch("node_editor.messagebox.askyesno", return_value=False) as choice:
                    open_graph()
                    assert choice.call_count == 1
                preserved()
                with patch("node_editor.messagebox.askyesno", return_value=True) as choice:
                    open_graph()
                    assert choice.call_count == 1
                assert not alive(ed) and app._docked_editor is None
                assert app.scene is not old and app.scene.snapshot() == before
                release.set()
                wait(lambda: app.axial.pending is None)
                assert len(reports) == 1 and "未发布 FEBio 旧版结果" in log()
                assert len(calls) == 2 and len(prompts) == 2
                assert not list(folder.rglob("accepted_attempt.json"))
                assert not errors, errors
                print("PASS: cancelled replacement preserves draft; approved identical replacement retires editor and holds old result; no native receipt")
        finally:
            release.set()
            if app.axial.pending:
                wait(lambda: app.axial.pending is None)


if __name__ == "__main__":
    main()
