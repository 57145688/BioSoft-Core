"""Soft-robot SOFA scene generation: hollow BRep -> gmsh Tet4 -> pressure cavity.

Generates a portable scene only. Running it requires SofaPython3, SoftRobots and
SofaValidation in a trusted SOFA environment; no solver result is claimed here.
"""
import hashlib,json,math
from pathlib import Path

PLUGINS=("Sofa.Component.AnimationLoop","Sofa.Component.ODESolver.Backward",
         "Sofa.Component.LinearSolver.Direct","Sofa.Component.StateContainer",
         "Sofa.Component.Topology.Container.Constant","Sofa.Component.SolidMechanics.FEM.Elastic",
         "Sofa.Component.Mass","Sofa.Component.Constraint.Projective",
         "Sofa.Component.Constraint.Lagrangian.Solver",
         "Sofa.Component.Constraint.Lagrangian.Correction","SoftRobots")

def _vec3(value,label,lo=.01,hi=10000):
    if not isinstance(value,(list,tuple)) or len(value)!=3:raise ValueError(label+" requires three values")
    if not all(type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi for v in value):
        raise ValueError("invalid "+label)
    return [float(v) for v in value]

def _number(value,label,lo,hi):
    if type(value) not in (int,float) or not math.isfinite(value) or not lo<=value<=hi:
        raise ValueError("invalid "+label)
    return float(value)

def hollow_box(outer_mm,cavity_mm,output):
    """Create a concentric box with an internal cavity and export STEP."""
    from build123d import Box,Pos,export_step
    outer=_vec3(outer_mm,"outer size");cavity=_vec3(cavity_mm,"cavity size")
    if any(c>=o for c,o in zip(cavity,outer)):raise ValueError("cavity must be smaller than outer box")
    if any(o-c<1.0 for o,c in zip(outer,cavity)):raise ValueError("wall thickness below 0.5 mm")
    base=Pos(0,0,outer[2]/2)
    shape=base*Box(*outer)-base*Box(*cavity)
    step=Path(output)/"hollow_body.step";export_step(shape,str(step))
    return {"step":step,"volume_mm3":float(shape.volume),"outer_mm":outer,"cavity_mm":cavity,
            "bounds":{"min":[-outer[0]/2,-outer[1]/2,0],"max":[outer[0]/2,outer[1]/2,outer[2]]}}

def _sorted_connectivity(tags,coords,conn4,conn2):
    """Map Gmsh tags into the same sorted coordinate index space."""
    import numpy as np
    tags=np.asarray(tags);coords=np.asarray(coords).reshape(-1,3)
    order=np.argsort(tags);sorted_tags=tags[order]
    if len(tags)!=len(coords) or len(np.unique(tags))!=len(tags):
        raise ValueError("invalid node tags")
    def remap(conn):
        ix=np.searchsorted(sorted_tags,np.asarray(conn))
        if np.any(ix>=len(tags)) or not np.array_equal(sorted_tags[ix],conn):
            raise ValueError("invalid connectivity")
        return ix.astype(int)
    return coords[order],remap(conn4).reshape(-1,4),remap(conn2).reshape(-1,3)

def mesh_hollow(step,outer_mm,cavity_mm,output,mesh_size_mm):
    """Mesh the hollow solid with linear tetrahedra and identify the cavity surface."""
    import numpy as np
    import gmsh
    size=_number(mesh_size_mm,"mesh size",.5,10);outer=_vec3(outer_mm,"outer size");cavity=_vec3(cavity_mm,"cavity size")
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.NumThreads",2)
        gmsh.model.add("softrobot")
        gmsh.model.occ.importShapes(str(step));gmsh.model.occ.synchronize()
        volumes=gmsh.model.getEntities(3)
        if len(volumes)!=1:raise ValueError("single hollow solid required")
        cad_volume=gmsh.model.occ.getMass(3,volumes[0][1])
        gmsh.option.setNumber("Mesh.MeshSizeMin",min(.4,size))
        gmsh.option.setNumber("Mesh.MeshSizeMax",size)
        gmsh.option.setNumber("Mesh.ElementOrder",1)
        gmsh.model.mesh.generate(3)
        tags,coords,_=gmsh.model.mesh.getNodes()
        tet_tags,conn4=gmsh.model.mesh.getElementsByType(4)
        tri_tags,conn2=gmsh.model.mesh.getElementsByType(2)
        if not len(tet_tags) or len(tet_tags)>300000:raise ValueError("tetrahedral mesh outside limit")
        if not len(tri_tags):raise ValueError("no boundary triangles")
        quality=gmsh.model.mesh.getElementQualities(tet_tags,"minSICN")
        if not len(quality) or min(quality)<=0:raise ValueError("invalid tetrahedral quality")
        nodes,tets,tris=_sorted_connectivity(tags,coords,conn4,conn2)
        gmsh.write(str(Path(output)/"mesh.msh"))
    finally:gmsh.finalize()
    tol=max(outer)*1e-6
    lo=(-cavity[0]/2,-cavity[1]/2,outer[2]/2-cavity[2]/2)
    hi=(cavity[0]/2,cavity[1]/2,outer[2]/2+cavity[2]/2)
    def inside(p):return all(lo[k]-tol<=p[k]<=hi[k]+tol for k in range(3))
    cavity_tris=[i for i,tri in enumerate(tris) if all(inside(nodes[n]) for n in tri)]
    if not cavity_tris:raise ValueError("cavity surface not identified")
    cavity_connectivity=[tris[i].tolist() for i in cavity_tris]
    zmin=float(nodes[:,2].min())
    fixed=[i for i,p in enumerate(nodes) if abs(float(p[2])-zmin)<=tol]
    if len(fixed)<3:raise ValueError("fixation base not resolved")
    det=np.linalg.det(nodes[tets[:,1:]]-nodes[tets[:,0,None]])
    mesh_volume=float(np.abs(det).sum()/6)
    if abs(mesh_volume-cad_volume)/cad_volume>.05:raise ValueError("mesh vs CAD volume mismatch")
    mesh={"nodes_mm":nodes.tolist(),"tetrahedra":tets.tolist(),"boundary_triangles":tris.tolist(),
          "cavity_triangle_indices":cavity_tris,"cavity_triangles":cavity_connectivity,
          "fixed_nodes":fixed,"volume_mm3":mesh_volume,
          "cad_volume_mm3":float(cad_volume),"minSICN":float(min(quality)),"mesh_size_mm":size}
    (Path(output)/"mesh.json").write_text(json.dumps(mesh,indent=2),encoding="utf-8")
    return mesh

def cavity_topology(nodes, triangles):
    """Validate a single oriented closed shell; preserve its input winding."""
    from collections import defaultdict
    if not triangles:
        raise ValueError("empty cavity surface")
    edge_faces = {}
    faces = set()
    vertex_links = defaultdict(dict)
    origin=nodes[triangles[0][0]] if all(type(i) is int and 0<=i<len(nodes) for i in triangles[0]) and triangles[0] else None
    if origin is None:
        raise ValueError("invalid cavity connectivity")
    terms=[]
    for face_index, tri in enumerate(triangles):
        if len(tri)!=3 or any(type(i) is not int or not 0<=i<len(nodes) for i in tri) or len(set(tri))!=3:
            raise ValueError("invalid cavity connectivity")
        key=tuple(sorted(tri))
        if key in faces:
            raise ValueError("duplicate cavity triangle")
        faces.add(key)
        pts=[nodes[i] for i in tri]
        if any(len(p)!=3 or not all(math.isfinite(v) for v in p) for p in pts):
            raise ValueError("invalid cavity coordinates")
        a,b,c=([p[k]-origin[k] for k in range(3)] for p in pts)
        u=[b[k]-a[k] for k in range(3)]
        v=[c[k]-a[k] for k in range(3)]
        cross=lambda x,y: (x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0])
        if math.hypot(*cross(u,v))==0:
            raise ValueError("degenerate cavity triangle")
        terms.append(sum(x*y for x,y in zip(a,cross(b,c)))/6)
        for vertex, i, j in zip(tri, tri[1:] + tri[:1], tri[2:] + tri[:2]):
            if (i, j) in edge_faces:
                raise ValueError("cavity surface is not consistently closed")
            edge_faces[i, j] = face_index
            vertex_links[vertex][i] = j

    face_neighbors = [[] for _ in triangles]
    for (i, j), face_index in edge_faces.items():
        neighbor = edge_faces.get((j, i))
        if neighbor is None:
            raise ValueError("cavity surface is not consistently closed")
        face_neighbors[face_index].append(neighbor)

    # Oriented edge pairing makes each vertex link a union of directed cycles.
    # Following one cycle must visit every neighbor of that vertex.
    for vertex, link in vertex_links.items():
        current = next(iter(link))
        seen = set()
        while current not in seen:
            seen.add(current)
            current = link[current]
        if len(seen) != len(link):
            raise ValueError(f"non-manifold cavity vertex: {vertex}")

    seen = {0}
    pending = [0]
    while pending:
        for neighbor in face_neighbors[pending.pop()]:
            if neighbor not in seen:
                seen.add(neighbor)
                pending.append(neighbor)
    if len(seen) != len(triangles):
        raise ValueError("disconnected cavity surface")
    volume=math.fsum(terms)
    if not math.isfinite(volume) or volume==0:
        raise ValueError("invalid cavity signed volume")
    return {"closed":True,"signed_volume_mm3":volume,
            "orientation":"outward" if volume>0 else "inward"}

def write_scene(mesh,output,pressure_kpa=20,young_kpa=18.34,poisson=.45,density_kg_m3=1000,dt_s=.01,duration_s=1.0):
    pressure=_number(pressure_kpa,"pressure",0,1000);young=_number(young_kpa,"young modulus",1,10000)
    poisson=_number(poisson,"poisson",0,.49);density=_number(density_kg_m3,"density",1,5000)
    dt=_number(dt_s,"time step",1e-4,1);duration=_number(duration_s,"duration",.01,10)
    topology=cavity_topology(mesh["nodes_mm"],mesh["cavity_triangles"])
    mass=density*mesh["volume_mm3"]*1e-9
    scene={"schema":"biosoft.softrobot.sofa/1","units":{"length":"mm","pressure":"kPa","time":"s","mass":"kg"},
           "body":{"nodes_mm":mesh["nodes_mm"],"tetrahedra":mesh["tetrahedra"],"volume_mm3":mesh["volume_mm3"]},
           "cavity":{"triangles":mesh["cavity_triangles"],"pressure_kpa":pressure,**topology},
           "fixation":{"nodes":mesh["fixed_nodes"],"directions":[1,1,1]},
           "material":{"model":"corotational_tetra","young_kpa":young,"poisson":poisson,
                       "density_kg_m3":density,"total_mass_kg":mass},
           "solver":{"dt_s":dt,"duration_s":duration,"gravity_mm_s2":[0,0,-9810],
                     "rayleigh_stiffness":.1,"rayleigh_mass":.1},
           "scope":"scene generation only; not a solver result, pressure rating or manufacturing release"}
    (Path(output)/"scene.json").write_text(json.dumps(scene,indent=2),encoding="utf-8")
    runner=Path(output)/"run_sofa.py"
    runner.write_text('''"""Generated SofaPython3 scene for the stock SOFA 26.06.00 release."""
import argparse
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGINS = %r


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def determinants(nodes, tetrahedra):
    import numpy as np
    points = nodes[tetrahedra]
    return np.linalg.det(points[:, 1:] - points[:, :1])


def cavity_volume(nodes, triangles):
    import numpy as np
    points = nodes[triangles] - nodes[triangles[0, 0]]
    return float(np.einsum("ij,ij->i", points[:, 0],
                          np.cross(points[:, 1], points[:, 2])).sum() / 6)


def mean_step_pressure_kpa(target_kpa, ramp_s, start_s, dt_s):
    """Average a linear ramp and hold over a single integration interval."""
    if ramp_s <= start_s:
        return target_kpa
    ramp_dt = min(dt_s, ramp_s - start_s)
    ramp_fraction = ramp_dt / dt_s
    mean_ramp_fraction = (start_s + 0.5 * ramp_dt) / ramp_s
    return target_kpa * ((1.0 - ramp_fraction) + ramp_fraction * mean_ramp_fraction)


def solve(evidence, pressure_ramp_s):
    import numpy as np
    import Sofa
    import Sofa.Core
    import Sofa.Simulation
    import SofaRuntime

    scene_bytes = (HERE / "scene.json").read_bytes()
    evidence["scene_sha256"] = hashlib.sha256(scene_bytes).hexdigest()
    S = json.loads(scene_bytes)
    version = Sofa.GetVersion()
    evidence["sofa_version"] = version
    if version not in ("v26.06", "v26.06.00"):
        raise RuntimeError("Pressure calibration requires the stock SOFA 26.06.00 release")
    for plugin in PLUGINS:
        if not SofaRuntime.importPlugin(plugin):
            raise RuntimeError("Required SOFA plugin unavailable: " + plugin)

    solver = S["solver"]
    dt = solver["dt_s"]
    pressure_kpa = S["cavity"]["pressure_kpa"]
    # Legacy Euler integration applies the SoftRobots multiplier as an impulse.
    raw_command = pressure_kpa * dt
    steps = int(round(solver["duration_s"] / dt))
    evidence.update(dt_s=dt, pressure_kpa=pressure_kpa, raw_command=raw_command,
                    pressure_mapping="legacy_26.06_pressure_kpa_times_dt_s",
                    pressure_ramp_s=pressure_ramp_s,
                    pressure_step_sampling="interval_mean",
                    requested_duration_s=solver["duration_s"], planned_steps=steps)
    if steps < 1 or not math.isclose(steps * dt, solver["duration_s"],
                                       rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError("Duration must be a positive integer multiple of the time step")

    reference = np.asarray(S["body"]["nodes_mm"], dtype=float)
    tetrahedra = np.asarray(S["body"]["tetrahedra"], dtype=int)
    triangles = np.asarray(S["cavity"]["triangles"], dtype=int)
    # Preserve the saved winding and give the pressure constraint outward faces.
    if S["cavity"]["orientation"] == "inward":
        triangles = triangles[:, ::-1]
    evidence["input_cavity_orientation"] = S["cavity"]["orientation"]
    reference_det = determinants(reference, tetrahedra)
    if not np.isfinite(reference_det).all() or np.any(reference_det == 0):
        raise ValueError("Invalid reference tetrahedra")
    volume = cavity_volume(reference, triangles)
    if not math.isfinite(volume) or volume <= 0:
        raise ValueError("Invalid reference cavity volume")
    evidence["initial_cavity_volume_mm3"] = volume

    root = Sofa.Core.Node("root")
    root.dt.value = dt
    root.gravity.value = solver["gravity_mm_s2"]
    root.addObject("FreeMotionAnimationLoop")
    root.addObject("BlockGaussSeidelConstraintSolver", maxIterations=100, tolerance=1e-12)
    body = root.addChild("body")
    body.addObject("EulerImplicitSolver", rayleighStiffness=solver["rayleigh_stiffness"],
                   rayleighMass=solver["rayleigh_mass"])
    body.addObject("SparseLDLSolver", name="linear", template="CompressedRowSparseMatrixMat3x3")
    dofs = body.addObject("MechanicalObject", name="dofs", template="Vec3d",
                          position=S["body"]["nodes_mm"])
    body.addObject("MeshTopology", name="topology", tetrahedra=S["body"]["tetrahedra"],
                   triangles=triangles.tolist())
    body.addObject("TetrahedronFEMForceField", name="FEM", method="large",
                   youngModulus=S["material"]["young_kpa"], poissonRatio=S["material"]["poisson"])
    body.addObject("UniformMass", name="mass", totalMass=S["material"]["total_mass_kg"])
    body.addObject("PartialFixedProjectiveConstraint", name="fix",
                   indices=S["fixation"]["nodes"], fixedDirections="1 1 1")
    body.addObject("LinearSolverConstraintCorrection", linearSolver="@linear")
    cavity = body.addObject("SurfacePressureConstraint", name="cavity",
                            triangles=triangles.tolist(),
                            value=[0.0 if pressure_ramp_s else raw_command], valueType="pressure")

    Sofa.Simulation.init(root)
    try:
        pressure_value = cavity.findData("value")
        for index in range(1, steps + 1):
            commanded_kpa = mean_step_pressure_kpa(pressure_kpa, pressure_ramp_s,
                                                    (index - 1) * dt, dt)
            commanded_raw = commanded_kpa * dt
            step = {"step": index, "expected_time_s": index * dt,
                    "pressure_command_kpa": commanded_kpa, "raw_command": commanded_raw}
            evidence["steps"].append(step)
            if pressure_ramp_s:
                pressure_value.value = [commanded_raw]
            Sofa.Simulation.animate(root, dt)
            time = float(root.time.value)
            if not math.isclose(time, index * dt, rel_tol=1e-9, abs_tol=1e-12):
                raise RuntimeError("Unexpected solver time at step {}".format(index))
            step["time_s"] = time
            raw_readback = float(cavity.pressure.value)
            physical_readback = raw_readback / dt
            if not math.isfinite(physical_readback):
                raise RuntimeError("Non-finite pressure readback at step {}".format(index))
            step["raw_readback"] = raw_readback
            step["pressure_readback_kpa"] = physical_readback
            if not math.isclose(physical_readback, commanded_kpa, rel_tol=1e-6, abs_tol=1e-9):
                raise RuntimeError("Pressure readback mismatch at step {}".format(index))
            current = np.asarray(dofs.position.value, dtype=float)
            if current.shape != reference.shape or not np.isfinite(current).all():
                raise RuntimeError("Invalid node positions at step {}".format(index))
            if not np.isfinite(np.asarray(dofs.velocity.value)).all():
                raise RuntimeError("Non-finite node velocities at step {}".format(index))
            displacement = float(np.linalg.norm(current - reference, axis=1).max())
            if not math.isfinite(displacement):
                raise RuntimeError("Non-finite displacement at step {}".format(index))
            step["max_displacement_mm"] = displacement
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                jacobians = determinants(current, tetrahedra) / reference_det
            if not np.isfinite(jacobians).all():
                raise RuntimeError("Non-finite tetrahedron Jacobians at step {}".format(index))
            worst_tet = int(jacobians.argmin())
            step["minimum_relative_jacobian"] = float(jacobians[worst_tet])
            step["minimum_relative_jacobian_tetrahedron_index"] = worst_tet
            step["inverted_or_collapsed_tetrahedra"] = int(np.count_nonzero(jacobians <= 0))
            if step["inverted_or_collapsed_tetrahedra"]:
                raise RuntimeError("Inverted or collapsed tetrahedra at step {}".format(index))
            volume = cavity_volume(current, triangles)
            if not math.isfinite(volume):
                raise RuntimeError("Non-finite cavity volume at step {}".format(index))
            step["cavity_volume_mm3"] = volume
            if volume <= 0:
                raise RuntimeError("Non-positive cavity volume at step {}".format(index))
        return current.tolist()
    finally:
        Sofa.Simulation.unload(root)


def main(pressure_ramp_s=0.0):
    if not math.isfinite(pressure_ramp_s) or pressure_ramp_s < 0:
        raise ValueError("Pressure ramp duration must be finite and nonnegative")
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    final_positions = out / "final_positions.json"
    report = out / "sofa_run.json"
    evidence = {"schema": "biosoft.softrobot.sofa-run/1", "status": "RUNNING", "steps": [],
                "scope": "Numerical run only; not a stability or engineering acceptance"}
    write_json(report, evidence)
    final_positions.unlink(missing_ok=True)
    try:
        write_json(final_positions, solve(evidence, pressure_ramp_s))
    except Exception as error:
        evidence.update(status="FAILED", error=str(error))
        write_json(report, evidence)
        raise
    evidence["status"] = "COMPLETED"
    write_json(report, evidence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pressure-ramp-s", type=float, default=0.0,
                        help="Seconds to ramp from zero to the scene pressure (default: step load)")
    main(parser.parse_args().pressure_ramp_s)
''' % (PLUGINS,),encoding="utf-8")
    report={"schema":"biosoft.softrobot.report/1","status":"SCENE_GENERATED","sofa_runtime_verified":False,
            "nodes":len(mesh["nodes_mm"]),"tetrahedra":len(mesh["tetrahedra"]),
            "cavity_triangles":len(mesh["cavity_triangles"]),"cavity_topology":topology,"fixed_nodes":len(mesh["fixed_nodes"]),
            "volume_mm3":mesh["volume_mm3"],"cad_volume_mm3":mesh["cad_volume_mm3"],
            "minSICN":mesh["minSICN"],"pressure_kpa":pressure,"young_kpa":young,"poisson":poisson,
            "total_mass_kg":mass,"scope":scene["scope"]}
    (Path(output)/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    return report

def build_softrobot(outer_mm,cavity_mm,output,mesh_size_mm=2.5,pressure_kpa=20,
                    young_kpa=18.34,poisson=.45,density_kg_m3=1000,dt_s=.01,duration_s=1.0):
    out=Path(output)
    if out.exists():raise ValueError("output directory already exists")
    out.mkdir(parents=True)
    body=hollow_box(outer_mm,cavity_mm,out)
    mesh=mesh_hollow(body["step"],body["outer_mm"],body["cavity_mm"],out,mesh_size_mm)
    report=write_scene(mesh,out,pressure_kpa,young_kpa,poisson,density_kg_m3,dt_s,duration_s)
    report["step_sha256"]=hashlib.sha256(body["step"].read_bytes()).hexdigest()
    report["mesh_sha256"]=hashlib.sha256((out/"mesh.msh").read_bytes()).hexdigest()
    (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    return report
