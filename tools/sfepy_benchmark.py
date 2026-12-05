"""Run the installed upstream SfePy hyperelastic example unchanged; finite result sanity only."""
import subprocess,sys,json,hashlib
from pathlib import Path
import sfepy,meshio,numpy as np
out=Path("sfepy-benchmark").resolve();out.mkdir(exist_ok=False)
example=Path(sfepy.__file__).resolve().parent/"examples/large_deformation/hyperelastic.py"
if not example.is_file():raise FileNotFoundError(example)
with (out/"solver.log").open("w") as log:
    subprocess.run([sys.executable,"-m","sfepy.scripts.simple",str(example),"-o",str(out/"hyperelastic")],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
frames=sorted(out.glob("hyperelastic*.vtk"))
if len(frames)!=11:raise ValueError(f"expected 11 frames, found {len(frames)}")
if sfepy.__version__!="2026.3":raise ValueError("unqualified solver version")
frame_records=[]
for frame in frames:
    mesh=meshio.read(frame)
    displacement=mesh.point_data.get("u")
    if displacement is None or displacement.shape!=mesh.points.shape or not np.all(np.isfinite(displacement)) or not np.all(np.isfinite(mesh.points)):raise ValueError("invalid frame "+frame.name)
    frame_records.append({"file":frame.name,"sha256":hashlib.sha256(frame.read_bytes()).hexdigest(),"size_bytes":frame.stat().st_size,"nodes":len(mesh.points),"max_displacement_native":float(np.linalg.norm(displacement,axis=1).max())})
m=meshio.read(frames[-1])
if not np.all(np.isfinite(m.points)) or "u" not in m.point_data:raise ValueError("missing displacement")
u=m.point_data["u"]
if not np.all(np.isfinite(u)) or float(np.linalg.norm(u,axis=1).max())<=0:raise ValueError("invalid displacement")
for key in ("green_strain","neohook_stress","mooney_rivlin_stress","bulk_stress"):
    if key not in m.cell_data or not all(np.all(np.isfinite(v)) for v in m.cell_data[key]):raise ValueError("invalid field: "+key)
report={"status":"OUTPUT_SANITY_PASS","solver":sfepy.__version__,"scope":"unmodified upstream hyperelastic cylinder torsion example; field sanity only, not independent nonlinear convergence or BR-002 qualification","source_sha256":hashlib.sha256(example.read_bytes()).hexdigest(),"frames":len(frames),"frame_records":frame_records,"nodes":len(m.points),"maximum_displacement_native_units":float(np.linalg.norm(u,axis=1).max())}
(out/"report.json").write_text(json.dumps(report,indent=2));print("SFEPY UPSTREAM BENCHMARK",json.dumps(report))
