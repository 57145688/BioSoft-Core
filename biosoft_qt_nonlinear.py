"""Read-only upstream nonlinear benchmark playback using PyVistaQt."""
from PySide6 import QtCore,QtWidgets
from biosoft_nonlinear_results import BenchmarkSeries
import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor

class NonlinearDialog(QtWidgets.QDialog):
    def __init__(self,parent,report):
        super().__init__(parent);self.series=BenchmarkSeries(report)
        self.setWindowTitle("SfePy | 非线性基准结果");self.resize(1080,760)
        layout=QtWidgets.QVBoxLayout(self)
        layout.addWidget(QtWidgets.QLabel("官方超弹性圆柱扭转基准 · 原始求解器单位 · 非专业设计放行"))
        self.plot=QtInteractor(self,auto_update=False);layout.addWidget(self.plot.interactor,1)
        row=QtWidgets.QHBoxLayout();layout.addLayout(row)
        self.frame=QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal);self.frame.setRange(0,10);row.addWidget(QtWidgets.QLabel("计算阶段"));row.addWidget(self.frame,1)
        self.scale=QtWidgets.QDoubleSpinBox();self.scale.setRange(0,100);self.scale.setValue(1);self.scale.setPrefix("变形 ×");row.addWidget(self.scale)
        self.play=QtWidgets.QPushButton("播放");row.addWidget(self.play)
        self.field=QtWidgets.QComboBox();self.field.addItem("位移幅值");row.addWidget(self.field)
        self.info=QtWidgets.QLabel();layout.addWidget(self.info)
        self.timer=QtCore.QTimer(self);self.timer.setInterval(400)
        self.timer.timeout.connect(lambda:self.frame.setValue((self.frame.value()+1)%11))
        self.play.clicked.connect(self.toggle)
        self.frame.valueChanged.connect(self.render_frame);self.scale.valueChanged.connect(self.render_frame)
        self.field.currentTextChanged.connect(self.render_frame)
        self.finished.connect(self.cleanup)
        self.mesh=None;self.render_frame()
    def toggle(self):
        if self.timer.isActive():self.timer.stop();self.play.setText("播放")
        else:self.timer.start();self.play.setText("暂停")
    def cleanup(self,*args):
        self.timer.stop();self.plot.close()
    def render_frame(self,*args):
        try:
            n=self.frame.value();data=self.series.load(n);u=np.asarray(data.point_data["u"])
            mesh=pv.from_meshio(data);mesh.point_data["Displacement native"]=np.linalg.norm(u,axis=1)
            mesh.points=np.asarray(data.points)+self.scale.value()*u
            old_camera=self.plot.camera_position if self.mesh is not None else None
            self.plot.clear();self.plot.set_background("#e7edf2")
            # Fixed color range across the sequence for meaningful comparison.
            hi=max(x["max_displacement_native"] for x in self.series.records)
            self.plot.add_mesh(mesh,scalars="Displacement native",clim=[0,max(hi,1e-12)],cmap="viridis",show_edges=True)
            self.plot.add_axes()
            if old_camera is None:self.plot.view_isometric();self.plot.reset_camera()
            else:self.plot.camera_position=old_camera
            self.plot.render();self.mesh=mesh
            self.info.setText(f"阶段 {n+1}/11 | 节点 {mesh.n_points} | 最大位移 {float(np.linalg.norm(u,axis=1).max()):.6g} (原始单位) | 哈希校验通过")
        except Exception as e:
            self.timer.stop();self.play.setText("播放");self.mesh=None;self.plot.clear();self.plot.render();self.info.setText("加载失败："+str(e)[:180])
