"""Procurement link and product-spec cross-check against the research catalog.
Listing metadata only; never an order, supplier audit or manufacturing release.
"""
import math
from urllib.parse import urlparse
from biosoft_recipe import catalog

def _url(value):
    if not isinstance(value,str) or not value or len(value)>2048:
        raise ValueError("valid product URL required")
    parsed=urlparse(value)
    if parsed.scheme not in ("https","http") or not parsed.netloc:
        raise ValueError("http(s) product URL required")
    return value

def _number(value,label,lo=0,hi=1e9,allow_none=False):
    if value is None and allow_none:return None
    if type(value) not in (int,float) or not math.isfinite(value) or not lo<=value<=hi:
        raise ValueError("invalid "+label)
    return float(value)

def _declared_text(value,label):
    if value is None:return None
    if not isinstance(value,str) or len(value)>200 or not value.strip():
        raise ValueError("invalid "+label)
    return value.strip()

def _same_label(reference,observed):
    # Ignore case and spacing only; do not drop or alias grade suffixes.
    return observed is not None and reference.casefold().split()==observed.casefold().split()

def verify_product(grade_id,listing):
    """Compare a listing's declared specs with the catalog; links are recorded, not trusted."""
    grade=catalog().get(grade_id)
    if grade is None:raise ValueError("unknown grade")
    if not isinstance(listing,dict):raise ValueError("listing object required")
    url=_url(listing.get("url"))
    scale=listing.get("shore_scale")
    if scale is not None:
        if not isinstance(scale,str) or scale.strip().upper() not in ("A","00","000"):
            raise ValueError("shore scale must be A/00/000")
        scale=scale.strip().upper()
    shore=_number(listing.get("shore"),"shore",0,100,allow_none=True)
    manufacturer=_declared_text(listing.get("manufacturer"),"listing manufacturer")
    product_grade=_declared_text(listing.get("product_grade"),"listing product grade")
    density=_number(listing.get("density_g_cm3"),"density",0.01,10,allow_none=True)
    price=_number(listing.get("price_cny"),"price",0,1e7,allow_none=True)
    pack=_number(listing.get("pack_mass_g"),"pack mass",0.01,1e7,allow_none=True)
    checks=[]
    def add(field,expected,observed,passed,note):
        checks.append({"field":field,"expected":expected,"observed":observed,"pass":bool(passed),"note":note})
    add("shore_scale",grade["shore_scale"],scale,scale==grade["shore_scale"],"exact scale match")
    add("shore",grade["shore"],shore,shore==grade["shore"],"exact hardness match")
    if density is None:
        add("density_g_cm3",grade["density_g_cm3"],None,False,"not supplied; density must be measured or confirmed")
    else:
        relative=abs(density-grade["density_g_cm3"])/grade["density_g_cm3"]
        add("density_g_cm3",grade["density_g_cm3"],density,relative<=0.05,"within 5% of catalog")
    for field,expected,observed in (("manufacturer",grade["manufacturer"],manufacturer),
                                    ("product_grade",grade["name"],product_grade)):
        add(field,expected,observed,_same_label(expected,observed),
            "declared listing identity only" if observed is not None else "not supplied")
    status="MATCH_REVIEW_REQUIRED" if all(c["pass"] for c in checks) else "MISMATCH_HOLD"
    return {"schema":"biosoft.procurement.check/1","grade_id":grade_id,"grade_name":grade["name"],
            "catalog_revision":grade["revision"],"catalog_source":grade["source"],
            "procurement_search":grade["procurement_search"],
            "listing":{"url":url,"shore_scale":scale,"shore":shore,"density_g_cm3":density,
                       "price_cny":price,"pack_mass_g":pack,
                       "manufacturer":manufacturer,"product_grade":product_grade},
            "checks":checks,"status":status,"procurement_verified":False,
            "scope":"listing metadata cross-check only; not a supplier audit, order or manufacturing release"}
