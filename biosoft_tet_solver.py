"""Small dense 3D linear-elastic tetrahedral traction benchmark; N, mm, MPa internally."""
import math
from biosoft_tet_mesh import box_mesh,sub,cross,dot,determinant
from biosoft_material_library import validate_material
from biosoft_fe_postprocess import mesh_digest

def constitutive(young_mpa,nu):
    lam=young_mpa*nu/((1+nu)*(1-2*nu));mu=young_mpa/(2*(1+nu))
    return [[(lam+(2*mu if i==j else 0)) if i<3 and j<3 else (mu if i==j else 0) for j in range(6)] for i in range(6)]

def element_b(p):
    det=determinant(p)
    if det<=0:raise ValueError("nonpositive tetrahedron")
    a,b,c=(sub(x,p[0]) for x in p[1:])
    g=[[x/det for x in v] for v in (cross(b,c),cross(c,a),cross(a,b))]
    g=[[-sum(v[i] for v in g) for i in range(3)]]+g
    B=[[0.0]*12 for _ in range(6)]
    for i,(x,y,z) in enumerate(g):
        k=3*i
        B[0][k]=x;B[1][k+1]=y;B[2][k+2]=z
        B[3][k]=y;B[3][k+1]=x
        B[4][k+1]=z;B[4][k+2]=y
        B[5][k]=z;B[5][k+2]=x
    return B,det/6

def solve_spd(A,b):
    n=len(b);L=[[0.0]*n for _ in range(n)]
    threshold=max(A[i][i] for i in range(n))*1e-13
    for i in range(n):
        for j in range(i+1):
            s=A[i][j]-sum(L[i][k]*L[j][k] for k in range(j))
            if i==j:
                if not math.isfinite(s) or s<=threshold:raise ValueError("singular or ill-conditioned benchmark stiffness")
                L[i][j]=math.sqrt(s)
            else:L[i][j]=s/L[j][j]
    y=[0.0]*n;x=[0.0]*n
    for i in range(n):y[i]=(b[i]-dot(L[i][:i],y[:i]))/L[i][i]
    for i in reversed(range(n)):x[i]=(y[i]-sum(L[j][i]*x[j] for j in range(i+1,n)))/L[i][i]
    return x

def solve_traction(mesh,material,traction_pa):
    # Only the canonical structured box is accepted in this bounded benchmark.
    if mesh!=box_mesh(mesh["size_mm"],mesh["divisions"]):raise ValueError("unsupported or modified mesh")
    m=validate_material(material)
    if m["model"]!="linear_elastic":raise ValueError("linear elastic material required")
    E=m["parameters"]["young_pa"];nu=m["parameters"]["poisson"]
    if not -.9<=nu<=.45:raise ValueError("benchmark Poisson ratio outside supported range")
    if type(traction_pa) not in (int,float) or not math.isfinite(traction_pa) or abs(traction_pa/E)>.02:
        raise ValueError("traction exceeds small-strain benchmark range")
    pts=mesh["nodes_mm"];lx,ly,lz=mesh["size_mm"]
    n=3*len(pts);K=[[0.0]*n for _ in range(n)];F=[0.0]*n
    D=constitutive(E/1e6,nu);edata=[]
    for tet in mesh["elements"]:
        B,V=element_b([pts[i] for i in tet])
        DB=[[sum(D[i][k]*B[k][j] for k in range(6)) for j in range(12)] for i in range(6)]
        ids=[3*i+j for i in tet for j in range(3)]
        for a in range(12):
            for b in range(12):
                K[ids[a]][ids[b]]+=V*sum(B[k][a]*DB[k][b] for k in range(6))
        edata.append((ids,B,V))
    for face in mesh["boundary_faces"]:
        p=[pts[i] for i in face]
        if all(abs(v[0]-lx)<=lx*1e-12 for v in p):
            area=math.hypot(*cross(sub(p[1],p[0]),sub(p[2],p[0])))/2
            for i in face:F[3*i]+=traction_pa/1e6*area/3
    fixed={3*i for i,p in enumerate(pts) if p[0]==0}
    origin=pts.index([0,0,0]);anchor=pts.index([0,ly,0])
    fixed.update((3*origin+1,3*origin+2,3*anchor+2))
    free=[i for i in range(n) if i not in fixed]
    x=solve_spd([[K[i][j] for j in free] for i in free],[F[i] for i in free])
    u=[0.0]*n
    for i,v in zip(free,x):u[i]=v
    residual=[dot(row,u)-f for row,f in zip(K,F)]
    free_res=max(abs(residual[i]) for i in free)
    end=[u[3*i] for i,p in enumerate(pts) if abs(p[0]-lx)<=lx*1e-12]
    stress=[]
    for ids,B,V in edata:
        strain=[dot(row,[u[i] for i in ids]) for row in B]
        stress.append([dot(row,strain)*1e6 for row in D])
    ref=traction_pa/E*lx;mean=sum(end)/len(end)
    exact=[v for p in pts for v in (traction_pa/E*p[0],-nu*traction_pa/E*p[1],-nu*traction_pa/E*p[2])]
    values=u+residual+[v for row in stress for v in row]
    if not all(math.isfinite(v) for v in values):raise ValueError("nonfinite FE result")
    return {"solver":"internal_tet4_linear_elastic","mesh_sha256":mesh_digest(mesh),"material_id":m["id"],"material_revision":m["revision"],
        "node_count":len(pts),"element_count":len(edata),"displacements_mm":[u[i:i+3] for i in range(0,n,3)],
        "element_stress_pa":stress,"stress_order":["xx","yy","zz","xy","yz","xz"],
        "loaded_face_mean_ux_mm":mean,"analytical_ux_mm":ref,
        "max_displacement_error_mm":max(abs(a-b) for a,b in zip(u,exact)),
        "applied_force_n":sum(F),"support_reaction_x_n":sum(residual[i] for i in fixed if i%3==0),
        "free_residual_max_n":free_res,"strain_energy_j":.5*dot(u,F)/1000,
        "scope":"structured box uniaxial traction, small strain; no general meshing, nonlinear deformation, contact or external solver"}
