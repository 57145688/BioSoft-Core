"""Bounded FE exterior face fields for desktop preview, not a volumetric contour solver."""
import math,itertools
def exterior_field(mesh,result,field):
    if result["schema"]!="biosoft.laminate_patch/1" or field not in ("uz","szz"):
        raise ValueError("unsupported result field")
    points=mesh["nodes_mm"];cells=mesh["elements"]
    dis=result["displacements_mm"];stress=result["element_stress_pa"]
    if len(dis)!=len(points) or len(stress)!=len(cells) or result["stress_order"]!=["xx","yy","zz","xy","yz","xz"]:
        raise ValueError("result dimensions mismatch")
    if any(len(v)!=3 or not all(math.isfinite(x) for x in v) for v in dis) or any(len(v)!=6 or not all(math.isfinite(x) for x in v) for v in stress):
        raise ValueError("invalid result vectors")
    owners={}
    for i,t in enumerate(cells):
        for f in itertools.combinations(t,3):
            owners.setdefault(tuple(sorted(f)),[]).append(i)
    faces=[]
    values=[v[2] for v in (dis if field=="uz" else stress)]
    lo,hi=min(values),max(values)
    if math.isclose(lo,hi,rel_tol=1e-10,abs_tol=1e-12):lo=hi=(lo+hi)/2
    for tri in mesh["boundary_faces"]:
        ids=owners[tuple(sorted(tri))]
        if len(ids)!=1:raise ValueError("not exterior")
        val=sum(values[n] for n in tri)/3 if field=="uz" else values[ids[0]]
        faces.append({"nodes":tri,"value":val,"color":field_color(val,lo,hi)})
    return {"points":points,"faces":faces,"minimum":lo,"maximum":hi,"units":"mm" if field=="uz" else "Pa","field":field,"scope":"undeformed exterior face averages; synthetic benchmark"}
def field_color(v,lo,hi):
    t=.5 if hi==lo else max(0,min(1,(v-lo)/(hi-lo)))
    palette=((39,76,160),(33,164,194),(97,190,119),(246,208,65),(208,65,52))
    x=t*4;i=min(3,int(x));f=x-i
    return "#"+"".join("%02x"%round(a+(b-a)*f) for a,b in zip(palette[i],palette[i+1]))
def face_depth(points,view,azimuth,elevation):
    x,y,z=[sum(p[a] for p in points)/len(points) for a in range(3)]
    if view=="Top":return z
    if view=="Front":return -y
    if view=="Right":return x
    a,e=map(math.radians,(azimuth,elevation))
    return x*math.cos(e)*math.cos(a)+y*math.cos(e)*math.sin(a)+z*math.sin(e)
