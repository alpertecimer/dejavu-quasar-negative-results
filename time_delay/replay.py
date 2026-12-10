"""Fetch or replay the frozen E04 ranks 13–18 case study."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import HTTPRedirectHandler, build_opener

HERE = Path(__file__).resolve().parent


class RejectRedirects(HTTPRedirectHandler):
    """Limit an archive request to its recorded URL."""

    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def download(uri, cap):
    """Child process with the parent enforcing the total wall-clock limit."""
    with build_opener(RejectRedirects()).open(uri, timeout=5) as response:
        body = response.read(cap)
    if len(body) >= cap:
        raise ValueError("Archive response reached the byte cap")
    sys.stdout.buffer.write(body)


def verify(body, receipt):
    if len(body) != receipt["bytes"] or sha256(body).hexdigest() != receipt["sha256"]:
        raise ValueError(f"Archive bytes differ from the recorded snapshot: {receipt['path']}")


def fetch(cache, requests):
    for receipt in requests:
        path = cache / receipt["path"]
        if path.is_file():
            verify(path.read_bytes(), receipt)
            continue
        body = subprocess.run(
            [sys.executable, "-B", str(HERE / "replay.py"), "_download",
             receipt["uri"], str(receipt["max_bytes"])],
            stdout=subprocess.PIPE,
            timeout=receipt["max_seconds"],
            check=True,
        ).stdout
        verify(body, receipt)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(body)


def curves_for(pairs, methods):
    return [methods.Curve(*[[pair[i][key] for pair in pairs] for key in ("mjd", "mag", "magerr")])
            for i in range(2)]


def score_windows(pairs, methods):
    windows = {}
    discovery = None
    for name, sample in (("first", pairs[:180]), ("later", pairs[180:]), ("all", pairs)):
        if not sample:
            windows[name] = {"eligibility": {"eligible": False, "min_epochs": 0}}
            continue
        curves = curves_for(sample, methods)
        geometry, _ = methods.pair_geometry(*curves)
        fit = {"eligibility": methods.eligibility(*curves, geometry)}
        if name == "first":
            discovery = methods.compare(*curves, geometry)
        fit["support_at_discovery"] = {
            method: bool(geometry.supported[geometry.lags == score["lag_days"]].any())
            for method, score in discovery.items()
        }
        if fit["eligibility"]["eligible"]:
            for order, pair, sign in (("forward", curves, 1), ("reverse", curves[::-1], -1)):
                geom, _ = methods.pair_geometry(*pair)
                scores = methods.compare(*pair, geom)
                for method, score in scores.items():
                    score["within_ten"] = abs(sign * score["lag_days"] - discovery[method]["lag_days"]) <= 10
                fit[order] = scores
        windows[name] = fit
    return windows


def depth_counts(matched, cones, methods):
    sides = [set(), set()]
    identities = {}
    for row in matched:
        exposure, side = row["expid"], row["component"]
        raw = cones[side][row["raw_line"] - 2]
        identity = (raw["filefracday"], row["mjd"], float(raw["limitmag"]))
        if identity != identities.setdefault(exposure, identity) or raw["expid"] != exposure:
            raise ValueError("Exposure identity or depth mismatch")
        sides[side].add(exposure)
    depth = {exposure: identity[2] for exposure, identity in identities.items()}
    return {
        "A_given_B": methods.availability(sides[1], sides[0], depth),
        "B_given_A": methods.availability(sides[0], sides[1], depth),
    }


def evaluate(cache, requests, methods):
    from urllib.parse import parse_qs, urlparse

    cones, components = [], []
    for receipt in requests:
        body = (cache / receipt["path"]).read_bytes()
        verify(body, receipt)
        columns, rows = methods.survey_csv(body)
        if columns != receipt["columns"] or len(rows) != receipt["rows"]:
            raise ValueError("Archive schema or row count mismatch")
        cones.append(rows)
        center = parse_qs(urlparse(receipt["uri"]).query)["CIRCLE"][0]
        ra, dec, _ = map(float, center.split())
        components.append({"ra_deg": ra, "dec_deg": dec})

    matched, _ = methods.designations(cones, components)
    ranked, first, cuts = methods.paired_exposures(matched)
    curves = curves_for(first, methods)
    geometry, _ = methods.pair_geometry(*curves)
    eligibility = methods.eligibility(*curves, geometry)
    available = cuts.get("shared_distinct_exposures_before_cap", 0)
    result = {
        "status": "eligible" if eligibility["eligible"] else "ineligible",
        "available_epochs": available,
        "discovery_eligibility": eligibility,
    }
    if not eligibility["eligible"]:
        return result

    selected = [row for row in matched if row["detector"] == ranked[0]["detector"]]
    dates = sorted({row["mjd"] for row in selected})
    pairs = []
    for start in range(0, len(dates), 180):
        block = set(dates[start:start + 180])
        pairs.extend(methods.paired_exposures([row for row in selected if row["mjd"] in block])[1])
    if len(pairs) != available or pairs[:180] != first:
        raise ValueError("Full calendar differs from the discovery selection")
    result["windows"] = score_windows(pairs, methods)
    result["detection_vs_depth"] = depth_counts(selected, cones, methods)
    return result


def check(actual, expected, label):
    from math import isclose

    if isinstance(expected, dict) and isinstance(actual, dict) and actual.keys() == expected.keys():
        for key, value in expected.items():
            check(actual[key], value, f"{label}.{key}")
    elif type(expected) is float and type(actual) is float:
        if not isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-14):
            raise ValueError(f"{label}: got {actual!r}, expected {expected!r}")
    elif type(actual) is not type(expected) or actual != expected:
        raise ValueError(f"{label}: got {actual!r}, expected {expected!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("fetch", "replay"))
    parser.add_argument("--cache", required=True, type=Path, help="directory containing data/raw, outside the source tree")
    args = parser.parse_args()
    manifest = json.loads((HERE / "provenance.json").read_bytes())
    requests = manifest["requests"]
    cache = args.cache.resolve()
    if cache.is_relative_to(HERE.parent):
        parser.error("--cache must be outside the source tree")
    if args.command == "fetch":
        fetch(cache, requests)
        print(f"Verified {len(requests)} archive snapshots.")
        return

    import methods

    expected = json.loads((HERE / "expected.json").read_bytes())
    actual = {
        rank: evaluate(cache, [receipt for receipt in requests if str(receipt["rank"]) == rank], methods)
        for rank in expected
    }
    check(actual, expected, "case study")
    print(json.dumps(actual, indent=2, allow_nan=False))
    print("Verified ranks 13–18 against expected.json.", file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "_download":
        download(sys.argv[2], int(sys.argv[3]))
    else:
        try:
            main()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            raise SystemExit(str(error)) from None
