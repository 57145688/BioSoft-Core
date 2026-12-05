"""Finite-element postprocessing for the internal Tet4 benchmark; no extra dependencies."""
import math,itertools,json,struct,hashlib
from pathlib import Path
from biosoft_tet_mesh import box_mesh,determinant,sub,cross,dot

def mesh_digest(mesh):
    return hashlib.sha256(json.dumps(mesh,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def postprocess(mesh,result,deformation_scale=1.0):
    if mesh!=box_mesh(mesh["size_mm"],mesh["divisions"]):raise ValueError("canonical box mesh required")
    if result["solver"]!="internal_tet4_linear_elastic" or result["mesh_sha256"]!=mesh_digest(mesh):
        raise ValueError("result does not belong to mesh")
    if type(deformation_scale) not in (int,float) or not math.isfinite(deformation_scale) or not 0<=deformation_scale<=100:
        raise ValueError("display scale must be 0..100")
    pts=mesh["nodes_mm"];cells=mesh["elements"]
    u=result["displacements_mm"];s=result["element_stress_pa"]
    if result["stress_order"]!=["xx","yy","zz","xy","yz","xz"]:raise ValueError("unexpected stress convention")
    if len(u)!=len(pts) or len(s)!=len(cells) or any(len(v)!=3 for v in u) or any(len(v)!=6 for v in s):
        raise ValueError("incomplete FE field")
    if not all(math.isfinite(x) for row in u+s for x in row):raise ValueError("nonfinite FE field")
    xyz=[[a+deformation_scale*b for a,b in zip(p,v)] for p,v in zip(pts,u)]
    if any(determinant([xyz[i] for i in t])<=0 for t in cells):raise ValueError("display scale inverts tetrahedra")
    vm=[math.sqrt(((a-b)**2+(b-c)**2+(c-a)**2)/2+3*(d*d+e*e+f*f)) for a,b,c,d,e,f in s]
    mag=[math.hypot(*v) for v in u]
    owners={}
    for k,tet in enumerate(cells):
        for tri in itertools.combinations(tet,3):
            key=tuple(sorted(tri))
            if key in owners:owners[key]=None;continue
            face=list(tri)
            a,b,c=[xyz[i] for i in face]
            opp=xyz[next(i for i in tet if i not in tri)]
            if dot(cross(sub(b,a),sub(c,a)),sub(opp,a))>0:face[1],face[2]=face[2],face[1]
            owners[key]=(face,k)
    surface=[owners[tuple(f)] for f in mesh["boundary_faces"]]
    return {"mesh_sha256":mesh_digest(mesh),"reference_nodes_mm":pts,"display_nodes_mm":xyz,"elements":cells,
        "surface":[{"nodes":f,"element":k} for f,k in surface],"displacements_mm":u,"element_stress_pa":s,
        "displacement_magnitude_mm":mag,"von_mises_pa":vm,"deformation_scale":deformation_scale,
        "material_id":result["material_id"],"material_revision":result["material_revision"],
        "scope":"visualization of internal small-strain FE benchmark; not manufacturing or solver certification"}

def vtk_text(data):
    pts=data["display_nodes_mm"];cells=data["elements"]
    line=lambda v:" ".join(format(x,".17g") for x in v)
    rows=["# vtk DataFile Version 3.0","BioSoft display scale "+str(data["deformation_scale"]),"ASCII","DATASET UNSTRUCTURED_GRID",
        "POINTS "+str(len(pts))+" double",*[line(v) for v in pts],
        "CELLS "+str(len(cells))+" "+str(5*len(cells)),*["4 "+" ".join(map(str,t)) for t in cells],
        "CELL_TYPES "+str(len(cells)),*["10"]*len(cells),
        "POINT_DATA "+str(len(pts)),"VECTORS displacement_mm double",*[line(v) for v in data["displacements_mm"]],
        "SCALARS displacement_magnitude_mm double 1","LOOKUP_TABLE default",*[line([v]) for v in data["displacement_magnitude_mm"]],
        "CELL_DATA "+str(len(cells)),"SCALARS von_mises_pa double 1","LOOKUP_TABLE default",*[line([v]) for v in data["von_mises_pa"]],
        "TENSORS stress_pa double"]
    for a,b,c,d,e,f in data["element_stress_pa"]:rows.extend([line([a,d,f]),line([d,b,e]),line([f,e,c])])
    return "\n".join(rows)+"\n"

def _color(t):
    # Piecewise linear blue -> cyan -> yellow -> red, linear RGB.
    stops=((.03,.1,.65),(0,.65,.8),(.85,.8,.05),(.75,.03,.01))
    j=min(2,int(t*3));w=t*3-j
    return [a+(b-a)*w for a,b in zip(stops[j],stops[j+1])]

def glb_bytes(data,field):
    if field not in ("displacement_magnitude_mm","von_mises_pa"):raise ValueError("unsupported field")
    values=data[field];lo=min(values);hi=max(values)
    constant=hi-lo<=max(1e-12,abs(hi)*1e-9)
    coords=[];colors=[];normals=[]
    for face in data["surface"]:
        tri=face["nodes"];k=face["element"]
        # right-handed Z-up CAD to Y-up glTF: (x,y,z)->(x,z,-y), mm->m.
        p=[(data["display_nodes_mm"][i][0]*.001,data["display_nodes_mm"][i][2]*.001,-data["display_nodes_mm"][i][1]*.001) for i in tri]
        n=cross(sub(p[1],p[0]),sub(p[2],p[0]));length=math.hypot(*n)
        if length<=0:raise ValueError("degenerate display face")
        for i,v in zip(tri,p):
            val=values[i if field=="displacement_magnitude_mm" else k]
            t=.5 if constant else max(0,min(1,(val-lo)/(hi-lo)))
            coords.append(v);normals.append([a/length for a in n]);colors.append(_color(t))
    blocks=[b"".join(struct.pack("<3f",*v) for v in rows) for rows in (coords,normals,colors)]
    views=[];offset=0
    for block in blocks:
        views.append({"buffer":0,"byteOffset":offset,"byteLength":len(block),"target":34962});offset+=len(block)
    access=[{"bufferView":i,"componentType":5126,"count":len(coords),"type":"VEC3"} for i in range(3)]
    access[0].update(min=[min(p[i] for p in coords) for i in range(3)],max=[max(p[i] for p in coords) for i in range(3)])
    doc={"asset":{"version":"2.0","generator":"BioSoft FE postprocess"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],
        "meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"COLOR_0":2},"mode":4,"material":0}]}],
        "materials":[{"pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0,"roughnessFactor":1}}],
        "buffers":[{"byteLength":offset}],"bufferViews":views,"accessors":access}
    j=json.dumps(doc,separators=(",",":"),allow_nan=False).encode();j+=b" "*(-len(j)%4)
    b=b"".join(blocks)
    raw=struct.pack("<4sII",b"glTF",2,12+8+len(j)+8+len(b))+struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(b),b"BIN\0")+b
    return raw,{"field":field,"min":lo,"max":hi,"constant_field":constant,"display_color":"linear RGB blue-cyan-yellow-red; constant midpoint"}

def export_fields(data,folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    names=["fields.vtk","fields.json","displacement.glb","displacement.json","stress.glb","stress.json"]
    if any((folder/n).exists() for n in names):raise FileExistsError("existing FE visualization artifacts")
    (folder/"fields.vtk").write_text(vtk_text(data),encoding="ascii")
    (folder/"fields.json").write_text(json.dumps(data,indent=2,allow_nan=False),encoding="utf-8")
    reports={}
    for name,field in (("displacement","displacement_magnitude_mm"),("stress","von_mises_pa")):
        raw,meta=glb_bytes(data,field);filename=name+".glb"
        (folder/filename).write_bytes(raw)
        report={"status":"PASS","scope":"FE display artifact generation only","representation":"fe_surface_visualization",
                "glb_units":"m","coordinate_mapping":"(x,y,z) mm -> (x,z,-y) m","deformation_scale":data["deformation_scale"],
                "mesh_sha256":data["mesh_sha256"],"material_id":data["material_id"],"material_revision":data["material_revision"],
                **meta,"artifacts":{filename:{"size_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}}}
        (folder/(name+".json")).write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
        reports[name]=report
    return reports
