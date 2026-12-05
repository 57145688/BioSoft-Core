"""Coupled sealed-gas / homogeneous coupon equilibrium benchmark; no hardware control."""
import math
from biosoft_pneumatic import sealed_chamber
from biosoft_coupon_solver import solve_displacement_coupon
from biosoft_material_library import validate_material

def solve_equilibrium(material,initial_abs_pa,initial_volume_m3,piston_area_mm2,coupon_length_mm,coupon_area_mm2,max_extension_mm,ambient_pa=101325,temperature_k=293.15):
    record=validate_material(material)
    if record["model"]!="incompressible_neo_hookean":
        raise ValueError("equilibrium requires incompressible Neo-Hookean material")
    args=(initial_abs_pa,initial_volume_m3,piston_area_mm2,coupon_length_mm,coupon_area_mm2,max_extension_mm,ambient_pa,temperature_k)
    if not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in args):
        raise ValueError("positive finite physical parameters required")
    if initial_abs_pa<ambient_pa:raise ValueError("extension-only model requires initial pressure >= ambient")
    if max_extension_mm>2*coupon_length_mm:raise ValueError("stroke exceeds coupon benchmark range")
    mu=record["parameters"]["shear_pa"]
    tol=1e-8
    def state(x):
        volume=initial_volume_m3+piston_area_mm2*x*1e-9
        gas=sealed_chamber(initial_abs_pa,initial_volume_m3,volume,temperature_k,ambient_pa)
        coupon=solve_displacement_coupon(coupon_length_mm,coupon_area_mm2,mu,x)
        force=gas["pressure_gauge_pa"]*piston_area_mm2*1e-6
        residual=force-coupon["reaction_n"]
        if not all(math.isfinite(v) for v in (volume,force,residual,coupon["strain_energy_j"],gas["mass_kg"])):
            raise ValueError("nonfinite equilibrium state")
        return {"extension_mm":x,"stretch":coupon["stretch"],"volume_m3":volume,
                "pressure_abs_pa":gas["pressure_abs_pa"],"pressure_gauge_pa":gas["pressure_gauge_pa"],
                "gas_mass_kg":gas["mass_kg"],"pressure_force_n":force,
                "restoring_force_n":coupon["reaction_n"],"residual_n":residual,
                "coupon_energy_j":coupon["strain_energy_j"]}
    lo=0.0;hi=float(max_extension_mm)
    a,b=state(lo),state(hi)
    if abs(a["residual_n"])<=tol:result=a;iterations=0
    elif abs(b["residual_n"])<=tol:result=b;iterations=0
    elif b["residual_n"]>0:raise ValueError("no free equilibrium within prescribed stroke")
    else:
        for iterations in range(1,81):
            mid=lo+(hi-lo)/2
            result=state(mid)
            if abs(result["residual_n"])<=tol:break
            if result["residual_n"]>0:lo=mid
            else:hi=mid
        else:raise RuntimeError("equilibrium did not converge")
    return {**result,"converged":True,"iterations":iterations,"force_tolerance_n":tol,
            "material_id":record["id"],"material_revision":record["revision"],
            "model":"isothermal_sealed_gas_neo_hookean_coupon",
            "scope":"static frictionless piston and homogeneous uniaxial coupon; no continuum deformation, contact, flow, pressure rating or hardware control"}
