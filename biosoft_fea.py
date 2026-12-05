"""3D tetrahedral linear elasticity, SI units. Synthetic coupons only."""
import math,json
from pathlib import Path

def solve_layers(layers, width_mm=10., displacement_mm=.05, divisions=4, output=None):
    import numpy as np
    import skfem as fem
    from skfem.models.elasticity import linear_elasticity,lame_parameters
    from skfem import MeshTet,ElementTetP1,ElementVector,Basis,asm,condense,solve
    if not 1<=len(layers)<=10 or type(divisions) is not int or not 2<=divisions<=12:raise ValueError("invalid discretization")
    if not all(math.isfinite(v) and v>0 for v in (width_mm,displacement_mm)):raise ValueError("invalid geometry/load")
    for layer in layers:
        if not all(math.isfinite(layer[k]) and layer[k]>0 for k in ("thickness_mm","young_pa")):raise ValueError("invalid layer")
    length=sum(x["thickness_mm"] for x in layers)
    if displacement_mm/length>.02:raise ValueError("small strain benchmark only")
    width=width_mm*1e-3; delta=displacement_mm*1e-3
    z=[0.]
    for layer in layers:z.extend(np.linspace(z[-1],z[-1]+layer["thickness_mm"]*1e-3,divisions+1)[1:])
    m=MeshTet.init_tensor(np.linspace(0,width,divisions+1),np.linspace(0,width,divisions+1),np.array(z))
    basis=Basis(m,ElementVector(ElementTetP1()))
    centers=m.p[2,m.t].mean(axis=0)
    K=None; start=0.
    for layer in layers:
        end=start+layer["thickness_mm"]*1e-3
        ids=np.flatnonzero((centers>=start)&(centers<end))
        if not len(ids):raise ValueError("empty layer")
        part=asm(linear_elasticity(*lame_parameters(layer["young_pa"],0.0)),basis.with_elements(ids))
        K=part if K is None else K+part
        start=end
    # nu=0, lateral faces free; symmetry constraints remove rigid translations.
    ux=basis.get_dofs(lambda x:np.isclose(x[0],0)).all(["u^1"])
    uy=basis.get_dofs(lambda x:np.isclose(x[1],0)).all(["u^2"])
    bot=basis.get_dofs(lambda x:np.isclose(x[2],0)).all(["u^3"])
    top=basis.get_dofs(lambda x:np.isclose(x[2],z[-1])).all(["u^3"])
    D=np.unique(np.concatenate([ux,uy,bot,top]))
    prescribed=np.zeros(basis.N);prescribed[top]=delta
    u=solve(*condense(K,np.zeros(basis.N),x=prescribed,D=D))
    reaction=K@u
    force=float(reaction[top].sum())
    expected=delta*width**2/sum(x["thickness_mm"]*1e-3/x["young_pa"] for x in layers)
    free=np.setdiff1d(np.arange(basis.N),D)
    residual=float(np.linalg.norm(reaction[free]))
    rel=abs(force-expected)/expected
    if rel>1e-6 or residual>max(expected*1e-7,1e-12):raise ValueError("benchmark equilibrium failed")
    disp=u[basis.nodal_dofs].T
    report={"status":"PASS","solver":"scikit-fem "+fem.__version__,"scope":"linear elastic 3D rectangular synthetic coupon, nu=0, small strain; not actuator or tissue qualification","units":"SI","layers":layers,"nodes":int(m.p.shape[1]),"tetrahedra":int(m.t.shape[1]),"reaction_n":force,"analytic_n":expected,"relative_error":rel,"free_residual_n":residual,"displacement_mm":displacement_mm}
    if output is not None:
        out=Path(output);out.mkdir(parents=True,exist_ok=True)
        (out/"fea_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        with (out/"coupon.vtk").open("w",encoding="ascii") as f:
            f.write("# vtk DataFile Version 3.0\nBioSoft coupon SI units\nASCII\nDATASET UNSTRUCTURED_GRID\n")
            f.write(f"POINTS {m.p.shape[1]} double\n");np.savetxt(f,m.p.T)
            n=m.t.shape[1];f.write(f"CELLS {n} {5*n}\n");np.savetxt(f,np.column_stack((np.full(n,4),m.t.T)),fmt="%d")
            f.write(f"CELL_TYPES {n}\n");np.savetxt(f,np.full(n,10),fmt="%d")
            f.write(f"POINT_DATA {m.p.shape[1]}\nVECTORS displacement_m double\n");np.savetxt(f,disp)
    return report
