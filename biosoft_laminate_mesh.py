"""Conforming Tet4 mesh of the canonical symmetric laminate, mm; research only."""
import itertools
import math
from biosoft_composite_regions import validate_partition, laminate_recipe
from biosoft_tet_mesh import determinant, cross, sub

def laminate_mesh(partition, divisions=(2, 2, 1)):
    p = validate_partition(partition)
    if len(divisions) != 3 or any(type(n) is not int or not 1 <= n <= 3 for n in divisions):
        raise ValueError("1..3 divisions in x, y, and per layer required")
    nx, ny, nz = divisions
    regions = p["regions"]
    lo, hi = regions[0]["lower_mm"], regions[0]["upper_mm"]
    xs = [lo[0] + (hi[0]-lo[0])*i/nx for i in range(nx+1)]
    ys = [lo[1] + (hi[1]-lo[1])*j/ny for j in range(ny+1)]
    # One global z grid; every interface has one shared node plane.
    zs = [r["lower_mm"][2]+(r["upper_mm"][2]-r["lower_mm"][2])*k/nz
          for r in regions for k in range(nz)] + [regions[-1]["upper_mm"][2]]
    ids = {}
    pts = []
    for i,j,k in itertools.product(range(nx+1),range(ny+1),range(3*nz+1)):
        ids[i,j,k] = len(pts)
        pts.append([xs[i],ys[j],zs[k]])
    cells, tags = [], []
    volumes = {r["id"]:0.0 for r in regions}
    faces = {}
    for i,j,k in itertools.product(range(nx),range(ny),range(3*nz)):
        region = regions[k//nz]["id"]
        for order in itertools.permutations(range(3)):
            q = [i,j,k]
            tet = [ids[tuple(q)]]
            for axis in order:
                q[axis] += 1
                tet.append(ids[tuple(q)])
            d = determinant([pts[n] for n in tet])
            if d < 0:
                tet[1],tet[2] = tet[2],tet[1]
                d = -d
            if not math.isfinite(d) or d <= 0:
                raise ValueError("invalid tetrahedron")
            volumes[region] += d/6
            cells.append(tet)
            tags.append(region)
            for tri in itertools.combinations(tet,3):
                faces.setdefault(tuple(sorted(tri)),[]).append(region)
    boundary, interfaces = [], []
    areas = {tuple(sorted(i["regions"])):0.0 for i in p["interfaces"]}
    for tri, owners in sorted(faces.items()):
        if len(owners) == 1:
            # Reject internal cracks: a boundary triangle must be on an exterior plane.
            if not any(all(math.isclose(pts[n][a], edge, rel_tol=0, abs_tol=1e-10) for n in tri)
                       for a,axis in enumerate((xs,ys,zs)) for edge in (axis[0],axis[-1])):
                raise ValueError("unmatched internal face")
            boundary.append(list(tri))
        elif len(owners) != 2:
            raise ValueError("nonmanifold triangle")
        elif owners[0] != owners[1]:
            key = tuple(sorted(owners))
            if key not in areas:
                raise ValueError("unexpected interface")
            spec = next(i for i in p["interfaces"] if tuple(sorted(i["regions"])) == key)
            if not all(math.isclose(pts[n][2],spec["z_mm"],rel_tol=0,abs_tol=1e-10) for n in tri):
                raise ValueError("interface not on specified plane")
            a,b,c = [pts[n] for n in tri]
            areas[key] += math.hypot(*cross(sub(b,a),sub(c,a)))/2
            interfaces.append({"nodes":list(tri),"regions":list(key)})
    for r in regions:
        if not math.isclose(volumes[r["id"]],r["volume_mm3"],rel_tol=1e-10):
            raise ValueError("region volume mismatch")
    for spec in p["interfaces"]:
        if not math.isclose(areas[tuple(sorted(spec["regions"]))],spec["area_mm2"],rel_tol=1e-10):
            raise ValueError("interface area mismatch")
    return {"schema":"biosoft.laminate_mesh/1","representation":"tet4","units":"mm",
            "partition":p,"divisions":list(divisions),"nodes_mm":pts,"elements":cells,
            "element_regions":tags,"region_volumes_mm3":volumes,"volume_mm3":sum(volumes.values()),
            "boundary_faces":boundary,"interface_faces":interfaces,
            "interface_areas_mm2":{"|".join(k):v for k,v in areas.items()},
            "qualification":"research_only","interface_assumption":"shared_nodes_perfect_bond_idealization_not_tested"}

def assign_recipe_grades(mesh, recipe):
    """Map catalog identities, NOT mechanical parameters, to every element."""
    if mesh != laminate_mesh(mesh["partition"],mesh["divisions"]):
        raise ValueError("modified mesh")
    if recipe["partition"] != mesh["partition"]:
        raise ValueError("recipe partition mismatch")
    grades = recipe["region_grades"]
    expected = laminate_recipe(mesh["partition"], grades["core"], grades["lower_face"], recipe["allowance_percent"])
    if recipe != expected:
        raise ValueError("modified recipe")
    return {"schema":"biosoft.laminate_grade_assignment/1","mesh":mesh,
            "region_grades":grades,"element_grades":[grades[r] for r in mesh["element_regions"]],
            "constitutive_status":"HOLD_MEASURED_MATERIAL_REQUIRED","qualification":"research_only"}
