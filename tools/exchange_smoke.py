import tempfile,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_exchange import sample_nurbs,convert_tetra_vtu
from biosoft_fea import solve_layers
r=sample_nurbs([[1,0,0],[1,1,0],[0,1,0]],[1,math.sqrt(.5),1],2,[0,0,0,1,1,1])
assert max(abs(math.hypot(x,y)-1) for x,y,z in r["points"])<1e-10
with tempfile.TemporaryDirectory() as d:
    p=Path(d);solve_layers([{"thickness_mm":10,"young_pa":100000}],output=p)
    print(convert_tetra_vtu(p/"coupon.vtk",p/"coupon.vtu"))
print("GEOMDL NURBS AND MESHIO ROUNDTRIP PASS")
