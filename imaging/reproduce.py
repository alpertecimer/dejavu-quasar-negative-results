"""Recalculate the PH06b decision from released, post-fit measurements."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent
METHODS = ("original", "local", "patch5", "patch3", "patch7")
TOLERANCE_ARCSEC = 0.25


def read_csv(filename):
    with (DATA / filename).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def load_measurements():
    fields = {row["field"]: row for row in read_csv("fields.csv")}
    cases = {row["case"]: row for row in read_csv("cases.csv")}
    trials = defaultdict(dict)
    for row in read_csv("trials.csv"):
        trials[row["field"]][row["case"]] = row
    maxima = defaultdict(list)
    for row in read_csv("null_maxima.csv"):
        maxima[row["field"], row["patch_size_pixels"]].append(float(row["max_score"]))
    return fields, cases, trials, maxima


def threshold(method, field, fields, cases, trials, maxima):
    if method.startswith("patch"):
        draws = sorted(maxima[field, method.removeprefix("patch")])
        if len(draws) != 256:
            raise ValueError(f"Expected 256 null draws for {field} {method}")
        # Zero-based index ceil(0.99 * (n - 1)), as in NumPy's "higher" method.
        index = (99 * (len(draws) - 1) + 99) // 100
        return max(0.0, draws[index])

    negative_scores = [
        float(trials[name][case][f"{method}_calibration_score"])
        for name, metadata in fields.items()
        if metadata["kind"] != "lens" and metadata["block"] != fields[field]["block"]
        for case, trial in cases.items()
        if trial["role"] == "calibration"
    ]
    return max(0.0, max(negative_scores))


def field_summary(field, method, fields, cases, trials, maxima):
    score_method = "local" if method == "local" else "original"
    cut = threshold(method, field, fields, cases, trials, maxima)
    counts = Counter()
    for case, spec in cases.items():
        trial = trials[field][case]
        kind = spec["kind"]
        flag = float(trial[f"{score_method}_score"]) > cut
        if kind == "blank":
            counts["blank"] += flag
        if spec["role"] != "evaluation":
            continue
        if kind == "extended":
            close = float(trial[f"{score_method}_error_arcsec"]) <= TOLERANCE_ARCSEC
            counts["n"] += 1
            counts["hits"] += flag
            counts["within_tolerance"] += close
            counts["localized"] += flag and close
        elif kind == "point":
            counts["points"] += flag
        elif kind == "host":
            counts["hosts"] += flag
    return {
        "name": field,
        "kind": fields[field]["kind"],
        "layer": fields[field]["layer"],
        "cutoff": cut,
        **counts,
    }


def group_summary(rows):
    keys = ("n", "hits", "localized", "within_tolerance", "blank", "points", "hosts")
    return {
        **{key: sum(row[key] for row in rows) for key in keys},
        "impostors": [row["name"] for row in rows if row["points"] or row["hosts"]],
        "fields": rows,
    }


def calculate():
    fields, cases, trials, maxima = load_measurements()
    methods = {}
    for method in METHODS:
        rows = [field_summary(field, method, fields, cases, trials, maxima) for field in fields]
        methods[method] = {
            "controls": group_summary([row for row in rows if row["kind"] != "lens"]),
            "lenses": group_summary([row for row in rows if row["kind"] == "lens"]),
        }
    primary = methods["patch5"]["controls"]
    local = methods["local"]["controls"]
    top = sorted(primary["fields"], key=lambda row: row["localized"], reverse=True)[:3]
    checks = {
        "at_least_half_localized": 2 * primary["localized"] >= primary["n"],
        "at_least_15_percentage_points_over_local": (
            100 * (primary["localized"] - local["localized"]) >= 15 * primary["n"]
        ),
        "at_most_one_control_field_with_new_impostor_flags": len(primary["impostors"]) <= 1,
        "zero_untouched_control_flags": primary["blank"] == 0,
    }
    return {
        "methods": methods,
        "primary_top_three": {
            "fields": [row["name"] for row in top],
            "localized": sum(row["localized"] for row in top),
            "total_localized": primary["localized"],
        },
        "primary_by_control_class": {
            kind: {key: sum(row[key] for row in primary["fields"] if row["kind"] == kind)
                   for key in ("localized", "n")}
            for kind in ("DQ", "PQ")
        },
        "gate_checks": checks,
        "passed": all(checks.values()),
    }


def print_summary(result):
    print("Method      Control hits   Localized     Blank ctrl   Point   Host   Impostor fields   Blank lens")
    for name, group in result["methods"].items():
        c, l = group["controls"], group["lenses"]
        print(f"{name:11} {c['hits']:>3}/{c['n']:<9} {c['localized']:>3}/{c['n']:<9}"
              f" {c['blank']:>10} {c['points']:>7} {c['hosts']:>6}"
              f" {len(c['impostors']):>17} {l['blank']:>8}/{len(l['fields'])}")
    print("\nPatch 5 by control field")
    print("Field                Hits    Localized   Within tolerance before cutoff")
    for row in result["methods"]["patch5"]["controls"]["fields"]:
        print(f"{row['name']:19} {row['hits']:>2}/{row['n']}   {row['localized']:>5}/{row['n']}"
              f" {row['within_tolerance']:>14}/{row['n']}")
    top = result["primary_top_three"]
    print(f"\nTop three account for {top['localized']}/{top['total_localized']} localizations"
          f" ({', '.join(top['fields'])}).")
    for kind, row in result["primary_by_control_class"].items():
        print(f"{kind}: {row['localized']}/{row['n']} localized")
    for name, passed in result["gate_checks"].items():
        print(f"{name.replace('_', ' ')}: {'PASS' if passed else 'FAIL'}")
    print(f"Decision: {'PASS' if result['passed'] else 'FAIL'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print a machine-readable summary.")
    args = parser.parse_args()
    result = calculate()
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        print_summary(result)


if __name__ == "__main__":
    main()

