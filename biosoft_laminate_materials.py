"""Laminate coupon material binding and independent constrained-strain FE benchmark."""
import copy
import math
import re
from biosoft_composite_regions import laminate_recipe
from biosoft_laminate_mesh import laminate_mesh, assign_recipe_grades
from biosoft_recipe import recipe, fit_recipe_material
from biosoft_tet_solver import element_b, constitutive, solve_spd
from biosoft_tet_mesh import cross, sub, dot

def bind_coupon_materials(mesh, composite, coupons):
    assignment = assign_recipe_grades(mesh, composite)
    if set(coupons) != {"core","shell"}:
        raise ValueError("both core and shell coupon records required")
    records = {}
    for layer in composite["layers"]:
        role = layer["role"]
        target = layer["recipe"]
        c = coupons[role]
        required = {"grade_id","grade_revision","softener_parts","test_batch_mass_g",
                    "lot_id","test_source","source_sha256","samples","density_kg_m3",
                    "material_id","material_revision","evidence_kind"}
        if set(c) != required:
            raise ValueError("coupon record fields")
        if (c["grade_id"],c["grade_revision"],c["softener_parts"]) != (
            target["grade"]["id"],target["grade"]["revision"],target["softener_parts_per_part_b"]):
            raise ValueError("coupon composition mismatch")
        if c["evidence_kind"] not in ("operator_reported_measurement","synthetic_fixture"):
            raise ValueError("unsupported evidence kind")
        for k in ("lot_id","test_source","source_sha256"):
            if not isinstance(c[k],str) or not c[k].strip():
                raise ValueError("missing coupon provenance "+k)
        if not re.fullmatch(r"[0-9a-f]{64}",c["source_sha256"]):
            raise ValueError("source SHA256 required")
        if len(c["samples"]) > 10000:
            raise ValueError("too many observations")
        # Test batch size need not equal the design BOM batch size.
        batch = recipe(c["grade_id"],c["test_batch_mass_g"],c["softener_parts"])
        identity = {"grade_id":c["grade_id"],"grade_revision":c["grade_revision"],
                    "batch_mass_g":batch["batch_mass_g"],"softener_parts":c["softener_parts"]}
        fit = fit_recipe_material(batch,c["samples"],c["material_id"],c["material_revision"],
                                  c["test_source"]+"; lot "+c["lot_id"]+"; "+c["source_sha256"],
                                  c["density_kg_m3"],identity)
        records[role] = {"coupon":copy.deepcopy(c),"fit":fit["fit"],"material":fit["material"]}
    keys = [(v["material"]["id"],v["material"]["revision"]) for v in records.values()]
    if len(set(keys)) != len(keys):
        raise ValueError("distinct core and shell material identities required")
    roles = {r["id"]:r["role"] for r in mesh["partition"]["regions"]}
    region_materials = {k:records[v]["material"] for k,v in roles.items()}
    return {"schema":"biosoft.laminate_material_binding/1","assignment":assignment,
            "coupons_by_role":records,"region_materials":region_materials,
            "element_material_ids":[region_materials[r]["id"] for r in mesh["element_regions"]],
            "element_material_revisions":[region_materials[r]["revision"] for r in mesh["element_regions"]],
            "constitutive_status":"FIT_BOUND_REVIEW_REQUIRED",
            "evidence_status":"SYNTHETIC_FIXTURE_ONLY" if any(
                v["coupon"]["evidence_kind"]=="synthetic_fixture" for v in records.values()
            ) else "OPERATOR_REPORTED_NOT_INDEPENDENTLY_AUDITED",
            "qualification":"research_only"}

def constrained_patch(mesh, core_young_pa=2000000, face_young_pa=1000000,
                      poisson=.25, traction_pa=10000):
    """Synthetic linear-elastic verification only; all ux/uy fixed, bottom uz fixed.
    Uniform top z traction. Exact layered uniaxial-strain solution, not free compression.
    """
    if mesh != laminate_mesh(mesh["partition"],mesh["divisions"]):
        raise ValueError("modified mesh")
    nums = (core_young_pa,face_young_pa,poisson,traction_pa)
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in nums):
        raise ValueError("finite numeric benchmark inputs required")
    if not 1e3 <= min(core_young_pa,face_young_pa) <= max(core_young_pa,face_young_pa) <= 1e10:
        raise ValueError("Young modulus outside benchmark range")
    if not 0 <= poisson <= .45 or not 0 < abs(traction_pa) <= .01*min(core_young_pa,face_young_pa):
        raise ValueError("small strain benchmark range")
    pts = mesh["nodes_mm"]
    if len(pts)>160:
        raise ValueError("dense benchmark size limit")
    regions = mesh["partition"]["regions"]
    E = {r["id"]:core_young_pa if r["role"]=="core" else face_young_pa for r in regions}
    D = {r:constitutive(v/1e6,poisson) for r,v in E.items()}
    M = {r:v*(1-poisson)/((1+poisson)*(1-2*poisson)) for r,v in E.items()}
    n=len(pts)
    K=[[0.0]*n for _ in range(n)]
    F=[0.0]*n
    edata=[]
    for tet,region in zip(mesh["elements"],mesh["element_regions"]):
        B,V=element_b([pts[i] for i in tet])
        bz=[[row[3*j+2] for j in range(4)] for row in B]
        db=[[sum(D[region][i][k]*bz[k][j] for k in range(6)) for j in range(4)] for i in range(6)]
        for a,ia in enumerate(tet):
            for b,ib in enumerate(tet):
                K[ia][ib]+=V*sum(bz[k][a]*db[k][b] for k in range(6))
        edata.append((tet,region,bz))
    low=regions[0]["lower_mm"][2];high=regions[-1]["upper_mm"][2]
    for tri in mesh["boundary_faces"]:
        if all(pts[i][2]==high for i in tri):
            a,b,c=[pts[i] for i in tri]
            area=math.hypot(*cross(sub(b,a),sub(c,a)))/2
            for i in tri:F[i]+=traction_pa/1e6*area/3
    fixed=[i for i,p in enumerate(pts) if p[2]==low]
    free=[i for i in range(n) if i not in fixed]
    u=[0.0]*n
    for i,v in zip(free,solve_spd([[K[i][j] for j in free] for i in free],[F[i] for i in free])):
        u[i]=v
    residual=[dot(row,u)-f for row,f in zip(K,F)]
    exact=[sum(max(0,min(p[2],r["upper_mm"][2])-r["lower_mm"][2])*traction_pa/M[r["id"]]
               for r in regions) for p in pts]
    stress=[]
    for tet,r,bz in edata:
        strain=[dot(row,[u[i] for i in tet]) for row in bz]
        stress.append([dot(row,strain)*1e6 for row in D[r]])
    expected_force=traction_pa/1e6*mesh["partition"]["parameters"]["length_mm"]*mesh["partition"]["parameters"]["width_mm"]
    exact_lateral=traction_pa*poisson/(1-poisson)
    expected_stress=[exact_lateral,exact_lateral,traction_pa,0,0,0]
    return {"schema":"biosoft.laminate_patch/1","solver":"internal_tet4_constrained_linear",
            "material_basis":"synthetic_benchmark_not_catalog_or_measured","qualification":"research_only",
            "displacements_mm":[[0,0,z] for z in u],"element_stress_pa":stress,
            "stress_order":["xx","yy","zz","xy","yz","xz"],
            "young_pa_by_region":E,"poisson":poisson,"traction_pa":traction_pa,
            "top_mean_uz_mm":sum(u[i] for i,p in enumerate(pts) if p[2]==high)/sum(p[2]==high for p in pts),
            "analytical_uz_mm":max(exact) if traction_pa>0 else min(exact),
            "max_displacement_error_mm":max(abs(a-b) for a,b in zip(u,exact)),
            "max_stress_error_pa":max(abs(a-b) for s in stress for a,b in zip(s,expected_stress)),
            "applied_force_n":sum(F),"analytical_force_n":expected_force,
            "support_reaction_z_n":sum(residual[i] for i in fixed),
            "free_residual_max_n":max(abs(residual[i]) for i in free),
            "scope":"perfect bond; lateral displacement constrained at every node; no external or nonlinear solve"}
