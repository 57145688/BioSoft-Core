"""Structured conforming tetrahedral box mesh, zero-based connectivity, mm."""
import math,itertools

def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def determinant(points):
    a,b,c=(sub(p,points[0]) for p in points[1:])
    return dot(a,cross(b,c))

def box_mesh(size_mm,divisions):
    if len(size_mm)!=3 or not all(type(x) in (float,int) and math.isfinite(x) and .01<=x<=10000 for x in size_mm):
        raise ValueError("three box dimensions in 0.01..10000 mm required")
    if len(divisions)!=3 or not all(type(n) is int and 1<=n<=3 for n in divisions):
        raise ValueError("benchmark supports 1..3 divisions per axis")
    nx,ny,nz=divisions
    pts=[];ids={}
    for i,j,k in itertools.product(range(nx+1),range(ny+1),range(nz+1)):
        ids[i,j,k]=len(pts)
        pts.append([size_mm[0]*i/nx,size_mm[1]*j/ny,size_mm[2]*k/nz])
    cells=[]
    for i,j,k in itertools.product(range(nx),range(ny),range(nz)):
        for order in itertools.permutations(range(3)):
            q=[i,j,k];tet=[ids[tuple(q)]]
            for axis in order:
                q[axis]+=1;tet.append(ids[tuple(q)])
            if determinant([pts[n] for n in tet])<0:tet[1],tet[2]=tet[2],tet[1]
            cells.append(tet)
    faces={}
    for tet in cells:
        for tri in itertools.combinations(tet,3):
            key=tuple(sorted(tri));faces[key]=faces.get(key,0)+1
    boundary=[list(f) for f,count in sorted(faces.items()) if count==1]
    return {"representation":"tet4","units":"mm","size_mm":list(size_mm),"divisions":list(divisions),
            "nodes_mm":pts,"elements":cells,"boundary_faces":boundary,
            "volume_mm3":sum(determinant([pts[n] for n in t])/6 for t in cells)}
