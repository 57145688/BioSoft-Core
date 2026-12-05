"""Exercise playback using actual upstream solver output from the same workflow."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from PySide6 import QtWidgets
from biosoft_qt_workbench import Workbench
def main():
    report=Path(sys.argv[1]).resolve(strict=True)
    out=ROOT/"nonlinear-ui";out.mkdir(exist_ok=True)
    app=QtWidgets.QApplication([])
    win=Workbench("BioSoft Professional | Nonlinear results",ROOT,{})
    win.show();app.processEvents()
    assert "SfePyResults" in win.actions
    win.show_nonlinear_results(report)
    dialog=win.nonlinear_window;app.processEvents()
    for i in range(11):
        dialog.frame.setValue(i);app.processEvents()
        assert dialog.mesh is not None,dialog.info.text()
        assert dialog.mesh.n_points==dialog.series.records[i]["nodes"]
    dialog.scale.setValue(0);app.processEvents()
    assert dialog.mesh is not None
    dialog.scale.setValue(1);app.processEvents()
    dialog.grab().save(str(out/"sfepy_actual_playback.png"))
    dialog.close();app.processEvents();win.close()
    print("ACTUAL SFEPY 11-FRAME QT PLAYBACK PASS")
if __name__=="__main__":main()
