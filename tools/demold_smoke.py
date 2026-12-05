import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_demold import screen,screen_verified
from biosoft_geometry import export_model
from build123d import Box,Pos
import trimesh
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    export_model(Box(10,10,10),p,"box")
    r=screen_verified(p/"box.stl",p/"box_result",pitch_mm=.5)
    assert r["status"]=="NO_SAMPLED_OBSTRUCTION" and r["blocked_rays"]==0,r
    # Connected stepped geometry: overhanging positive-side shoulder.
    shape=Box(10,4,10)+Pos(4,0,0)*Box(2,10,10)
    export_model(shape,p,"shoulder")
    r=screen_verified(p/"shoulder.stl",p/"shoulder_result",pitch_mm=.5)
    assert r["status"]=="SCREEN_HOLD" and r["blocked_positive"]>0,r
    print("DEMOLD BOX AND OVERHANG SCREEN PASS",r["blocked_rays"],r["occupied_rays"])
