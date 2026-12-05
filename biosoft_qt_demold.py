"""Visualize sampled rigid planar demolding evidence, not production release."""
import json,math
from pathlib import Path
import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor
from PySide6 import QtWidgets

def read_screen(path):
    p=Path(path).resolve(strict=True)
    if p.name!="demold_report.json" or p.stat().st_size>10_000_000:raise ValueError("expected bounded demold report")
    r=json.loads(p.read_text(encoding="utf-8"))
    if r.get("status") not in ("SCREEN_HOLD","NO_SAMPLED_OBSTRUCTION"):raise ValueError("invalid screen status")
    if r["axis"] not in ("x","y","z") or r["projected_axes"]!=[a for a in "xyz" if a!=r["axis"]]:raise ValueError("invalid axes")
    if not 0<r["occupied_rays"]<=r["rays"]<=40000 or not 0<=r["blocked_rays"]<=r["occupied_rays"]:raise ValueError("invalid counts")
    if len(r["blocked_samples"])!=r["blocked_rays"]:raise ValueError("count mismatch")
    if not math.isclose(r["blocked_fraction"],r["blocked_rays"]/r["occupied_rays"]):raise ValueError("invalid fraction")
    for e in r["blocked_samples"]:
        if len(e["uv_mm"])!=2 or not all(math.isfinite(x) for x in e["uv_mm"]):raise ValueError("invalid sample")
        if type(e["positive_blocked"]) is not bool or type(e["negative_blocked"]) is not bool or not (e["positive_blocked"] or e["negative_blocked"]):raise ValueError("invalid flags")
    return r

class DemoldDialog(QtWidgets.QDialog):
    def __init__(self,parent,path):
        super().__init__(parent);self.report=read_screen(path);r=self.report
        self.setWindowTitle("制造 | 分型及倒扣筛查");self.resize(1000,680)
        layout=QtWidgets.QVBoxLayout(self)
        label=QtWidgets.QLabel(f"分型轴 {r['axis'].upper()} | 分型面 {r['plane_mm']} mm | 采样 {r['pitch_mm']} mm | {r['status']}\n刚性平面分模离散筛查，不是柔性脱模分析或制造放行")
        label.setWordWrap(True);layout.addWidget(label)
        self.plot=QtInteractor(self,auto_update=False);layout.addWidget(self.plot.interactor,1)
        self.plot.set_background("#e7edf2")
        for text,mask,color in (("Positive side",lambda e:e["positive_blocked"] and not e["negative_blocked"],"#ce7950"),("Negative side",lambda e:e["negative_blocked"] and not e["positive_blocked"],"#527bb5"),("Both sides",lambda e:e["negative_blocked"] and e["positive_blocked"],"#8e528d")):
            pts=[[*e["uv_mm"],0.] for e in r["blocked_samples"] if mask(e)]
            if pts:self.plot.add_points(np.asarray(pts),color=color,point_size=7,render_points_as_spheres=True,label=text)
        if r["blocked_rays"]:
            self.plot.add_legend();self.plot.view_xy();self.plot.enable_parallel_projection();self.plot.reset_camera()
        else:self.plot.add_text("No blocked samples detected (not proof of release)",font_size=12,color="#243649")
        self.plot.add_text("Projection: "+"/".join(a.upper() for a in r["projected_axes"])+" | mm",position="upper_left",font_size=11,color="#243649")
        self.plot.render()
        layout.addWidget(QtWidgets.QLabel(f"有效射线 {r['occupied_rays']} | 阻塞 {r['blocked_rays']} ({100*r['blocked_fraction']:.2f}%) | 歧义 {r['ambiguous_rays']}"))
        layout.addWidget(QtWidgets.QLabel("橙：正向阻塞；蓝：负向阻塞；紫：双向阻塞。仅显示被标记的投影采样点。"))
        button=QtWidgets.QPushButton("关闭");button.clicked.connect(self.accept);layout.addWidget(button)
        self.finished.connect(lambda _:self.plot.close())
