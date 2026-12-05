"""Isothermal ideal-gas lumped chamber benchmark, SI units, no hardware control."""
import math
R_AIR=287.05

def _positive(*values):
    if not all(math.isfinite(x) and x>0 for x in values):
        raise ValueError("positive finite physical quantities required")

def sealed_chamber(p0_abs_pa,v0_m3,v1_m3,temperature_k=293.15,ambient_pa=101325):
    _positive(p0_abs_pa,v0_m3,v1_m3,temperature_k,ambient_pa)
    mass=p0_abs_pa*v0_m3/(R_AIR*temperature_k)
    pressure=mass*R_AIR*temperature_k/v1_m3
    if not math.isfinite(pressure) or pressure<=0:raise ValueError("invalid calculated pressure")
    return {"pressure_abs_pa":pressure,"pressure_gauge_pa":pressure-ambient_pa,
            "mass_kg":mass,"volume_m3":v1_m3,"temperature_k":temperature_k,
            "scope":"sealed ideal gas, isothermal prescribed volume; no deformation or pressure rating"}

def chamber_response(initial_abs_pa,supply_abs_pa,volume_m3,conductance_kg_s_pa,duration_s,steps=100,temperature_k=293.15,ambient_pa=101325):
    _positive(initial_abs_pa,supply_abs_pa,volume_m3,conductance_kg_s_pa,duration_s,temperature_k,ambient_pa)
    if type(steps) is not int or not 2<=steps<=2000:raise ValueError("2–2000 time intervals required")
    rate=R_AIR*temperature_k*conductance_kg_s_pa/volume_m3
    _positive(rate)
    rows=[]
    for k in range(steps+1):
        t=duration_s*k/steps
        p=supply_abs_pa+(initial_abs_pa-supply_abs_pa)*math.exp(-rate*t)
        rows.append({"time_s":t,"pressure_abs_pa":p,"pressure_gauge_pa":p-ambient_pa,
                     "mass_kg":p*volume_m3/(R_AIR*temperature_k)})
    return {"time_constant_s":1/rate,"samples":rows,"scope":"linear bidirectional mass conductance; fixed volume and temperature; not valve sizing or hardware control"}
