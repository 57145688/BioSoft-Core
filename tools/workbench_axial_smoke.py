"""Drive actual Tk callbacks with a separately verified native FEBio binary."""
import argparse
import hashlib
import json
from pathlib import Path
import threading
import time
import tkinter as tk
from unittest.mock import patch

from cad_workbench import CORE, Workbench
import workbench_axial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--febio", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    root = tk.Tk()
    app = Workbench(root)
    cfg = args.febio.resolve(), args.sha256, args.version, out
    graph = CORE / "examples/laminate_febio_research.json"

    def menu(name, match):
        m = app.menu_items[name]
        idx = next(i for i in range(m.index("end") + 1)
                   if m.type(i) == "command" and match in m.entrycget(i, "label"))
        m.invoke(idx)

    def wait_until(check, limit=30):
        end = time.monotonic() + limit
        while not check():
            if time.monotonic() >= end:
                raise AssertionError("Tk test timed out: " + app.log.get("1.0", "end"))
            root.update()
            time.sleep(.02)
        root.update()

    def log():
        return app.log.get("1.0", "end")

    reports = []
    prompt = []
    def configuration():
        prompt.append(True)
        return cfg
    app.axial.pick_configuration = configuration
    actual_execute = workbench_axial.execute
    started = threading.Event()
    release = threading.Event()

    def gated(*a):
        started.set()
        if not release.wait(12):
            raise AssertionError("test release timeout")
        return actual_execute(*a)

    def open_graph():
        with patch("cad_workbench.filedialog.askopenfilename", return_value=str(graph)):
            app.open()
        root.update()

    try:
        root.update()
        with patch("workbench_axial.messagebox.showinfo", side_effect=lambda *a, **k: reports.append(a)):
            menu("仿真", "FEBio 轴向试样")
            assert not prompt and not app.axial.pending and "未启动" in log()
            open_graph()
            menu("仿真", "FEBio 轴向试样")
            epoch = app.scene.graph_revision
            app.field_mode.set("uz")
            app.redraw()
            assert app.scene.graph_revision == epoch
            wait_until(lambda: app.axial.pending is None)
            assert len(reports) == 1 and "-1.200000 N" in reports[0][1] and "不是 FEBio 场" in reports[0][1]
            with patch("workbench_axial.execute", side_effect=gated):
                app.entry.insert(0, "FebioAxial patch assignment")
                app.enter()
                wait_until(started.is_set)
                menu("仿真", "FEBio 轴向试样")
                assert len(prompt) == 2 and "正在运行" in log()
                root.tk.call(root.protocol("WM_DELETE_WINDOW"))
                assert root.winfo_exists() and "等待完成后退出" in log()
                revision = app.scene.graph_revision
                app.apply_property("recipe", "allowance_percent", "6")
                app.command({"op": "undo"})
                assert app.scene.graph_revision == revision + 2
                release.set()
                wait_until(lambda: app.axial.pending is None)
                assert len(reports) == 1 and "未发布 FEBio 旧版结果" in log()
                started.clear()
                release.clear()
                menu("仿真", "FEBio 轴向试样")
                wait_until(started.is_set)
                before = app.scene.snapshot()
                old_scene = app.scene
                open_graph()
                assert app.scene.snapshot() == before and app.scene is not old_scene
                release.set()
                wait_until(lambda: app.axial.pending is None)
                assert len(reports) == 1 and log().count("未发布 FEBio 旧版结果") == 2
        records = []
        for path in sorted(out.glob("*/attempt/accepted_attempt.json")):
            result = json.loads(path.read_bytes())
            source = path.parent.parent / "project.json"
            assert result["project_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
            records.append(result)
        assert len(records) == 3
        (out / "tk-report.json").write_text(json.dumps({
            "tk": root.tk.call("info", "patchlevel"), "completed_native_solves": len(records),
            "visible_reports": len(reports), "stale_results_held": 2,
            "default_load_refused": True, "busy_close_blocked": True,
        }, indent=2) + "\n")
    finally:
        release.set()
        root.destroy()


if __name__ == "__main__":
    main()
