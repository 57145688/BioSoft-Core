"""Editable graph document with structural and typed-slot validation, no execution."""
import json,re,copy
from biosoft_operations import OPERATIONS
SLOTS={"outline":{},"skeleton":{"outline":"outline"},"body":{"outline":"outline"},"mold":{"outline":"outline"},"material_fit":{},"network_check":{}}
DEFAULTS={"outline":{"points":[[0,0],[60,0],[60,20],[0,20]]},"skeleton":{"pitch_mm":0.5},"body":{"thickness_mm":5},"mold":{"thickness_mm":5,"border_mm":5,"floor_mm":3},"material_fit":{"samples":[[1,0],[1.2,12638.8889],[1.5,26388.8889]]},"network_check":{"network":{"nodes":[],"connections":[]}}}
SLOTS.update({"implicit":{},"implicit_mesh":{"field":"implicit"}})
DEFAULTS.update({"implicit":{"spec":{"op":"sphere","center":[0,0,0],"radius":10}},"implicit_mesh":{"lower_mm":[-12,-12,-12],"upper_mm":[12,12,12],"pitch_mm":1}})
SLOTS.update({"sealed_gas":{},"gas_response":{},"rotary_load":{},"spring_joint":{},"coupon":{"material":"material_fit"},"tendon_length":{},"tendon_drum":{"path":"tendon_length"}})
DEFAULTS.update({"sealed_gas":{"p0_abs_pa":101325,"v0_m3":0.00001,"v1_m3":0.000012},"gas_response":{"initial_abs_pa":101325,"supply_abs_pa":121325,"volume_m3":0.00001,"conductance_kg_s_pa":1e-10,"duration_s":1,"steps":100},"rotary_load":{"force_n":20,"arm_mm":50,"angle_rad":1.5707963267948966,"efficiency":0.8,"margin":1.5},"spring_joint":{"angle_rad":0.5,"neutral_rad":0,"stiffness_nm_rad":2},"coupon":{"length_mm":100,"area_mm2":100,"displacement_mm":50},"tendon_length":{"points":[[0,0,0],[3,4,0],[3,4,12]]},"tendon_drum":{"reference_mm":15,"radius_mm":5,"tension_n":20}})
SLOTS.update({"assembly_tree":{},"routed_tendon":{"assembly":"assembly_tree"},"routed_drum":{"path":"routed_tendon"},"material_record":{"fit":"material_fit"}})
DEFAULTS.update({"assembly_tree":{"joints":[{"id":"hinge","parent":"world","offset_mm":[0,0,0],"axis":[0,0,1],"limits_rad":[-1.57,1.57]}],"positions":{"hinge":0.5}},"routed_tendon":{"anchors":[{"frame":"world","point_mm":[0,20,0]},{"frame":"hinge","point_mm":[30,0,0]}]},"routed_drum":{"reference_mm":36.05551275463989,"radius_mm":5,"tension_n":10},"material_record":{"identifier":"synthetic_coupon","revision":"1","source":"synthetic uniaxial benchmark; not measured","density_kg_m3":1000}})
SLOTS["coupled_equilibrium"]={"material":"material_record"}
DEFAULTS["coupled_equilibrium"]={"initial_abs_pa":120000,"initial_volume_m3":0.00001,"piston_area_mm2":100,"coupon_length_mm":100,"coupon_area_mm2":100,"max_extension_mm":50}
SLOTS.update({"tet_box":{},"linear_material":{},"tet_traction":{"mesh":"tet_box","material":"linear_material"}})
DEFAULTS.update({"tet_box":{"size_mm":[100,20,10],"divisions":[2,2,1]},"linear_material":{"record":{"id":"linear_coupon","revision":"1","model":"linear_elastic","parameters":{"young_pa":1000000,"poisson":0.3,"density_kg_m3":1000},"source":"synthetic analytical benchmark","qualification":"research_only"}},"tet_traction":{"traction_pa":10000}})
SLOTS["tet_visual"]={"mesh":"tet_box","solution":"tet_traction"}
DEFAULTS["tet_visual"]={"deformation_scale":1.0}
SLOTS["polyline"]={}
DEFAULTS["polyline"]={"points_mm":[[0,0,0],[20,0,0]]}
SLOTS.update({"silicone_recipe":{},"composite_recipe":{},"recipe_fit":{"recipe":"silicone_recipe"}})
DEFAULTS.update({"silicone_recipe":{"grade_id":"ds10","mass_g":100,"softener_parts":0},"composite_recipe":{"inner_grade":"ds10","outer_grade":"ef30","inner_volume_mm3":60000,"outer_volume_mm3":40000,"allowance_percent":5},"recipe_fit":{"samples":[],"identifier":"coupon","revision":"1","test_source":"","measured_density_kg_m3":1070,"tested_recipe":{}}})
SLOTS.update({"laminate_regions":{},"laminate_recipe":{"partition":"laminate_regions"}})
DEFAULTS.update({"laminate_regions":{"length_mm":60,"width_mm":20,"core_thickness_mm":4,"face_thickness_mm":2},"laminate_recipe":{"inner_grade":"ds10","outer_grade":"ef30","allowance_percent":5}})

SLOTS.update({"laminate_tet_mesh":{"partition":"laminate_regions"},"laminate_grade_assignment":{"mesh":"laminate_tet_mesh","recipe":"laminate_recipe"},"laminate_material_binding":{"mesh":"laminate_tet_mesh","recipe":"laminate_recipe"},"laminate_constrained_patch":{"mesh":"laminate_tet_mesh"}})
DEFAULTS.update({"laminate_tet_mesh":{"divisions":[2,2,1]},"laminate_grade_assignment":{},"laminate_material_binding":{"coupons":{}},"laminate_constrained_patch":{"core_young_pa":2000000,"face_young_pa":1000000,"poisson":0.25,"traction_pa":10000}})
SLOTS.update({"brep_source":{},"brep_offset":{"shape":"brep_source"},"brep_boundary":{"shape":"brep_offset"},"brep_extrude":{"face":"brep_boundary"}})
DEFAULTS.update({"brep_source":{"source":"box","size_mm":[20,20,5]},"brep_offset":{"amount_mm":2},"brep_boundary":{},"brep_extrude":{"height_mm":10}})
def validate_graph(doc,complete=True):
    nodes=doc["nodes"]
    if not isinstance(nodes,list) or not 1<=len(nodes)<=100:raise ValueError("1–100 nodes required")
    ids={}
    for n in nodes:
        k=n["id"]; op=n["op"]
        if not isinstance(k,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}",k) or k.lower() in ids:
            raise ValueError("invalid or duplicate ID")
        if op not in OPERATIONS or op not in SLOTS:raise ValueError("unknown operation")
        if not isinstance(n.get("parameters",{}),dict) or not isinstance(n.get("inputs",{}),dict):raise ValueError("invalid node fields")
        ids[k.lower()]=k
    by={n["id"]:n for n in nodes}
    for k,n in by.items():
        slots=SLOTS[n["op"]]; inputs=n.get("inputs",{})
        if not set(inputs)<=set(slots) or (complete and set(inputs)!=set(slots)):raise ValueError("missing or unexpected inputs: "+k)
        for slot,src in inputs.items():
            if src not in by or src==k or by[src]["op"]!=slots[slot]:raise ValueError("incompatible connection: "+k)
    remaining=set(by);done=set()
    while remaining:
        ready={k for k in remaining if set(by[k].get("inputs",{}).values())<=done}
        if not ready:raise ValueError("dependency cycle")
        done|=ready;remaining-=ready
    json.dumps(doc,allow_nan=False)
    return doc

def new_node(doc,op):
    if op not in SLOTS:raise ValueError("unknown operation")
    used={n["id"].lower() for n in doc["nodes"]}
    i=1
    while f"{op}_{i}".lower() in used:i+=1
    n={"id":f"{op}_{i}","op":op,"inputs":{},"parameters":copy.deepcopy(DEFAULTS[op])}
    doc["nodes"].append(n)
    return n

def connect(doc,target,slot,source):
    candidate=copy.deepcopy(doc)
    n=next(n for n in candidate["nodes"] if n["id"]==target)
    n.setdefault("inputs",{})[slot]=source
    validate_graph(candidate,complete=False)
    doc.clear();doc.update(candidate)
