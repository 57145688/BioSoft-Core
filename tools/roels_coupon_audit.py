"""Audit public Roels files and nominal strain markers without guessing stress conventions."""
import argparse
import csv
import hashlib
from io import TextIOWrapper
import json
import math
from pathlib import Path
from statistics import mean, stdev
from zipfile import ZipFile

RECORD = "https://doi.org/10.5281/zenodo.14983287"
MD5 = {
    "tension": "961fdf0eb7650941fcadf53b8650887d",
    "compression": "1d445b2cc7a2393e62b8017f69710ca0",
}
COUNTS = {
    "tension": {"Dragon Skin 20": 4, "Ecoflex 00-30": 3},
    "compression": {"Dragon Skin 20": 6, "Ecoflex 00-30": 5},
}


def first_crossing(points, level):
    for (a, x), (b, y) in zip(points, points[1:]):
        if a < level <= b:
            return x + (y - x) * (level - a) / (b - a)
    raise ValueError(f"no positive crossing of {level} percent strain")


def audit(mode, path):
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "md5").hexdigest()
    if digest != MD5[mode]:
        raise ValueError(f"{mode}: archive checksum mismatch")
    groups = {}
    with ZipFile(path) as z:
        folder = f"Uniaxial {mode}"
        for grade, count in COUNTS[mode].items():
            specimens = []
            for i in range(1, count + 1):
                name = f"{folder}/{grade} - {i}.csv"
                with TextIOWrapper(z.open(name), encoding="utf-8-sig", newline="") as f:
                    reader = csv.DictReader(f)
                    if reader.fieldnames != ["Strain (%)", "Stress (MPa)"]:
                        raise ValueError(f"Unexpected columns in {name}")
                    points = [(float(r["Strain (%)"]), float(r["Stress (MPa)"]) * 1000) for r in reader]
                if not points or any(not math.isfinite(x) or not math.isfinite(y) for x, y in points):
                    raise ValueError(f"Missing or invalid data in {name}")
                peak = max(range(len(points)), key=lambda j: points[j][0])
                row = {"id": i, "rows": len(points), "peak_strain_pct": points[peak][0]}
                if mode == "tension":
                    row["reported_stress_kpa"] = first_crossing(points, 100)
                else:
                    row["reported_stress_kpa"] = points[peak][1]
                    active, excursions = False, 0
                    for strain, _ in points:
                        if not active and strain >= 24:
                            excursions += 1
                            active = True
                        elif active and strain < 5:
                            active = False
                    row["excursions_to_24pct_with_5pct_reset"] = excursions
                specimens.append(row)
            values = [s["reported_stress_kpa"] for s in specimens]
            groups[grade] = {"specimens": specimens, "mean_kpa": mean(values), "sample_sd_kpa": stdev(values)}
    return {
        "archive_md5": digest, "grades": groups,
        "marker": "first rising crossing of 100%" if mode == "tension" else "stress at maximum recorded strain",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for mode in MD5:
        p.add_argument("--" + mode, type=Path, required=True)
    args = p.parse_args()
    result = {"source": RECORD,
              "scope": "raw reported stress markers, no inferred stress measure, fit or table reconstruction",
              **{mode: audit(mode, getattr(args, mode)) for mode in MD5}}
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
