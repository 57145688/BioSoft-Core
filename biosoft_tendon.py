"""Idealized taut tendon polyline and frictionless drum kinematics."""
import math
from biosoft_assembly import xyz

def path_length_mm(points):
    if not 2<=len(points)<=10000:raise ValueError("invalid tendon path")
    p=[xyz(v) for v in points]
    return sum(math.dist(a,b) for a,b in zip(p,p[1:]))

def drum_motion(reference_mm,current_mm,radius_mm,tension_n):
    if not all(math.isfinite(v) for v in (reference_mm,current_mm,radius_mm,tension_n)) or min(reference_mm,current_mm,tension_n)<0 or radius_mm<=0:
        raise ValueError("invalid tendon parameters")
    return {"payout_mm":current_mm-reference_mm,
            "rotation_rad":(current_mm-reference_mm)/radius_mm,
            "ideal_drum_torque_nm":tension_n*radius_mm/1000,
            "scope":"taut straight segments, constant drum radius, no friction or elasticity"}
