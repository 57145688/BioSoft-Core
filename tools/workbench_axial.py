"""Tk adapter for the shared native FEBio axial research service."""
import queue
import threading
import uuid
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

from biosoft_laminate_axial import create_axial, support_reference
from biosoft_laminate_deck_job import canonical, prepare
from biosoft_laminate_native import execute


class AxialWorkbench:
    def __init__(self, workbench):
        self.wb = workbench
        self.pending = None
        self.results = queue.Queue()

    def notify(self, message):
        self.wb.message(message)

    def pick_configuration(self):
        root = self.wb.root
        path = filedialog.askopenfilename(parent=root, title="选择已核验的 FEBio 4.13 可执行文件")
        if not path:
            return None
        pin = simpledialog.askstring("可执行文件 SHA-256", "输入已独立核验的 FEBio SHA-256：", parent=root)
        if not pin:
            return None
        version = simpledialog.askstring("FEBio 版本", "输入已核验的完整 4.13 版本号：", parent=root)
        if not version:
            return None
        output = filedialog.askdirectory(parent=root, title="选择证据保存目录（将新建运行子目录）")
        return (Path(path), pin.strip(), version.strip(), Path(output)) if output else None

    def start(self, node_ids=()):
        if self.pending:
            self.notify("FEBio 轴向试样正在运行，请等待当前运行完成。")
            return
        scene = self.wb.scene
        epoch = scene.graph_revision
        graph = scene.snapshot()["graph"]
        source = canonical(graph)
        if not node_ids:
            patch = [n for n in graph["nodes"] if n["op"] == "laminate_constrained_patch"]
            assignment = [n for n in graph["nodes"] if n["op"] == "laminate_grade_assignment"]
            if len(patch) != 1 or len(assignment) != 1:
                self.notify("请选择唯一三层配方链，或输入 FebioAxial <patch-id> <assignment-id>。")
                return
            node_ids = patch[0]["id"], assignment[0]["id"]
        if len(node_ids) != 2:
            self.notify("用法：FebioAxial [<patch-id> <assignment-id>]")
            return
        try:
            job = prepare(source, *node_ids)
            support_reference(job)
        except (KeyError, TypeError, ValueError) as exc:
            self.notify(f"FEBio 研究试样未启动：{exc}。请显式打开 examples/laminate_febio_research.json（±1,000 Pa 研究范围）。")
            return
        self.pending = (scene, epoch)
        try:
            config = self.pick_configuration()
            if not config or self.wb.scene is not scene or scene.graph_revision != epoch:
                self.pending = None
                if config:
                    self.notify("工程已变更，FEBio 未启动。")
                return
            exe, pin, version, folder = config
            run = folder / ("febio-axial-" + uuid.uuid4().hex)
            self.notify("FEBio 合成材料轴向研究：已锁定当前设计图，正在写入输入并运行。")
            threading.Thread(target=self.work, args=(job, source, run, exe, pin, version),
                             daemon=False).start()
        except Exception:
            self.pending = None
            raise
        self.wb.root.after(50, self.poll)

    def work(self, job, source, run, exe, pin, version):
        try:
            run.mkdir(exist_ok=False)
            (run / "project.json").write_bytes(source)
            create_axial(job, run / "deck")
            result = execute(job, run / "deck", run / "attempt", exe, pin, version)
            self.results.put((run, result, None))
        except Exception as exc:
            self.results.put((run, None, str(exc)))

    def poll(self):
        try:
            run, result, error = self.results.get_nowait()
        except queue.Empty:
            self.wb.root.after(50, self.poll)
            return
        scene, epoch = self.pending
        self.pending = None
        if self.wb.scene is not scene or scene.graph_revision != epoch:
            self.notify(f"工程已变更，未发布 FEBio 旧版结果。历史目录：{run}")
            return
        if error:
            self.notify(f"FEBio 未通过：{error}。诊断目录：{run}")
            return
        review = result["review"]
        summary = (f"合成材料轴向试样（研究）：位移、应力与支座反力日志检查通过。\n"
                   f"支座对试片轴向合力 {review['resultant_n']:+.6f} N；"
                   f"终步 {review['step']}，t={review['time']}。\n"
                   f"运行凭据：{run / 'attempt' / 'accepted_attempt.json'}\n"
                   "四视图仍显示内部场，不是 FEBio 场。")
        self.notify(summary)
        messagebox.showinfo("FEBio 轴向试样（研究）", summary, parent=self.wb.root)
