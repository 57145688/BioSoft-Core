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
