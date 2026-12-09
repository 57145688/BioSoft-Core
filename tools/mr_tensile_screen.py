"""Research-only rejection screen for the pinned Marechal silicone fits."""
import argparse
from dataclasses import dataclass
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.measured_coupon_fit import PINS, read_curve


@dataclass(frozen=True)
class Coefficients:
    c10_kpa: float
    c01_kpa: float


def axial_basis(strain):
    stretch = 1 + strain
    a = 2 * (stretch - stretch ** -2)
    return a, a / stretch


def biaxial_stress(k, s):
    return 2 * (k.c10_kpa * (s - s ** -5) + k.c01_kpa * (s ** 3 - s ** -3))


def biaxial_tangent(k, s):
    return 2 * (k.c10_kpa * (1 + 5 * s ** -6) + 3 * k.c01_kpa * (s ** 2 + s ** -4))


def biaxial_screen(k, strain_limit=1.0):
    """Check the full equibiaxial path from zero to strain_limit, not general stability."""
    if not all(map(math.isfinite, (k.c10_kpa, k.c01_kpa, strain_limit))) or not 0 < strain_limit <= 1:
        raise ValueError("finite coefficients and an engineering strain limit in (0, 1] required")
    upper = 1 + strain_limit
    initial, final = biaxial_tangent(k, 1), biaxial_tangent(k, upper)
    peak = None
    if initial > 0 > final:
        lo, hi = 1.0, upper
        for _ in range(60):
            mid = (lo + hi) / 2
            if biaxial_tangent(k, mid) > 0:
                lo = mid
            else:
                hi = mid
        peak = 100 * ((lo + hi) / 2 - 1)
    # Divide tangent by the positive 6(s²+s⁻⁴); its sign then depends
    # on c10 * (t³+5)/(3(t⁴+t)) + c01, t=s². The ratio is strictly
    # decreasing; its derivative numerator is -t⁶-18t³-5.
    # Thus endpoints settle its sign over the entire interval.
    # With at most one interior extremum the sign of stress on the path
    # is secured by a nonnegative initial slope and nonnegative end stress.
    reasons = []
    if min(initial, final) <= 0:
        reasons.append("nonpositive_biaxial_tangent_in_window")
    final_stress = biaxial_stress(k, upper)
    if initial < 0 or final_stress < 0:
        reasons.append("negative_biaxial_tension_in_window")
    if not all(map(math.isfinite, (initial, final, final_stress))):
        raise ValueError("nonfinite screen")
    return {
        "status": "REJECT_FOR_WINDOW" if reasons else "NOT_REJECTED_BY_THIS_SCREEN",
        "reasons": reasons,
        "strain_limit_percent_each_direction": 100 * strain_limit,
        "first_interior_turnover_strain_pct_each_direction": peak,
        "initial_tangent_kpa": initial,
        "end_tangent_kpa": final,
        "end_nominal_stress_kpa": final_stress,
    }


def compare_models(points, upper):
    train = [(e, y) for e, y in points if .1 <= e <= upper]
    test = [(e, y) for e, y in points if upper < e <= 2]
    if len(train) < 2 or not test:
        raise ValueError("insufficient train or check points")
    rows = [(*axial_basis(e), y) for e, y in train]
    aa = math.fsum(a*a for a, _, _ in rows)
    ab = math.fsum(a*b for a, b, _ in rows)
    bb = math.fsum(b*b for _, b, _ in rows)
    ay = math.fsum(a*y for a, _, y in rows)
    by = math.fsum(b*y for _, b, y in rows)
    det = aa*bb - ab*ab
    if not det > 1e-12 * aa * bb:
        raise ValueError("singular fit basis")
    neo = Coefficients(ay / aa, 0)
    free = Coefficients((bb*ay-ab*by)/det, (aa*by-ab*ay)/det)

    def rmse(k, dataset):
        return math.sqrt(math.fsum(
            (a*k.c10_kpa + b*k.c01_kpa - y) ** 2
            for e, y in dataset for a, b in (axial_basis(e),)
        ) / len(dataset))

    admissible = (neo, Coefficients(0, by / bb), free, Coefficients(0, 0))
    positive = min((k for k in admissible if min(k.c10_kpa, k.c01_kpa) >= 0),
                   key=lambda k: rmse(k, train))
    fits = {}
    for name, k in (("neo_hookean", neo), ("nonnegative_mr", positive), ("unrestricted_mr", free)):
        fits[name] = {
            "c10_kpa": k.c10_kpa, "c01_kpa": k.c01_kpa,
            "train_rmse_kpa": rmse(k, train), "same_curve_check_rmse_kpa": rmse(k, test),
            "biaxial_nominal_kpa_at_20pct": biaxial_stress(k, 1.2),
            "biaxial_screen": biaxial_screen(k),
        }
    return {"training_strain_bounds": [.1, upper], "check_strain_bounds": [upper, 2],
            "train_points": len(train), "check_points": len(test), "fits": fits}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_dir", type=Path)
    args = p.parse_args()
    results = {}
    for name, blob in PINS.items():
        _, points = read_curve(args.source_dir / name, blob)
        results[name] = {"source_blob": blob, "windows": [compare_models(points, x) for x in (.5, 1)]}
    print(json.dumps({"scope": "same-curve fit and one analytical load path; not FEA, "
                               "material qualification, cavity inversion or a material card",
                      "results": results}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
