"""Traceable industrial silicone research recipes; no human-contact qualification."""
import math,copy
from urllib.parse import quote_plus
from biosoft_materials import fit_neo_hookean
from biosoft_material_library import from_fit

# Manufacturer typical data at retrieval 2026-12-06; original units preserved.
_DATA=[
("ds10","Dragon Skin 10 Medium","A",10,1.07,20,5,475,22,1000,102,"dragon-skin-10-medium"),
("ds20","Dragon Skin 20","A",20,1.08,25,4,550,49,620,120,"dragon-skin-20"),
("ds30","Dragon Skin 30","A",30,1.08,45,16,500,86,364,108,"dragon-skin-30"),
("ef20","Ecoflex 00-20","00",20,1.07,30,4,160,8,845,30,"ecoflex-00-20"),
("ef30","Ecoflex 00-30","00",30,1.07,45,4,200,10,900,38,"ecoflex-00-30"),
("ef50","Ecoflex 00-50","00",50,1.07,18,3,315,12,980,50,"ecoflex-00-50")]
SLACKER_URL="https://www.smooth-on.com/products/slacker/"
QUALIFICATION="research_only"
def _search(name):
    return "https://s.taobao.com/search?q="+quote_plus(name)
def catalog():
    return {k:{"id":k,"revision":"2026-12-06","manufacturer":"Smooth-On","name":name,"shore_scale":scale,
            "shore":hard,"density_g_cm3":rho,"ratio_weight_ab":[1,1],"pot_life_min":pot,"cure_hours":cure,
            "reference_temperature_c":23,"tensile_pa":tens*6894.757293,"nominal_stress_at_100_percent_pa":mod*6894.757293,
            "elongation_at_break_percent":elong,"tear_n_mm":tear*0.175126835,
            "source":"https://www.smooth-on.com/products/"+slug+"/","procurement_search":_search("Smooth-On "+name),
            "procurement_verified":False,"qualification":QUALIFICATION,"data_kind":"manufacturer_typical"}
            for k,name,scale,hard,rho,pot,cure,tens,mod,elong,tear,slug in _DATA}
def positive(x,label,maximum=1e8):
    if type(x) not in (int,float) or not math.isfinite(x) or not 0<x<=maximum:raise ValueError("invalid "+label)
    return float(x)
def recipe(grade_id,mass_g,softener_parts=0):
    g=catalog().get(grade_id)
    if g is None:raise ValueError("unknown grade")
    m=positive(mass_g,"mass_g")
    if type(softener_parts) not in (int,float) or softener_parts not in (0,.5,1,1.5,2):raise ValueError("unsupported Slacker ratio")
    if softener_parts and grade_id!="ds10":raise ValueError("Slacker chart only enabled for Dragon Skin 10")
    a=m/(2+softener_parts)
    hard={.5:("00",30),1:("000",50),1.5:("000",20),2:("000",7)}
    scale,shore=hard.get(softener_parts,(g["shore_scale"],g["shore"]))
    return {"schema":"biosoft.recipe/1","grade":g,"batch_mass_g":m,"components_g":{"A":a,"B":a,"Slacker":a*softener_parts},
            "softener_parts_per_part_b":softener_parts,"target_shore":{"scale":scale,"value":shore},
            "density_g_cm3":g["density_g_cm3"] if not softener_parts else None,
            "pot_life_min":g["pot_life_min"] if not softener_parts else None,
            "cure_hours":g["cure_hours"] if not softener_parts else None,
            "recipe_source":SLACKER_URL if softener_parts else g["source"],
            "additive_search":_search("Smooth-On Slacker") if softener_parts else None,
            "qualification":QUALIFICATION,"constitutive_model":None,
            "warnings":["Manufacturer typical values are not batch measurements or constitutive parameters.",
                "No manufacturing or human-contact approval.",
                "For additive blends, measure density, cure, tack, strength and modulus; do not reuse base-grade values." if softener_parts else "Verify lot, SDS and mold cure compatibility."]}
def dual_recipe(inner_grade,outer_grade,inner_volume_mm3,outer_volume_mm3,allowance_percent=5):
    """Volumes are independent net material regions, not overlapping solids."""
    c=catalog()
    if inner_grade not in c or outer_grade not in c:raise ValueError("unknown grade")
    if type(allowance_percent) not in (int,float) or not math.isfinite(allowance_percent) or not 0<=allowance_percent<=50:raise ValueError("allowance must be 0..50 percent")
    layers=[];bom={}
    for role,k,v in (("core",inner_grade,inner_volume_mm3),("shell",outer_grade,outer_volume_mm3)):
        v=positive(v,"region volume",1e10)
        net=v*c[k]["density_g_cm3"]/1000
        batch=recipe(k,net*(1+allowance_percent/100))
        layers.append({"role":role,"net_volume_mm3":v,"net_mass_g":net,"recipe":batch})
        entry=bom.setdefault(k,{"grade":k,"A_g":0.,"B_g":0.,"purchase_search":c[k]["procurement_search"]})
        entry["A_g"]+=batch["components_g"]["A"];entry["B_g"]+=batch["components_g"]["B"]
    return {"schema":"biosoft.composite_recipe/1","layers":layers,"allowance_percent":allowance_percent,
            "total_batch_g":sum(x["recipe"]["batch_mass_g"] for x in layers),"bom":list(bom.values()),
            "interface":{"status":"UNTESTED","model":None},"qualification":QUALIFICATION,
            "geometry_status":"user_supplied_net_region_volumes_not_geometry_verified",
            "process_plan":process_plan(),
            "validation_required":["cure inhibition coupon","measured Shore hardness on correct scale","tensile and tear tests",
              "interface peel or shear test","cyclic loading","application-specific safety assessment"]}
def process_plan():
    return [
        "Check batch labels, SDS, supplier mixing instructions and pot life; record temperature and lot.",
        "Check mold and interface compatibility using small inhibition coupons; use supplier specified PPE.",
        "Weigh A and B separately by grade; do not alter cure stoichiometry. If chart additive used, premix B and Slacker then A.",
        "Mix and degas within working time per technical instructions.",
        "Prepare separate core and shell coupons; select bonding/co-cure schedule only after supplier compatibility and adhesion trials.",
        "Record actual cure, surface condition, voids, dimensions, measured hardness and interface test results.",
        "Keep research-only until application-specific qualification. No human-contact or manufacturing release."]
def fit_recipe_material(batch, samples, identifier, revision, test_source, measured_density_kg_m3, tested_recipe):
    """Measured coupon only; grade hardness is never converted to a solver modulus."""
    if batch.get("schema")!="biosoft.recipe/1" or batch!=recipe(batch["grade"]["id"],batch["batch_mass_g"],batch["softener_parts_per_part_b"]):
        raise ValueError("invalid recipe snapshot")
    expected={"grade_id":batch["grade"]["id"],"grade_revision":batch["grade"]["revision"],
              "batch_mass_g":batch["batch_mass_g"],"softener_parts":batch["softener_parts_per_part_b"]}
    if tested_recipe!=expected:raise ValueError("test recipe identity does not match current recipe")
    if not isinstance(test_source,str) or not test_source.strip():raise ValueError("measured coupon provenance required")
    fit=fit_neo_hookean(samples)
    material=from_fit(fit,identifier,revision,"Recipe "+batch["grade"]["id"]+"; "+test_source,positive(measured_density_kg_m3,"measured density",10000))
    return {"recipe":copy.deepcopy(batch),"fit":fit,"material":material,"qualification":QUALIFICATION}
