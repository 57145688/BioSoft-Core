"""Convert current graph results to bounded, display-only wireframe records in mm."""
import math,operator

def wireframe(points,cells,representation,edge_limit=6000):
    if not 1<=len(points)<=200000 or len(cells)>400000:raise ValueError("preview geometry size limit")
    xyz=[tuple(float(x) for x in p) for p in points]
    if any(len(p)!=3 or not all(math.isfinite(x) for x in p) for p in xyz):raise ValueError("invalid preview vertex")
    edges=set()
    for cell in cells:
        t=[operator.index(i) for i in cell]
        if len(t) not in (2,3,4) or len(set(t))!=len(t) or any(i<0 or i>=len(xyz) for i in t):raise ValueError("invalid preview connectivity")
        edges.update(tuple(sorted((a,b))) for i,a in enumerate(t) for b in t[i+1:])
    ordered=sorted(edges)
    count=len(ordered)
    if count>edge_limit:ordered=ordered[::math.ceil(count/edge_limit)]
    return {"points_mm":xyz,"edges":ordered,"edge_count":count,"sampled":len(ordered)<count,"representation":representation}

def brep_preview(shape):
    vertices,faces=shape.tessellate(.1,.1)
    return wireframe([(v.X,v.Y,v.Z) for v in vertices],faces,"BRep tessellation (0.1 mm)")

def display_records(op,value):
    if op=="laminate_regions":
        from biosoft_composite_regions import validate_partition,box_edges
        return [wireframe(*box_edges(r),"Exact rectangular region: "+r["id"]) for r in validate_partition(value)["regions"]]
    if op=="laminate_tet_mesh":
        colors={"lower_face":"#417caa","core":"#b35989","upper_face":"#417caa"}
        records=[]
        for region in value["partition"]["regions"]:
            k=region["id"]
            cells=[t for t,tag in zip(value["elements"],value["element_regions"]) if tag==k]
            used=sorted({i for t in cells for i in t})
            remap={i:j for j,i in enumerate(used)}
            rec=wireframe([value["nodes_mm"][i] for i in used],
                          [[remap[i] for i in t] for t in cells],"Tet4 region: "+k)
            rec.update(region_id=k,color=colors[k])
            records.append(rec)
        return records
    if op=="polyline":
        pts=value["points_mm"]
        return [wireframe(pts,[(i,i+1) for i in range(len(pts)-1)],"Exact polyline")]
    if op=="tet_box":
        return [wireframe(value["nodes_mm"],value["elements"],"Tet4")]
    if op=="tet_visual":
        return [wireframe(value["display_nodes_mm"],value["elements"],"FE display")]
    if op=="body":return [brep_preview(value)]
    if op=="mold":return [brep_preview(shape) for shape in value]
    if op=="implicit_mesh":
        mesh,meta=value
        return [wireframe(mesh.vertices,mesh.faces,"SDF sampled mesh")]
    if op=="outline":
        points=[(x,y,0) for x,y in list(value.exterior.coords)[:-1]]
        return [wireframe(points,[(i,(i+1)%len(points)) for i in range(len(points))],"Outline")]
    return []
