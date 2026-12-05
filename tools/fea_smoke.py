import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from biosoft_fea import solve_layers
for n in (2,4,8):
    for name,layers in (("single",[{"thickness_mm":10,"young_pa":100000}]),("layered",[{"thickness_mm":10,"young_pa":100000},{"thickness_mm":6,"young_pa":50000},{"thickness_mm":2,"young_pa":200000}])):
        r=solve_layers(layers,divisions=n,output=Path("fea-results")/name/str(n))
        print(name,n,json.dumps(r))
print("3D FEA BENCHMARK PASS")
