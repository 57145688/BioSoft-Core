"""Native SOFA static coupon and separate affine internal-force check."""
import hashlib
import json
import sys
from collections import Counter
from itertools import combinations, permutations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from biosoft_coupon_solver import solve_compressible_coupon


def mesh():
    lattice = [(i, j, k) for i in range(6) for j in range(2) for k in range(2)]
    idx = {ijk: i for i, ijk in enumerate(lattice)}
    xyz = 2.0 * np.array(lattice, dtype=float)
    tets = []
    for i in range(5):
        for order in permutations(range(3)):
            vertex = [i, 0, 0]
            tet = [idx[tuple(vertex)]]
            for dim in order:
                vertex[dim] += 1
                tet.append(idx[tuple(vertex)])
            x = xyz[tet]
            if np.linalg.det(x[1:] - x[0]) < 0:
                tet[2], tet[3] = tet[3], tet[2]
            tets.append(tet)
    return xyz, tets


def reference_face_forces(xyz, tets, nominal_pa):
    """Exact dead nodal axial load on the x=10 reference face, in N."""
    faces = Counter(face for tet in tets for face in combinations(sorted(tet), 3))
    force = np.zeros(len(xyz))
    for face, count in faces.items():
        node_ids = list(face)
        if count == 1 and np.all(xyz[node_ids, 0] == 10):
            p, q, r = xyz[node_ids]
            area = np.linalg.norm(np.cross(q - p, r - p)) / 2
            force[node_ids] += nominal_pa * 1e-6 * area / 3
    if not np.isclose(force.sum(), nominal_pa * 4e-6, atol=1e-12, rtol=0):
        raise ValueError("nodal force integration mismatch")
    return force


def static_equilibrium(displacement_mm):
    import Sofa.Core
    import Sofa.Simulation

    xyz, tets = mesh()
    ref = solve_compressible_coupon(10, 4, 200000, 0.3, displacement_mm)
    root = Sofa.Core.Node("equilibrium")
    root.dt.value = 0.05
    root.gravity.value = [0, 0, 0]
    root.addObject("DefaultAnimationLoop")
    root.addObject("NewtonRaphsonSolver", maxNbIterationsNewton=8)
    root.addObject("StaticSolver")
    root.addObject("SparseLDLSolver", template="CompressedRowSparseMatrixMat3x3")
    m = root.addObject("MechanicalObject", template="Vec3d", position=xyz.tolist())
    root.addObject("MeshTopology", tetrahedra=tets)
    root.addObject("TetrahedronHyperelasticityFEMForceField", materialName="NeoHookean",
                   ParameterSet=[ref["mu_pa"] * 1e-6, ref["lame_lambda_pa"] * 1e-6])
    for axis in range(3):
        root.addObject("PartialFixedProjectiveConstraint",
                       indices=np.flatnonzero(xyz[:, axis] == 0).tolist(),
                       fixedDirections=[int(k == axis) for k in range(3)])
    force = np.zeros_like(xyz)
    force[:, 0] = reference_face_forces(xyz, tets, ref["nominal_stress_pa"])
    ids = np.flatnonzero(xyz[:, 0] == 10)
    loader = root.addObject("ConstantForceField", template="Vec3d", indices=ids.tolist(),
                            forces=np.zeros_like(force[ids]).tolist(), indexFromEnd=False)
    Sofa.Simulation.init(root)
    try:
        for inc in range(1, 21):
            loader.findData("forces").value = (force[ids] * inc / 20).tolist()
            Sofa.Simulation.animate(root, 0.05)
        current = np.asarray(m.position.value).copy()
        stretch = np.array([ref["stretch"], ref["lateral_stretch"], ref["lateral_stretch"]])
        error = float(np.abs(current - xyz * stretch).max())
        before, after = xyz[np.array(tets)], current[np.array(tets)]
        ratios = (np.linalg.det(after[:, 1:] - after[:, :1]) /
                  np.linalg.det(before[:, 1:] - before[:, :1]))
        if not np.isfinite(error) or error >= 2e-4 or not np.all(ratios > 0):
            raise RuntimeError(f"SOFA equilibrium mismatch: {error}, {ratios.min()}")
        return {
            "displacement_target_mm": displacement_mm,
            "support_reaction": "not extracted from equilibrium scene; see affine force check",
            "axial_face_displacement_mm": float((current[ids, 0] - xyz[ids, 0]).mean()),
            "transverse_face_displacement_mm": float((current[xyz[:, 1] == 2, 1] - 2).mean()),
            "max_displacement_error_mm": error,
            "min_volume_ratio": float(ratios.min()),
            "max_volume_ratio_error": float(np.abs(ratios - ref["volume_ratio"]).max()),
        }
    finally:
        Sofa.Simulation.unload(root)


def affine_force(displacement_mm, lateral):
    import Sofa.Core
    import Sofa.Simulation
    xyz, tets = mesh()
    ref = solve_compressible_coupon(10, 4, 200000, 0.3, displacement_mm, lateral=lateral)
    dt = 1e-7
    root = Sofa.Core.Node("coupon")
    root.dt.value = dt
    root.gravity.value = [0, 0, 0]
    root.addObject("DefaultAnimationLoop")
    root.addObject("EulerExplicitSolver")
    m = root.addObject("MechanicalObject", template="Vec3d", position=xyz.tolist())
    root.addObject("MeshTopology", tetrahedra=tets)
    root.addObject("UniformMass", totalMass=float(len(xyz)))
    root.addObject("TetrahedronHyperelasticityFEMForceField", materialName="NeoHookean",
                   ParameterSet=[ref["mu_pa"] * 1e-6, ref["lame_lambda_pa"] * 1e-6])
    Sofa.Simulation.init(root)
    try:
        stretch = np.array([ref["stretch"], ref["lateral_stretch"], ref["lateral_stretch"]])
        m.position.value = (xyz * stretch).tolist()
        Sofa.Simulation.animate(root, dt)
        force = np.asarray(m.velocity.value) / dt  # UniformMass: 1 mass unit per node.
        values = {
            "axial_plus_internal_summed_n": float(force[xyz[:, 0] == 10, 0].sum()),
            "axial_support_internal_summed_n": float(force[xyz[:, 0] == 0, 0].sum()),
            "lateral_max_n": float(np.abs(force[:, 1:]).max()),
            "y_plus_internal_summed_n": float(force[xyz[:, 1] == 2, 1].sum()),
            "z_plus_internal_summed_n": float(force[xyz[:, 2] == 2, 2].sum()),
        }
        expected_side = ref["lateral_cauchy_stress_pa"] * (20 * stretch[0] * stretch[1]) * 1e-6
        errors = (
            abs(values["axial_plus_internal_summed_n"] + ref["reaction_n"]),
            abs(values["axial_support_internal_summed_n"] - ref["reaction_n"]),
            abs(values["y_plus_internal_summed_n"] + expected_side),
            abs(values["z_plus_internal_summed_n"] + expected_side),
        )
        values["max_force_error_n"] = max(errors)
        if not all(np.isfinite(errors)) or values["max_force_error_n"] >= 1e-8:
            raise RuntimeError(f"SOFA force comparison failed: {values}")
        return {"displacement_mm": displacement_mm, "reference": ref, "sofa": values}
    finally:
        Sofa.Simulation.unload(root)


def main(output):
    import Sofa
    import SofaRuntime
    version = Sofa.GetVersion()
    if version not in ("v26.06", "v26.06.00"):
        raise RuntimeError("This benchmark is pinned to SOFA 26.06")
    for name in ("AnimationLoop", "ODESolver.Forward", "StateContainer",
                 "Topology.Container.Constant", "Mass", "SolidMechanics.FEM.HyperElastic",
                 "ODESolver.Backward", "LinearSolver.Direct", "Constraint.Projective", "MechanicalLoad"):
        if not SofaRuntime.importPlugin("Sofa.Component." + name):
            raise RuntimeError("Plugin not found: " + name)
    xyz, tets = mesh()
    mesh_hash = hashlib.sha256(json.dumps([xyz.tolist(), tets]).encode()).hexdigest()
    data = {"version": version, "scope": __doc__, "force_units": "N",
            "mesh_sha256": mesh_hash,
            "results": [affine_force(dx, lateral) for lateral in ("free", "fixed")
                        for dx in (0, -3, 5, 10)],
            "equilibrium": [static_equilibrium(dx) for dx in (0, -3, 5)]}
    output.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
