"""Small-strain and incompressible uniaxial material coupon research utilities.
No material is qualified for manufacturing or human contact by this module.
"""
import math

def neo_hookean_nominal(stretch, shear_pa):
    if not all(math.isfinite(x) and x > 0 for x in (stretch, shear_pa)):
        raise ValueError("positive finite stretch and shear modulus required")
    return shear_pa * (stretch - stretch**-2)

def fit_neo_hookean(samples):
    """Least squares fit of nominal stress vs stretch, SI units."""
    rows = list(samples)
    if len(rows) < 3:
        raise ValueError("at least three observations required")
    x, y = [], []
    for stretch, stress_pa in rows:
        if not math.isfinite(stretch) or stretch <= 0 or not math.isfinite(stress_pa):
            raise ValueError("invalid observation")
        x.append(stretch - stretch**-2)
        y.append(stress_pa)
    denom = sum(v*v for v in x)
    if denom <= 1e-12:
        raise ValueError("insufficient stretch variation")
    mu = sum(a*b for a,b in zip(x,y))/denom
    if mu <= 0 or not math.isfinite(mu):
        raise ValueError("nonphysical fitted modulus")
    residual = [b-mu*a for a,b in zip(x,y)]
    return {"model":"incompressible_neo_hookean", "shear_pa":mu,
            "rmse_pa":math.sqrt(sum(v*v for v in residual)/len(rows)),
            "n":len(rows), "stretch_range":[min(s[0] for s in rows),max(s[0] for s in rows)],
            "scope":"uniaxial nominal stress coupon fit only"}
