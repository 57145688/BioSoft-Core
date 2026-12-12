"""Native FEBio compressible coupon: nodal dead load, free lateral equilibrium."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from sofa_log_j_coupon import mesh, reference_face_forces, solve_compressible_coupon
from biosoft_febio_results import read_final_displacements, read_final_element_stress


def add(parent, tag, value=None, **attributes):
    child = ET.SubElement(parent, tag, attributes)
    if value is not None:
        child.text = str(value)
    return child


def make_deck(xyz, tets, nominal_pa):
    root = ET.Element("febio_spec", version="4.0")
    add(root, "Module", type="solid")
    control = add(root, "Control")
    add(control, "analysis", "STATIC")
    add(control, "time_steps", 20)
    add(control, "step_size", 0.05)
    solver = add(control, "solver", type="solid")
    add(solver, "max_refs", 25)
    add(solver, "qn_method", type="BFGS")
    mat = add(add(root, "Material"), "material", id="1", name="coupon", type="neo-Hookean")
    add(mat, "E", 0.2)
    add(mat, "v", 0.3)

    geo = add(root, "Mesh")
    nodes = add(geo, "Nodes", name="nodes")
    for i, node in enumerate(xyz, 1):
        add(nodes, "node", ",".join(map(str, node)), id=str(i))
    elements = add(geo, "Elements", type="tet4", name="coupon")
    for i, tet in enumerate(tets, 1):
        add(elements, "elem", ",".join(str(j + 1) for j in tet), id=str(i))
    for axis, key in enumerate("xyz"):
        add(geo, "NodeSet", ",".join(str(j + 1) for j in np.flatnonzero(xyz[:, axis] == 0)),
            name="fix_" + key)
    force = reference_face_forces(xyz, tets, nominal_pa)
    for i in np.flatnonzero(force):
        add(geo, "NodeSet", i + 1, name=f"load_{i + 1}")
    add(add(root, "MeshDomains"), "SolidDomain", name="coupon", mat="coupon")
    bc = add(root, "Boundary")
    for axis in "xyz":
        fix = add(bc, "bc", type="zero displacement", node_set="fix_" + axis)
        for key in "xyz":
            add(fix, key + "_dof", int(key == axis))
    if np.any(force):
        loads = add(root, "Loads")
        for i in np.flatnonzero(force):
            load = add(loads, "nodal_load", type="nodal_load", node_set=f"load_{i + 1}")
            add(load, "dof", "x")
            add(load, "scale", force[i], lc="1")
        lc = add(add(root, "LoadData"), "load_controller", id="1", type="loadcurve")
        add(lc, "interpolate", "LINEAR")
        pts = add(lc, "points")
        add(pts, "pt", "0,0")
        add(pts, "pt", "1,1")
    log = add(add(root, "Output"), "logfile")
    add(log, "node_data", data="ux;uy;uz", name="biosoft_displacement", delim=",")
    add(log, "element_data", data="sx;sy;sz;sxy;syz;sxz", name="biosoft_stress", delim=",")
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def evaluate(executable, out, dx):
    xyz, tets = mesh()
    ref = solve_compressible_coupon(10, 4, 200000, 0.3, dx)
    out.mkdir(parents=True)
    (out / "coupon.feb").write_text(make_deck(xyz, tets, ref["nominal_stress_pa"]), encoding="utf-8")
    with (out / "console.log").open("w", encoding="utf-8") as log:
        subprocess.run([str(executable), "-i", "coupon.feb", "-o", "coupon.log", "-p", "coupon.xplt"],
                       cwd=out, stdout=log, stderr=subprocess.STDOUT, timeout=90, check=True)
    log = (out / "coupon.log").read_text(encoding="utf-8", errors="replace")
    normal = r"\s*N\s*O\s*R\s*M\s*A\s*L\s+T\s*E\s*R\s*M\s*I\s*N\s*A\s*T\s*I\s*O\s*N\s*"
    if not any(re.fullmatch(normal, line, re.I) for line in log.splitlines()):
        raise RuntimeError("normal termination not found")
    disp = np.array(read_final_displacements(log, len(xyz))["displacements_mm"])
    stress = np.array(read_final_element_stress(log, len(tets))["element_stress_pa"])
    expected = xyz * (np.array([ref["stretch"], ref["lateral_stretch"], ref["lateral_stretch"]]) - 1)
    expected_stress = np.array([ref["cauchy_stress_pa"], 0, 0, 0, 0, 0])
    before, after = xyz[np.array(tets)], (xyz + disp)[np.array(tets)]
    volume_ratio = np.linalg.det(after[:, 1:] - after[:, :1]) / np.linalg.det(before[:, 1:] - before[:, :1])
    displacement_error = float(np.abs(disp - expected).max())
    stress_error = float(np.abs(stress - expected_stress).max())
    ratio_error = float(np.abs(volume_ratio - ref["volume_ratio"]).max())
    version = re.search(r"^\s*version\s+(\S+)", log, re.M)
    if not version or not version[1].startswith("4.13."):
        raise RuntimeError("Expected a versioned FEBio 4.13 replay")
    result = {
        "version": version[1],
        "displacement_target_mm": dx, "reference": ref,
        "febio_axial_face_displacement_mm": float(disp[xyz[:, 0] == 10, 0].mean()),
        "febio_transverse_face_displacement_mm": float(disp[xyz[:, 1] == 2, 1].mean()),
        "febio_axial_cauchy_stress_pa": float(stress[:, 0].mean()),
        "max_displacement_error_mm": displacement_error,
        "max_cauchy_stress_error_pa": stress_error,
        "max_volume_ratio_error": ratio_error,
        "min_volume_ratio": float(volume_ratio.min()),
        "mesh_sha256": hashlib.sha256(json.dumps([xyz.tolist(), tets]).encode()).hexdigest(),
        "status": "PASS" if (displacement_error < 2e-4 and stress_error < 20 and
                             ratio_error < 2e-4 and volume_ratio.min() > 0) else "MISMATCH",
        "support_reaction": "not extracted",
    }
    (out / "comparison.json").write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    if result["status"] != "PASS":
        raise RuntimeError(result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--febio", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    a.output.mkdir()
    result = [evaluate(a.febio.resolve(strict=True), a.output / name, displacement)
              for name, displacement in (("zero", 0), ("compression", -3), ("tension", 5))]
    (a.output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
