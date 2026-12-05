"""Portable provenance-aware material record validation, research use only."""
import math,copy

def validate_material(record):
    required={"id","revision","model","parameters","source","qualification"}
    if set(record)!=required:raise ValueError("material record fields")
    for k in ("id","revision","source"):
        if not isinstance(record[k],str) or not record[k].strip():raise ValueError("missing "+k)
    if record["qualification"]!="research_only":raise ValueError("qualification must be research_only")
    model=record["model"];p=record["parameters"]
    if model=="incompressible_neo_hookean":
        keys={"shear_pa","density_kg_m3"}
    elif model=="linear_elastic":
        keys={"young_pa","poisson","density_kg_m3"}
    else:raise ValueError("unsupported material model")
    if set(p)!=keys or not all(type(v) in (int,float) and math.isfinite(v) for v in p.values()):
        raise ValueError("invalid material parameters")
    if any(v<=0 for k,v in p.items() if k!="poisson"):raise ValueError("nonpositive material property")
    if "poisson" in p and not -1<p["poisson"]<0.5:raise ValueError("invalid Poisson ratio")
    return copy.deepcopy(record)

def from_fit(fit,identifier,revision,source,density_kg_m3):
    if fit["model"]!="incompressible_neo_hookean":raise ValueError("unsupported fit")
    return validate_material({"id":identifier,"revision":revision,"model":fit["model"],
        "parameters":{"shear_pa":fit["shear_pa"],"density_kg_m3":density_kg_m3},
        "source":source,"qualification":"research_only"})
