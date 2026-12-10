"""Replay the J0826 catalog-availability counts, optionally from local archive CSVs."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from io import StringIO
import json
from math import asin, cos, isfinite, pi, radians, sin, sqrt
from pathlib import Path
from statistics import median


HERE = Path(__file__).resolve().parent
DETECTOR = (840, 11, 4)
PAIR_CODES = ("00", "01", "10", "11")


def read_json(name):
    return json.loads((HERE / name).read_bytes())


def checked_csv(directory, receipt):
    path = directory / receipt["filename"]
    data = path.read_bytes()
    if len(data) != receipt["bytes"] or hashlib.sha256(data).hexdigest() != receipt["sha256"]:
        raise ValueError(f"Snapshot size or SHA-256 mismatch: {path.name}")
    rows = list(csv.DictReader(StringIO(data.decode("utf-8"))))
    if len(rows) != receipt["rows"]:
        raise ValueError(f"Snapshot row count mismatch: {path.name}")
    return rows


def angular_distance(ra, dec, source):
    ra, dec, other_ra, other_dec = map(radians, (ra, dec, source["ra_deg"], source["dec_deg"]))
    hav = sin((dec - other_dec) / 2)**2 + cos(dec) * cos(other_dec) * sin((ra - other_ra) / 2)**2
    return 2 * asin(min(1, sqrt(hav))) * 648000 / pi


def classify(row, components, label):
    ra, dec, mag, error = (float(row[key] or "nan") for key in ("ra", "dec", "mag", "magerr"))
    if not (isfinite(ra) and isfinite(dec)):
        return "invalid_position"
    nearby = [side for side, source in zip("AB", components) if angular_distance(ra, dec, source) <= .8]
    if len(nearby) > 1:
        raise ValueError("Ambiguous component association")
    if not nearby:
        return "outside_match_radius"
    if int(row["catflags"]) != 0:
        return "nonzero_catflags"
    if not (isfinite(mag) and isfinite(error) and error > 0):
        return "invalid_photometry"
    if nearby[0] != label:
        return "assigned_other_component"
    return "accepted"


def pair_counts(pairs, observations, b_ids):
    counts = dict.fromkeys(PAIR_CODES, 0)
    for a, b in pairs:
        sharp, broad = sorted((a, b), key=lambda exp: observations[exp][1])
        counts[f"{int(sharp in b_ids)}{int(broad in b_ids)}"] += 1
    return counts


def neighbors(pool, observations):
    i = 0
    while i + 1 < len(pool):
        a, b = pool[i:i + 2]
        if observations[b][0] - observations[a][0] > 7:
            i += 1
            continue
        if observations[a][1] != observations[b][1]:
            yield a, b
        i += 2


def depth_matches(pool, observations):
    candidates = []
    for i, a in enumerate(pool):
        time_a, seeing_a, depth_a = observations[a]
        for b in pool[i + 1:]:
            time_b, seeing_b, depth_b = observations[b]
            if time_b - time_a > 7:
                break
            depth_gap = abs(depth_b - depth_a)
            if abs(seeing_b - seeing_a) >= .25 and depth_gap <= .1:
                candidates.append((time_b - time_a, depth_gap, int(a), int(b)))
    used = set()
    for _, _, first, second in sorted(candidates):
        a, b = str(first), str(second)
        if a not in used and b not in used:
            used.update((a, b))
            yield a, b


def archive_seeing(archive, row):
    identity = archive[row["expid"]]
    if len(identity) != 1:
        raise ValueError("Missing or conflicting seeing metadata")
    filefracday, fwhm = next(iter(identity))
    if filefracday != row["filefracday"] or not isfinite(fwhm) or fwhm <= 0:
        raise ValueError("Exposure identity or FWHM mismatch")
    return fwhm


def rebuild(directory):
    provenance = read_json("provenance.json")
    archive = defaultdict(set)
    observations = {}
    b_ids = set()
    b_reasons = defaultdict(set)
    for receipt in provenance["snapshot_inputs"]:
        rows = checked_csv(directory, receipt)
        label = receipt.get("component")
        for row in rows:
            if row["filtercode"] != "zr":
                raise ValueError("Unexpected filter")
            detector = tuple(int(row[key], 0) for key in ("field", "ccdid", "qid"))
            expid = row["expid"]
            if label is None:
                if detector != DETECTOR or row["rcid"] != "43":
                    raise ValueError("Unexpected archive detector")
                archive[expid].add((row["filefracday"], float(row["seeing"] or "nan")))
                continue
            mjd = float(row["mjd"])
            if row["oid"] != receipt["oid"] or not 58500 <= mjd <= 60300:
                raise ValueError("Unexpected light-curve selection")
            if detector != DETECTOR:
                continue
            reason = classify(row, provenance["components"], label)
            if label == "B":
                b_reasons[expid].add(reason)
            if reason != "accepted":
                continue
            fwhm = archive_seeing(archive, row)
            if label == "B":
                b_ids.add(expid)
                continue
            depth = float(row["limitmag"])
            if expid in observations or not isfinite(depth):
                raise ValueError("Unexpected duplicate A exposure or invalid limitmag")
            observations[expid] = (mjd, fwhm, depth)

    pool = sorted(observations, key=lambda exp: observations[exp][0])
    fwhm_median = median(seeing for _, seeing, _ in observations.values())
    depth_median = median(depth for _, _, depth in observations.values())
    cells = {}
    attrition = defaultdict(Counter)
    for expid in pool:
        _, seeing, depth = observations[expid]
        seeing_bin = "sharp" if seeing < fwhm_median else "broad" if seeing > fwhm_median else "tie"
        depth_bin = "shallow" if depth < depth_median else "deep" if depth > depth_median else "tie"
        cell = cells.setdefault(f"{depth_bin}_{seeing_bin}", {"n": 0, "both": 0})
        cell["n"] += 1
        cell["both"] += expid in b_ids
        if expid in b_ids:
            reason = "accepted"
        else:
            reason = "+".join(sorted(b_reasons[expid])) or "no_row_for_selected_B_object"
        attrition[seeing_bin][reason] += 1
    return {
        "median_fwhm_arcsec": fwhm_median,
        "conditional_depth_cells": cells,
        "median_limitmag": depth_median,
        "b_attrition_by_fwhm": {key: dict(counts) for key, counts in attrition.items()},
        "neighbor_pairs": pair_counts(neighbors(pool, observations), observations, b_ids),
        "similar_depth_pairs": pair_counts(depth_matches(pool, observations), observations, b_ids),
    }


def report(data):
    cells = data["conditional_depth_cells"]
    rates = {}
    print(f"Median quadrant FWHM among accepted A exposures: {data['median_fwhm_arcsec']:.5f} arcsec")
    for seeing_bin in ("sharp", "tie", "broad"):
        available = sum(cell["both"] for key, cell in cells.items() if key.endswith("_" + seeing_bin))
        total = sum(cell["n"] for key, cell in cells.items() if key.endswith("_" + seeing_bin))
        rates[seeing_bin] = (available, total)
        if total:
            print(f"Accepted B given accepted A, {seeing_bin}: {available}/{total} ({available / total:.1%})")
        else:
            print(f"Accepted B given accepted A, {seeing_bin}: no exposures")
    sharp, broad = rates["sharp"], rates["broad"]
    print(f"Sharper minus broader: {100 * (sharp[0] / sharp[1] - broad[0] / broad[1]):.2f} percentage points")
    for label, key in (("Time-neighbor pairs", "neighbor_pairs"), ("Similar-depth pairs", "similar_depth_pairs")):
        pairs = data[key]
        print(f"{label} (n={sum(pairs.values())}): "
              f"sharper only {pairs['10']}, broader only {pairs['01']}, both {pairs['11']}, neither {pairs['00']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, help="Verify and rebuild from the five local CSV snapshots")
    args = parser.parse_args()
    data = read_json("derived_counts.json")
    if args.raw_dir is not None:
        rebuilt = rebuild(args.raw_dir)
        if rebuilt != data:
            for key, value in rebuilt.items():
                if value != data[key]:
                    print(f"{key}: expected {data[key]!r}, rebuilt {value!r}")
            raise ValueError("Rebuilt statistics differ from the frozen aggregates")
        print("Verified raw snapshots and rebuilt the frozen aggregates.")
    report(data)


if __name__ == "__main__":
    main()
