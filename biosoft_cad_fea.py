"""STEP to tetrahedral linear FE benchmark. Units: CAD mm, solver SI.
Small prescribed transverse displacement, not pressure actuation or large deformation.
"""
from pathlib import Path
import hashlib,json,math

def solve_step(step,output,size_mm=3.,young_pa=100000.,poisson=.30,displacement_mm=.05, fixed_axis='z', displacement_axis='x'):
    if fixed_axis not in ('x','y','z') or displacement_axis not in ('x','y','z'):raise ValueError('invalid boundary axis')
    face_axis='xyz'.index(fixed_axis);load_axis='xyz'.index(displacement_axis)
    import numpy as np
    import gmsh
    import skfem as fem
    from skfem.models.elasticity import linear_elasticity,lame_parameters
    from skfem import MeshTet,ElementTetP1,ElementVector,Basis,asm,condense,solve
    step=Path(step).resolve(strict=True);out=Path(output)
    if not all(math.isfinite(x) and x>0 for x in (size_mm,young_pa,displacement_mm)) or not 0<=poisson<=.45:raise ValueError("invalid benchmark settings")
    if not .8<=size_mm<=6 or displacement_mm>.1:raise ValueError("benchmark discretization/load out of range")
    out.mkdir(parents=True,exist_ok=False)
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.NumThreads",2)
        gmsh.model.add("cad")
        gmsh.model.occ.importShapes(str(step))
        gmsh.model.occ.synchronize()
        volumes=gmsh.model.getEntities(3)
        if len(volumes)!=1:raise ValueError("single solid required")
        volume_mm3=gmsh.model.occ.getMass(3,volumes[0][1])
        gmsh.option.setNumber("Mesh.MeshSizeMin",min(.4,size_mm))
        gmsh.option.setNumber("Mesh.MeshSizeMax",size_mm)
        gmsh.option.setNumber("Mesh.ElementOrder",1)
        gmsh.model.mesh.generate(3)
        tags,coords,_=gmsh.model.mesh.getNodes()
        et,conn=gmsh.model.mesh.getElementsByType(4)
        if not len(et) or len(et)>300000:raise ValueError("tetrahedral mesh size outside benchmark limit")
        if len(gmsh.model.mesh.getElements(3)[0])!=1:raise ValueError("non-tetrahedral elements")
        xyz=np.asarray(coords).reshape(-1,3)
        order=np.argsort(tags);sorted_tags=np.asarray(tags)[order]
        ix=np.searchsorted(sorted_tags,np.asarray(conn))
        if np.any(ix>=len(tags)) or not np.array_equal(sorted_tags[ix],conn):raise ValueError("invalid connectivity")
        t=order[ix].reshape(-1,4)
        used,renumber=np.unique(t,return_inverse=True)
        points=xyz[used]*1e-3;t=renumber.reshape(-1,4)
        quality=gmsh.model.mesh.getElementQualities(et,"minSICN")
        if not len(quality) or min(quality)<=0:raise ValueError("invalid tetrahedral quality")
        gmsh.write(str(out/"mesh.msh"))
        gmsh_version=gmsh.__version__
    finally:gmsh.finalize()
    det=np.linalg.det(points[t[:,1:]]-points[t[:,0,None]])
    mesh_volume=float(np.abs(det).sum()/6*1e9)
    if abs(mesh_volume-volume_mm3)/volume_mm3>.05:raise ValueError("mesh vs CAD volume mismatch")
    mesh=MeshTet(points.T,t.T)
    basis=Basis(mesh,ElementVector(ElementTetP1()))
    K=asm(linear_elasticity(*lame_parameters(young_pa,poisson)),basis)
    low,high=points[:,face_axis].min(),points[:,face_axis].max()
    if high-low<1e-3 or displacement_mm*1e-3/(high-low)>.01:raise ValueError('small displacement study only')
    root=basis.get_dofs(lambda x:np.isclose(x[face_axis],low,atol=1e-8,rtol=0)).all()
    tip=basis.get_dofs(lambda x:np.isclose(x[face_axis],high,atol=1e-8,rtol=0)).all([f'u^{load_axis+1}'])
    if np.intersect1d(root,tip).size:raise ValueError('overlapping constraints')
    if len(root)<9 or len(tip)<3:raise ValueError("root or tip face not resolved")
    D=np.unique(np.r_[root,tip]);x=np.zeros(basis.N);x[tip]=displacement_mm*1e-3
    u=solve(*condense(K,np.zeros(basis.N),x=x,D=D))
    if not np.all(np.isfinite(u)):raise ValueError("nonfinite solution")
    reaction=K@u;force=float(reaction[tip].sum());energy=float(.5*u@reaction)
    free=np.setdiff1d(np.arange(basis.N),D)
    residual=float(np.linalg.norm(reaction[free]))
    if force<=0 or energy<=0 or residual>max(1e-8,abs(force)*1e-5):raise ValueError("equilibrium check failed")
    if abs(energy-.5*force*displacement_mm*1e-3)>max(1e-12,energy*1e-5):raise ValueError("work mismatch")
    disp=u[basis.nodal_dofs].T
    # Constant strain/stress per first-order tetrahedron, in SI units.
    from biosoft_stress import linear_tetra_fields
    fields=linear_tetra_fields(mesh.p.T,mesh.t.T,disp,young_pa,poisson)
    root_force=float(reaction[np.intersect1d(root,basis.nodal_dofs[load_axis])].sum())
    if abs(root_force+force)>max(1e-8,abs(force)*1e-5):raise ValueError('global force balance failed')
    report={"status":"PASS","scope":"small prescribed tip displacement; synthetic isotropic linear material; not a pneumatic or hyperelastic prediction","gmsh":gmsh_version,"solver":"scikit-fem "+fem.__version__,"step_sha256":hashlib.sha256(step.read_bytes()).hexdigest(),"mesh_size_mm":size_mm,"nodes":len(points),"tetrahedra":len(t),"minSICN":float(min(quality)),"cad_volume_mm3":volume_mm3,"mesh_volume_mm3":mesh_volume,"young_pa":young_pa,"poisson":poisson,"tip_displacement_mm":displacement_mm,"tip_reaction_n":force,"root_reaction_n":root_force,"fixed_axis":fixed_axis,"displacement_axis":displacement_axis,"max_von_mises_pa":float(fields["von_mises_pa"].max()),"max_equivalent_strain":float(fields["equivalent_strain"].max()),"strain_energy_j":energy,"free_residual_n":residual,"max_displacement_mm":float(np.linalg.norm(disp,axis=1).max()*1000)}
    with (out/"displacement.vtk").open("w",encoding="ascii") as f:
        f.write("# vtk DataFile Version 3.0\nBioSoft STEP benchmark SI\nASCII\nDATASET UNSTRUCTURED_GRID\n")
        f.write(f"POINTS {len(points)} double\n");np.savetxt(f,mesh.p.T)
        f.write(f"CELLS {len(t)} {5*len(t)}\n");np.savetxt(f,np.column_stack((np.full(len(t),4),mesh.t.T)),fmt="%d")
        f.write(f"CELL_TYPES {len(t)}\n");np.savetxt(f,np.full(len(t),10),fmt="%d")
        f.write(f"POINT_DATA {len(points)}\nVECTORS displacement_m double\n");np.savetxt(f,disp)
        f.write(f"CELL_DATA {len(t)}\n")
        for name,values in fields.items():
            f.write(f"SCALARS {name} double 1\nLOOKUP_TABLE default\n");np.savetxt(f,values)
    report["vtk_sha256"]=hashlib.sha256((out/"displacement.vtk").read_bytes()).hexdigest()
    (out/"fea_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("STEP FEA PASS",json.dumps(report))
    return report
