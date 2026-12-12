"""Synthetic SOFA 26.06.00 / FEBio 4.13 stress reference; no solver or material pass.

All stresses and energy densities use kPa; plate force uses N and 4 mm^2 area.
The reference uses the tagged stress law, not SOFA's getStrainEnergy helper.
"""
import json
import math

C1, C2, K = 40.0, 20.0, 6000.0


def invariants(stretches):
    if len(stretches) != 3 or not all(math.isfinite(x) and x > 0 for x in stretches):
        raise ValueError('require three positive, finite stretches')
    j = math.prod(stretches)
    q = tuple(x * x * j ** (-2.0 / 3.0) for x in stretches)
    return j, q, sum(q)


def energy(stretches):
    j, q, i1 = invariants(stretches)
    i2 = q[0] * q[1] + q[1] * q[2] + q[2] * q[0]
    return C1 * (i1 - 3) + C2 * (i2 - 3) + 0.5 * K * math.log(j) ** 2


def state(stretches):
    j, q, i1 = invariants(stretches)
    terms = tuple(x * (C1 + C2 * (i1 - x)) for x in q)
    mean = sum(terms) / 3.0
    cauchy = tuple((2.0 * (t - mean) + K * math.log(j)) / j for t in terms)
    nominal = tuple(s * j / x for s, x in zip(cauchy, stretches))
    return {
        "principal_stretches": stretches,
        "J": j,
        "cauchy_kpa": cauchy,
        "nominal_kpa": nominal,
        "x_plate_force_n": nominal[0] * 4e-3,
    }


def free_lateral(axial):
    lo = 0.75 / math.sqrt(axial)
    hi = 1.25 / math.sqrt(axial)
    assert state((axial, lo, lo))["cauchy_kpa"][1] < 0
    assert state((axial, hi, hi))["cauchy_kpa"][1] > 0
    for _ in range(64):
        b = (lo + hi) / 2.0
        if state((axial, b, b))["cauchy_kpa"][1] > 0:
            hi = b
        else:
            lo = b
    b = (lo + hi) / 2.0
    return axial, b, b


def benchmark_cases():
    return {
        "identity": (1, 1, 1),
        "free_axial_30_percent_compression": free_lateral(0.7),
        "free_axial_50_percent_tension": free_lateral(1.5),
        "affine_isotropic_2_percent_expansion": (1.02, 1.02, 1.02),
        "affine_asymmetric_diagnostic": (0.87, 1.11, 1.09),
    }


def main():
    cases = benchmark_cases()
    results = {name: state(f) for name, f in cases.items()}
    for name, f in cases.items():
        for i in range(3):
            plus, minus = list(f), list(f)
            plus[i] += 1e-6
            minus[i] -= 1e-6
            fd = (energy(plus) - energy(minus)) / 2e-6
            assert abs(fd - results[name]["nominal_kpa"][i]) < 2e-6
        if name.startswith("free_"):
            assert max(map(abs, results[name]["cauchy_kpa"][1:])) < 1e-8
    print(json.dumps({"scope": "analytical synthetic reference only", "c1_kpa": C1,
                      "c2_kpa": C2, "k_kpa": K, "cases": results}, indent=2))


if __name__ == "__main__":
    main()
