"""Explicit registry for local, deterministic design operations."""
def outline(p,i):
    if set(i) != set(): raise ValueError("operation input slots mismatch")
    from biosoft_outline import polygon
    return polygon(p["points"])
def axis(p,i):
    if set(i) != {"outline"}: raise ValueError("operation input slots mismatch")
    from biosoft_skeleton import skeleton
    return skeleton(i["outline"],p.get("pitch_mm",0.5))
def body(p,i):
    if set(i) != {"outline"}: raise ValueError("operation input slots mismatch")
    from biosoft_outline import extrude_outline
    return extrude_outline(i["outline"],p["thickness_mm"])
def mold(p,i):
    if set(i) != {"outline"}: raise ValueError("operation input slots mismatch")
    from biosoft_fabrication import mold_candidates
    return mold_candidates(i["outline"],p["thickness_mm"],p["border_mm"],p["floor_mm"])
def material(p,i):
    if set(i) != set(): raise ValueError("operation input slots mismatch")
    from biosoft_materials import fit_neo_hookean
    return fit_neo_hookean(p["samples"])
def network(p,i):
    if set(i) != set(): raise ValueError("operation input slots mismatch")
    from biosoft_function_graph import validate_network
    return validate_network(p["network"])
def implicit(p,i):
    if i:raise ValueError("operation input slots mismatch")
    import copy
    from biosoft_sdf import compile_sdf
    compile_sdf(p["spec"])
    return copy.deepcopy(p["spec"])
def implicit_mesh(p,i):
    if set(i)!={"field"}:raise ValueError("operation input slots mismatch")
    from biosoft_sdf_mesh import reconstruct
    return reconstruct(i["field"],p["lower_mm"],p["upper_mm"],p["pitch_mm"])
OPERATIONS={k:(v,"1") for k,v in {"outline":outline,"skeleton":axis,"body":body,"mold":mold,"material_fit":material,"network_check":network,"implicit":implicit,"implicit_mesh":implicit_mesh}.items()}

def _registered(p,i,fn):
    if i:raise ValueError("operation input slots mismatch")
    return fn(**p)
def sealed_gas(p,i):
    from biosoft_pneumatic import sealed_chamber
    return _registered(p,i,sealed_chamber)
def gas_response(p,i):
    from biosoft_pneumatic import chamber_response
    return _registered(p,i,chamber_response)
def rotary_load(p,i):
    from biosoft_drive import static_rotary_load
    return _registered(p,i,static_rotary_load)
def spring_joint(p,i):
    from biosoft_drive import spring_joint as solve
    return _registered(p,i,solve)
def coupon(p,i):
    if set(i)!={"material"}:raise ValueError("operation input slots mismatch")
    from biosoft_coupon_solver import solve_displacement_coupon
    return solve_displacement_coupon(shear_pa=i["material"]["shear_pa"],**p)
def tendon_length(p,i):
    from biosoft_tendon import path_length_mm
    if i:raise ValueError("operation input slots mismatch")
    return {"length_mm":path_length_mm(p["points"])}
def tendon_drum(p,i):
    if set(i)!={"path"}:raise ValueError("operation input slots mismatch")
    from biosoft_tendon import drum_motion
    return drum_motion(current_mm=i["path"]["length_mm"],**p)
OPERATIONS.update({k:(v,"1") for k,v in {"sealed_gas":sealed_gas,"gas_response":gas_response,"rotary_load":rotary_load,"spring_joint":spring_joint,"coupon":coupon,"tendon_length":tendon_length,"tendon_drum":tendon_drum}.items()})

def assembly_tree(p,i):
    from biosoft_assembly_tree import solve_tree
    return _registered(p,i,solve_tree)
def routed_tendon(p,i):
    if set(i)!={"assembly"}:raise ValueError("operation input slots mismatch")
    from biosoft_assembly_tree import world_path
    from biosoft_tendon import path_length_mm
    points=world_path(i["assembly"],p["anchors"])
    return {"points_mm":points,"length_mm":path_length_mm(points)}
def routed_drum(p,i):
    if set(i)!={"path"}:raise ValueError("operation input slots mismatch")
    from biosoft_tendon import drum_motion
    return drum_motion(current_mm=i["path"]["length_mm"],**p)
def material_record(p,i):
    if set(i)!={"fit"}:raise ValueError("operation input slots mismatch")
    from biosoft_material_library import from_fit
    return from_fit(i["fit"],**p)
OPERATIONS.update({k:(v,"1") for k,v in {"assembly_tree":assembly_tree,"routed_tendon":routed_tendon,"routed_drum":routed_drum,"material_record":material_record}.items()})

def coupled_equilibrium(p,i):
    if set(i)!={"material"}:raise ValueError("operation input slots mismatch")
    from biosoft_coupled_equilibrium import solve_equilibrium
    return solve_equilibrium(material=i["material"],**p)
OPERATIONS["coupled_equilibrium"]=(coupled_equilibrium,"1")

def tet_box(p,i):
    from biosoft_tet_mesh import box_mesh
    return _registered(p,i,box_mesh)
def linear_material(p,i):
    if i:raise ValueError("operation input slots mismatch")
    from biosoft_material_library import validate_material
    record=validate_material(p["record"])
    if record["model"]!="linear_elastic":raise ValueError("linear elastic record required")
    return record
def tet_traction(p,i):
    if set(i)!={"mesh","material"}:raise ValueError("operation input slots mismatch")
    from biosoft_tet_solver import solve_traction
    return solve_traction(i["mesh"],i["material"],**p)
OPERATIONS.update({k:(v,"1") for k,v in {"tet_box":tet_box,"linear_material":linear_material,"tet_traction":tet_traction}.items()})
OPERATIONS["tet_traction"]=(tet_traction,"2")

def tet_visual(p,i):
    if set(i)!={"mesh","solution"}:raise ValueError("operation input slots mismatch")
    from biosoft_fe_postprocess import postprocess
    return postprocess(i["mesh"],i["solution"],**p)
OPERATIONS["tet_visual"]=(tet_visual,"1")

def polyline(p,i):
    from biosoft_construction import polyline as build
    return _registered(p,i,build)
OPERATIONS["polyline"]=(polyline,"1")

def brep_source(p,i):
    from biosoft_brep_nodes import source
    return source(p,i)
def brep_offset(p,i):
    from biosoft_brep_nodes import offset_node
    return offset_node(p,i)
def brep_boundary(p,i):
    from biosoft_brep_nodes import boundary
    return boundary(p,i)
def brep_extrude(p,i):
    from biosoft_brep_nodes import extrude
    return extrude(p,i)
OPERATIONS.update({k:(v,"1") for k,v in {"brep_source":brep_source,"brep_offset":brep_offset,"brep_boundary":brep_boundary,"brep_extrude":brep_extrude}.items()})

def silicone_recipe(p,i):
    from biosoft_recipe import recipe
    return _registered(p,i,recipe)
def composite_recipe(p,i):
    from biosoft_recipe import dual_recipe
    return _registered(p,i,dual_recipe)
def recipe_fit(p,i):
    from biosoft_recipe import fit_recipe_material
    if set(i)!={"recipe"}:raise ValueError("operation input slots mismatch")
    return fit_recipe_material(i["recipe"],**p)
OPERATIONS.update({k:(v,"1") for k,v in {"silicone_recipe":silicone_recipe,"composite_recipe":composite_recipe,"recipe_fit":recipe_fit}.items()})

def laminate_regions(p,i):
    from biosoft_composite_regions import laminate
    return _registered(p,i,laminate)
def laminate_recipe(p,i):
    from biosoft_composite_regions import laminate_recipe as solve
    if set(i)!={"partition"}:raise ValueError("operation input slots mismatch")
    return solve(i["partition"],**p)
OPERATIONS.update({"laminate_regions":(laminate_regions,"1"),"laminate_recipe":(laminate_recipe,"1")})


def laminate_tet_mesh(p,i):
    from biosoft_laminate_mesh import laminate_mesh
    if set(i)!={"partition"}:raise ValueError("operation input slots mismatch")
    return laminate_mesh(i["partition"],**p)
def laminate_grade_assignment(p,i):
    from biosoft_laminate_mesh import assign_recipe_grades
    if p or set(i)!={"mesh","recipe"}:raise ValueError("operation input slots mismatch")
    return assign_recipe_grades(i["mesh"],i["recipe"])
OPERATIONS.update({"laminate_tet_mesh":(laminate_tet_mesh,"1"),"laminate_grade_assignment":(laminate_grade_assignment,"1")})


def laminate_material_binding(p,i):
    from biosoft_laminate_materials import bind_coupon_materials
    if set(i)!={"mesh","recipe"}:raise ValueError("operation input slots mismatch")
    return bind_coupon_materials(i["mesh"],i["recipe"],**p)
def laminate_constrained_patch(p,i):
    from biosoft_laminate_materials import constrained_patch
    if set(i)!={"mesh"}:raise ValueError("operation input slots mismatch")
    return constrained_patch(i["mesh"],**p)
OPERATIONS.update({"laminate_material_binding":(laminate_material_binding,"1"),"laminate_constrained_patch":(laminate_constrained_patch,"1")})
