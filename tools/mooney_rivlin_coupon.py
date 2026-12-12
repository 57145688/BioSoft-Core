"""Synthetic Mooney–Rivlin stress benchmark; no material or device qualification."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

import numpy as np

from febio_log_j_coupon import add, make_deck, mesh
from biosoft_febio_results import read_final_displacements, read_final_element_stress
from biosoft_mooney_coupon import C1, C2, K, benchmark_cases, state


def mesh_sha(xyz, tets):
    return hashlib.sha256(json.dumps([xyz.tolist(), tets]).encode()).hexdigest()


def native_sofa(xyz, tets, stretch):
    """Impose affine positions; recover native internal nodal force using a single explicit step."""
    import Sofa
    import Sofa.Core
    import Sofa.Simulation
    import SofaRuntime

    version = Sofa.GetVersion()
    if version not in ("v26.06", "v26.06.00"):
        raise RuntimeError("expected SOFA 26.06")
    for name in ("AnimationLoop", "ODESolver.Forward", "StateContainer",
                 "Topology.Container.Constant", "Mass", "SolidMechanics.FEM.HyperElastic"):
        if not SofaRuntime.importPlugin("Sofa.Component." + name):
            raise RuntimeError("Missing SOFA plugin: " + name)
    dt = 1e-7
    root = Sofa.Core.Node("mooney_coupon")
    root.dt.value = dt
    root.gravity.value = [0, 0, 0]
    root.addObject("DefaultAnimationLoop")
    root.addObject("EulerExplicitSolver")
    dofs = root.addObject("MechanicalObject", template="Vec3d", position=xyz.tolist())
    root.addObject("MeshTopology", tetrahedra=tets)
    root.addObject("UniformMass", totalMass=float(len(xyz)))
    root.addObject("TetrahedronHyperelasticityFEMForceField",
                   materialName="MooneyRivlin", ParameterSet=[C1, C2, K])
    Sofa.Simulation.init(root)
    try:
        dofs.position.value = (xyz * stretch).tolist()
        Sofa.Simulation.animate(root, dt)
        # One kg per node: velocity/dt is numerical mN in the mm-kg-s system.
        forces = np.asarray(dofs.velocity.value) / dt / 1000
        span = np.ptp(xyz, axis=0)
        plus = np.array([-forces[xyz[:, a] == span[a], a].sum() for a in range(3)])
        minus = np.array([forces[xyz[:, a] == 0, a].sum() for a in range(3)])
        area0 = np.prod(span) / span
        area = np.prod(stretch) / np.array(stretch) * area0
        target = np.array(state(stretch)["nominal_kpa"]) * area0 / 1000
        err = float(np.max(np.abs([plus - target, minus - target])))
        if not np.isfinite(err) or err > 1e-8:
            raise RuntimeError(f"SOFA plate force mismatch: {err}; {plus=}; {target=}")
        return {
            "version": version,
            "mesh_sha256": mesh_sha(xyz, tets),
            "nominal_face_force_n": plus.tolist(),
            "opposite_face_force_n": minus.tolist(),
            "cauchy_kpa_from_face_force": (plus / area * 1000).tolist(),
            "max_face_force_error_n": err,
        }
    finally:
        Sofa.Simulation.unload(root)


def febio_deck(xyz, tets, stretch):
    root = ET.fromstring(make_deck(xyz, tets, 0))
    mat = root.find("Material/material")
    mat.set("type", "Mooney-Rivlin")
    for child in list(mat):
        mat.remove(child)
    for key, value in (("c1", C1), ("c2", C2), ("k", K)):
        add(mat, key, value / 1000)  # kPa -> N/mm²
    add(mat, "pressure_model", 0)
    geo = root.find("Mesh")
    bc = root.find("Boundary")
    spans = np.ptp(xyz, axis=0)
    for axis, key in enumerate("xyz"):
        name = "prescribe_" + key
        ids = np.flatnonzero(xyz[:, axis] == spans[axis])
        add(geo, "NodeSet", ",".join(str(j + 1) for j in ids), name=name)
        prescribed = add(bc, "bc", type="prescribed displacement", node_set=name)
        add(prescribed, "dof", key)
        add(prescribed, "value", (stretch[axis] - 1) * spans[axis], lc="1")
        add(prescribed, "relative", 0)
    curves = ET.Element("LoadData")
    curve = add(curves, "load_controller", id="1", type="loadcurve")
    add(curve, "interpolate", "LINEAR")
    points = add(curve, "points")
    add(points, "pt", "0,0")
    add(points, "pt", "1,1")
    root.insert(-1, curves)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def native_febio(exe, xyz, tets, stretch, dest):
    analytical = state(stretch)
    dest.mkdir()
    (dest / "coupon.feb").write_text(febio_deck(xyz, tets, stretch), encoding="utf-8")
    with (dest / "console.log").open("w", encoding="utf-8") as log:
        subprocess.run([str(exe), "-i", "coupon.feb", "-o", "coupon.log", "-p", "coupon.xplt"],
                       cwd=dest, stdout=log, stderr=subprocess.STDOUT, timeout=90, check=True)
    log = (dest / "coupon.log").read_text(encoding="utf-8", errors="replace")
    normal = r"\s*N\s*O\s*R\s*M\s*A\s*L\s+T\s*E\s*R\s*M\s*I\s*N\s*A\s*T\s*I\s*O\s*N\s*"
    version = re.search(r"^\s*version\s+(4\.13\.\S+)", log, re.M)
    if not version or not any(re.fullmatch(normal, line) for line in log.splitlines()):
        raise RuntimeError("FEBio 4.13 normal termination and version required")
    actual = np.array(read_final_displacements(log, len(xyz))["displacements_mm"])
    stress = np.array(read_final_element_stress(log, len(tets))["element_stress_pa"]) / 1000
    expected_stress = np.array([*analytical["cauchy_kpa"], 0, 0, 0])
    expected = xyz * (np.array(stretch) - 1)
    displacement_error = float(np.max(np.abs(actual - expected)))
    stress_error = float(np.max(np.abs(stress - expected_stress)))
    before, after = xyz[np.array(tets)], (xyz + actual)[np.array(tets)]
    ratios = (np.linalg.det(after[:, 1:] - after[:, :1]) /
              np.linalg.det(before[:, 1:] - before[:, :1]))
    if not (displacement_error <= 2e-4 and stress_error <= .02 and np.all(ratios > 0)):
        raise RuntimeError(f"FEBio mismatch: {displacement_error=}; {stress_error=}; ratios={ratios.min()}")
    return {
        "version": version[1], "mesh_sha256": mesh_sha(xyz, tets),
        "cauchy_kpa_mean": stress[:, :3].mean(axis=0).tolist(),
        "max_displacement_error_mm": displacement_error,
        "max_cauchy_error_kpa": stress_error,
        "minimum_volume_ratio": float(ratios.min()),
        "support_reactions": "not extracted",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--febio", type=Path, required=True)
    args = p.parse_args()
    exe = args.febio.resolve(strict=True)
    args.output.mkdir(parents=True)
    xyz, tets = mesh()
    out = {}
    for name, stretch in benchmark_cases().items():
        sofa = native_sofa(xyz, tets, stretch)
        febio = native_febio(exe, xyz, tets, stretch, args.output / name)
        cross = float(np.max(np.abs(np.array(sofa["cauchy_kpa_from_face_force"]) - febio["cauchy_kpa_mean"])))
        if not cross <= .02:
            raise RuntimeError(f"cross-solver stress mismatch: {cross} kPa")
        out[name] = {"analytical": state(stretch), "sofa": sofa, "febio": febio,
                     "max_cauchy_cross_delta_kpa": cross}
    (args.output / "summary.json").write_text(json.dumps(out, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
