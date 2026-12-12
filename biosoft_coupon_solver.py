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


def solve_compressible_coupon(
    length_mm, area_mm2, young_pa, poisson, displacement_mm, *, lateral="free"
):
    """Homogeneous log-J Neo-Hookean reference shared by SOFA and FEBio.

    lateral="free" enforces zero transverse stress, whereas "fixed" prescribes
    zero transverse strain everywhere. Real grips need not meet either ideal.
    Stresses are in Pa, force is the signed pull at the positive axial face in N.
    """
    inputs = (length_mm, area_mm2, young_pa, poisson, displacement_mm)
    if not all(math.isfinite(value) for value in inputs):
        raise ValueError("finite reference inputs required")
    if min(length_mm, area_mm2, young_pa) <= 0 or not 0 <= poisson < 0.5:
        raise ValueError("positive reference dimensions and modulus; require 0 <= nu < 0.5")
    if lateral not in ("free", "fixed"):
        raise ValueError("lateral must be 'free' or 'fixed'")
    axial = 1 + displacement_mm / length_mm
    if not 0.5 <= axial <= 3:
        raise ValueError("outside benchmark stretch range")

    mu = young_pa / (2 * (1 + poisson))
    ratio = 2 * poisson / (1 - 2 * poisson)  # Lamé lambda / mu
    lame = mu * ratio
    a = math.log(axial)
    b = 0.0
    if lateral == "free" and ratio and a:
        # In log stretch, expm1(2*b) + ratio*(a+2*b) is strictly increasing.
        # The root lies between zero and the incompressible limit -a/2.
        lo, hi = sorted((0.0, -a / 2))
        for _ in range(64):
            mid = (lo + hi) / 2
            if math.expm1(2 * mid) + ratio * (a + 2 * mid) > 0:
                hi = mid
            else:
                lo = mid
        b = (lo + hi) / 2

    log_j = a + 2 * b
    j = math.exp(log_j)
    axial_term = math.expm1(2 * a)
    lateral_term = math.expm1(2 * b)
    # For a traction-free side, substitute the solved lateral constraint in
    # the axial stress. This avoids amplifying the final bisection rounding
    # by the Lamé lambda as nu approaches 0.5.
    vol_term = -lateral_term if lateral == "free" else ratio * log_j
    axial_kirchhoff = mu * (axial_term + vol_term)
    nominal = axial_kirchhoff / axial
    w = mu * (0.5 * (axial_term + 2 * lateral_term) - log_j) + 0.5 * lame * log_j**2
    result = {
        "solver": "analytical_compressible_neo_hookean_coupon",
        "lateral_boundary": lateral,
        "stretch": axial,
        "lateral_stretch": math.exp(b),
        "volume_ratio": j,
        "mu_pa": mu,
        "lame_lambda_pa": lame,
        "nominal_stress_pa": nominal,
        "cauchy_stress_pa": axial_kirchhoff / j,
        "lateral_cauchy_stress_pa": mu * (lateral_term + vol_term) / j,
        "reaction_n": nominal * area_mm2 * 1e-6,
        "current_length_mm": length_mm * axial,
        "current_area_mm2": area_mm2 * math.exp(2 * b),
        "strain_energy_j": w * length_mm * area_mm2 * 1e-9,
        "scope": "homogeneous synthetic analytical reference, not native or experimental validation",
    }
    if not all(math.isfinite(value) for value in result.values() if isinstance(value, float)):
        raise ValueError("nonfinite coupon result")
    return result
