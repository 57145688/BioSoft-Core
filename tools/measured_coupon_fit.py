"""Reproduce a research-only log-J fit to two hash-pinned tensile curves.

Run python tools/measured_coupon_fit.py DATA_DIR. See docs/MEASURED_SILICONE_FIT.md
for external sources. Matplotlib is needed only if --plot is used.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import sys
from bisect import bisect_left
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from biosoft_coupon_solver import solve_compressible_coupon

PINS = {
    "Ecoflex 00-30.csv": "b48933bd8a83067a4171122f577d1246bf9d7b59",
    "Dragon Skin 20.csv": "ec193d7172aab60524fccd0ff8765d8ee29b1f11",
}
POISSON_ASSUMPTIONS = (0.30, 0.45, 0.49, 0.499)
DISPLAY_POISSON = 0.49
HEADER = ["Time (s)", "True Strain", "True Stress (MPa)", "Engineering Strain",
          "Engineering Stress (MPa)"]


def read_curve(path, expected):
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
    if blob != expected:
        raise ValueError(f"{path.name}: source blob mismatch; download the pinned raw file")
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";")
    if not any(row == HEADER for row in rows):
        raise ValueError(f"{path.name}: no exact header")
    points = []
    for row in rows:
        if not row or not any(field.strip() for field in row):
            continue
        if len(row) != 5:
            raise ValueError(f"{path.name}: malformed row")
        t, log_e, true_s, e, nominal_s = (float(value) for value in row)
        if not all(math.isfinite(value) for value in (t, log_e, true_s, e, nominal_s)):
            raise ValueError(f"{path.name}: nonfinite row")
        points.append((e, 1000 * nominal_s))
    usable = [p for p in points if p[0] <= 2.025]
    if not usable or usable[0][0] > 0.10 or usable[-1][0] < 2:
        raise ValueError(f"{path.name}: curve does not span the comparison")
    if any(b[0] <= a[0] for a, b in zip(usable, usable[1:])):
        raise ValueError(f"{path.name}: non-monotone strain in the comparison range")
    return points, usable


def interpolate(points, e):
    j = bisect_left(points, e, key=lambda point: point[0])
    if j < len(points) and points[j][0] == e:
        return points[j][1]
    if j == 0 or j == len(points):
        raise ValueError("outside measured range")
    a, y = points[j-1]
    b, z = points[j]
    return y + (z-y)*(e-a)/(b-a)


def nominal_kpa(young_kpa, nu, engineering_strain):
    response = solve_compressible_coupon(1, 1, young_kpa * 1000, nu, engineering_strain)
    return response["nominal_stress_pa"] / 1000


def fit_and_score(points):
    train = [(e, y) for e, y in points if 0.10 <= e <= 0.50]
    hold = [(e, y) for e, y in points if 0.50 < e <= 1]
    extra = [(e, y) for e, y in points if 1 < e <= 2]
    if min(len(train), len(hold), len(extra)) < 3:
        raise ValueError("insufficient data")
    observed = {str(e): interpolate(points, e) for e in (0.1, 0.25, 0.5, 1, 2)}
    scores = []
    for nu in POISSON_ASSUMPTIONS:
        def unit_mu_response(e):
            return nominal_kpa(2 * (1 + nu), nu, e)
        basis = [unit_mu_response(e) for e, _ in train]
        mu_kpa = sum(x*y for x, (_, y) in zip(basis, train)) / sum(x*x for x in basis)

        if not math.isfinite(mu_kpa) or mu_kpa <= 0:
            raise ValueError("fitted shear modulus must be finite and positive")

        def error(e, y):
            return mu_kpa*unit_mu_response(e)-y

        def rmse(rows):
            return math.sqrt(sum(error(e, y)**2 for e, y in rows)/len(rows))

        scores.append({
            "nu_assumed": nu,
            "mu_kpa": mu_kpa,
            "young_kpa": 2*(1+nu)*mu_kpa,
            "fit_rmse_kpa": rmse(train),
            "strain_holdout_rmse_kpa": rmse(hold),
            "extrapolation_rmse_kpa": rmse(extra),
            "relative_error_100pct": error(1, observed["1"])/observed["1"],
            "relative_error_200pct": error(2, observed["2"])/observed["2"],
            "predicted_compression_25pct_nominal_kpa": mu_kpa*unit_mu_response(-0.25),
        })
    return dict(training_count=len(train), strain_holdout_count=len(hold),
                extrapolation_count=len(extra), measured_nominal_kpa=observed,
                sensitivity=scores)


def plot_fit(curves, result, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    navy, red, ink, gray = "#064D65", "#B43E2A", "#132738", "#516370"
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 5.5))
    fig.subplots_adjust(left=.09, right=.97, bottom=.22, top=.74, wspace=.26)
    fig.text(.08, .926, "Silicone tension: low-strain calibration vs. measurements",
             fontsize=17, weight="bold", color=ink)
    fig.text(.08, .866, "Same log-J law as the SOFA/FEBio benchmark  |  Assumed Poisson ratio: 0.49",
             fontsize=10.5, color=gray)
    for ax, (name, measured) in zip(axes, curves.items()):
        item = result["materials"][name]
        score = next(x for x in item["sensitivity"] if x["nu_assumed"] == DISPLAY_POISSON)
        xs = [u / 100 for u in range(201)]
        ys = [nominal_kpa(score["young_kpa"], DISPLAY_POISSON, e) for e in xs]
        ax.axvspan(.10, .50, color="#E8F2F5", zorder=0)
        ax.axvline(1, color="#B4C0C9", lw=1, ls=":")
        ax.plot([e for e, _ in measured], [y for _, y in measured],
                color=navy, lw=2.1, label="Published measurements")
        ax.plot(xs, ys, color=red, lw=2.0, ls="--", label="Log-J fit")
        seen = item["measured_nominal_kpa"]["1"]
        predicted = seen * (1 + score["relative_error_100pct"])
        ax.scatter([1, 1], [seen, predicted], c=[navy, red], s=29, zorder=4, edgecolor="white", lw=.5)
        ax.text(.06, .83, f"At 100% strain: {score['relative_error_100pct']:+.0%}", transform=ax.transAxes,
                fontsize=10, color=red, weight="bold")
        ax.set(title=Path(name).stem, xlim=(0, 2), ylim=(0, None), xlabel="Engineering strain")
        ax.xaxis.set_major_formatter(PercentFormatter(xmax=1))
        ax.grid(axis="y", alpha=.22)
        for side in ("right", "top"):
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel("Engineering stress (kPa)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", bbox_to_anchor=(.97, .831),
               frameon=False, ncol=2, fontsize=9)
    fig.text(.08, .112, "Shaded area: 10–50% fit window. Above 50%: same-curve check, not a separate specimen.",
             fontsize=9.2, color=gray)
    fig.text(.08, .069, "Source: Marechal et al., DOI 10.1089/soro.2019.0115; two panels use different y scales.",
             fontsize=8.8, color=gray)
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_dir", type=Path)
    p.add_argument("--plot", type=Path, help="Optional chart output; requires matplotlib")
    a = p.parse_args()
    result = {"scope": "public tensile curves, within-curve strain split, no independent specimen or native validation",
              "source_commit": "8ff66c3bdc17bd226eabe83b778e13ea1e2ef8ce",
              "materials": {}}
    curves = {}
    for name, pin in PINS.items():
        points, usable = read_curve(a.source_dir/name, pin)
        curves[name] = usable
        result["materials"][name] = dict(blob=pin, row_count=len(points), **fit_and_score(usable))
    if a.plot:
        plot_fit(curves, result, a.plot)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
