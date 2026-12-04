"""DP04 candidate geometry API. CAD lengths are mm; GLB lengths are m."""
from pathlib import Path
import math
import json
import hashlib
from build123d import export_step, export_stl
import trimesh

def export_model(shape, folder, name):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    valid = shape.is_valid
    if callable(valid):
        valid = valid()
    volume = float(shape.volume)
    if not valid or not math.isfinite(volume) or volume <= 0:
        raise ValueError("invalid BRep")
    step = folder / (name + ".step")
    stl = folder / (name + ".stl")
    glb = folder / (name + ".glb")
    export_step(shape, str(step))
    export_stl(shape, str(stl))
    mesh = trimesh.load(str(stl), force="mesh")
    if not mesh.is_watertight or not mesh.is_winding_consistent:
        raise ValueError("invalid exported mesh")
    mesh_volume = float(mesh.volume)
    if not math.isfinite(mesh_volume) or mesh_volume <= 0:
        raise ValueError("invalid mesh volume")
    relative_error = abs(mesh_volume-volume)/volume
    if relative_error > 0.05:
        raise ValueError("mesh volume discrepancy exceeds 5%")
    mesh.apply_scale(0.001)
    mesh.export(str(glb))
    artifacts = {}
    for path in (step, stl, glb):
        data = path.read_bytes()
        if not data:
            raise ValueError("empty export")
        artifacts[path.name] = {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    report = {"status": "PASS", "scope": "geometry only", "cad_units": "mm", "glb_units": "m",
              "brep_volume_mm3": volume, "mesh_volume_mm3": mesh_volume,
              "mesh_relative_error": relative_error, "solid_count": len(shape.solids()), "artifacts": artifacts}
    (folder / (name + ".json")).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
