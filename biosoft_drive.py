"""Idealized static actuator and spring calculations; SI outputs."""
import math

def static_rotary_load(force_n,arm_mm,angle_rad,efficiency=1.0,margin=1.0):
    if not all(math.isfinite(x) for x in (force_n,arm_mm,angle_rad,efficiency,margin)) or force_n<0 or arm_mm<0 or not 0<efficiency<=1 or margin<1:
        raise ValueError("invalid load or transmission assumptions")
    torque=abs(force_n*arm_mm/1000*math.sin(angle_rad))
    return {"load_torque_nm":torque,"screening_torque_nm":torque*margin/efficiency,
            "scope":"single static perpendicular moment component; excludes inertia, duty cycle and thermal limits"}

def spring_joint(angle_rad,neutral_rad,stiffness_nm_rad):
    if not all(math.isfinite(x) for x in (angle_rad,neutral_rad,stiffness_nm_rad)) or stiffness_nm_rad<0:
        raise ValueError("invalid spring parameters")
    delta=angle_rad-neutral_rad
    return {"restoring_torque_nm":-stiffness_nm_rad*delta,
            "stored_energy_j":0.5*stiffness_nm_rad*delta**2,
            "scope":"linear torsion spring; no hysteresis or damping"}
