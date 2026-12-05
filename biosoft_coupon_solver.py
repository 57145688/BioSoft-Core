"""Analytical incompressible Neo-Hookean coupon benchmark, not a general FE solver."""
import math
from biosoft_materials import neo_hookean_nominal

def solve_displacement_coupon(length_mm, area_mm2, shear_pa, displacement_mm):
    if not all(math.isfinite(v) and v>0 for v in (length_mm,area_mm2,shear_pa)):
        raise ValueError("positive finite reference dimensions and modulus required")
    if not math.isfinite(displacement_mm):
        raise ValueError("invalid displacement")
    stretch=1+displacement_mm/length_mm
    if not 0.5<=stretch<=3:
        raise ValueError("outside benchmark stretch range")
    nominal=neo_hookean_nominal(stretch,shear_pa)
    energy_density=0.5*shear_pa*(stretch**2+2/stretch-3)
    return {"solver":"analytical_coupon","stretch":stretch,"nominal_stress_pa":nominal,
            "reaction_n":nominal*area_mm2*1e-6,
            "current_length_mm":length_mm*stretch,
            "current_area_mm2":area_mm2/stretch,
            "strain_energy_j":energy_density*length_mm*area_mm2*1e-9,
            "scope":"homogeneous uniaxial deformation with free lateral contraction; synthetic benchmark"}
