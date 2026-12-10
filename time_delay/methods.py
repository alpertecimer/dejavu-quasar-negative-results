"""Numerical and quality-control routines extracted from the E04 study chain."""
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from io import StringIO
from itertools import groupby
from math import asin, cos, floor, isfinite, pi, radians, sin, sqrt
from statistics import median

import numpy as np

NULL_SEED = 2026112102
N_DRAWS = 99
LAG_STEP_DAYS = 5


@dataclass(frozen=True)
class Curve:
    time: np.ndarray
    value: np.ndarray
    uncertainty: np.ndarray

    def __post_init__(self):
        time, value, uncertainty = (
            np.asarray(values, dtype=float) for values in (self.time, self.value, self.uncertainty)
        )
        if time.ndim != 1 or time.shape != value.shape or time.shape != uncertainty.shape:
            raise ValueError("curve columns must be one-dimensional arrays of equal length")
        if not all(np.isfinite(values).all() for values in (time, value, uncertainty)):
            raise ValueError("curve columns must be finite")
        if np.any(uncertainty <= 0):
            raise ValueError("curves require positive uncertainties")
        order = np.argsort(time, kind="stable")
        if np.any(np.diff(time[order]) == 0):
            raise ValueError("curve epochs must be distinct after QC")
        for name, values in zip(("time", "value", "uncertainty"), (time, value, uncertainty)):
            object.__setattr__(self, name, values[order])


@dataclass(frozen=True)
class Direction:
    anchor: np.ndarray
    left: np.ndarray
    right: np.ndarray
    fraction: np.ndarray
    counts: tuple

    @property
    def supported(self):
        n_anchor, n_endpoints, span, n_bins = self.counts
        return n_anchor >= 25 and n_endpoints >= 15 and span >= 180 and n_bins >= 3


@dataclass(frozen=True)
class Geometry:
    lags: np.ndarray
    directions: tuple

    @property
    def counts(self):
        return np.asarray([[ab.counts, ba.counts] for ab, ba in self.directions], dtype=float)

    @property
    def supported(self):
        return np.asarray([ab.supported and ba.supported for ab, ba in self.directions])


def lag_grid(a_time, b_time):
    span = min(_span(a_time), _span(b_time))
    bound = LAG_STEP_DAYS * floor(min(2000, 0.45 * span) / LAG_STEP_DAYS)
    return np.arange(-bound, bound + LAG_STEP_DAYS, LAG_STEP_DAYS)


def _span(ordered_times):
    return float(ordered_times[-1] - ordered_times[0]) if ordered_times.size else 0.0


def _bins(times, origin):
    _, index = np.unique(np.floor((times - origin) / 60), return_inverse=True)
    return index


def interpolation(anchors, other, lag, bin_index):
    """Return interpolation geometry for one direction of a trial lag."""
    if not anchors.size or not other.size:
        empty = np.empty(0, dtype=np.intp)
        return Direction(empty, empty, empty, np.empty(0), (0, 0, 0.0, 0))

    requested = anchors + lag
    insertion = np.searchsorted(other, requested)
    left = (insertion - 1).clip(0, other.size - 1)
    right = insertion.clip(0, other.size - 1)
    dist_left = np.abs(requested - other[left])
    dist_right = np.abs(requested - other[right])
    exact = np.minimum(dist_left, dist_right) <= 1e-9
    nearest = np.where(dist_left <= dist_right, left, right)
    gap = other[right] - other[left]
    bracket = (other[left] < requested) & (requested < other[right]) & (gap <= 30)
    use = exact | bracket

    anchor = np.flatnonzero(use)
    left = np.where(exact, nearest, left)[use]
    right = np.where(exact, nearest, right)[use]
    fraction = np.zeros(anchor.size)
    linear = left != right
    fraction[linear] = (
        (requested[anchor[linear]] - other[left[linear]]) / gap[anchor[linear]]
    )

    distinct_endpoints = int(np.count_nonzero(np.bincount(np.concatenate((left, right)))))
    n_bins = int(np.count_nonzero(np.bincount(bin_index[anchor]) >= 5))
    counts = (anchor.size, distinct_endpoints, _span(anchors[anchor]), n_bins)
    return Direction(anchor, left, right, fraction, counts)


def geometry(a_time, b_time, lags, origin):
    """Precompute bidirectional cadence support with the original bin origin."""
    a_bins = _bins(a_time, origin)
    b_bins = _bins(b_time, origin)
    directions = tuple(
        (interpolation(a_time, b_time, lag, a_bins), interpolation(b_time, a_time, -lag, b_bins))
        for lag in lags
    )
    return Geometry(lags, directions)


def pair_geometry(a, b):
    lags = lag_grid(a.time, b.time)
    origin = min((curve.time[0] for curve in (a, b) if curve.time.size), default=0.0)
    return geometry(a.time, b.time, lags, origin), origin


def eligibility(a, b, geom):
    supported = geom.supported
    min_epochs = min(a.time.size, b.time.size)
    min_span = min(_span(a.time), _span(b.time))
    longest = max((sum(1 for _ in run) for valid, run in groupby(supported) if valid), default=0)
    n_supported = int(supported.sum())
    return {
        "min_epochs": min_epochs,
        "min_span": min_span,
        "supported": n_supported,
        "longest_supported_run": longest,
        "bound": int(geom.lags[-1]),
        "eligible": min_epochs >= 40 and min_span >= 365 and n_supported >= 21 and longest >= 5,
    }


def _direction_score(anchor_values, other_values, direction):
    x = anchor_values[..., direction.anchor]
    y = other_values[..., direction.left]
    # Use the epoch value unchanged for exact matches, even when the subtraction
    # required by interpolation would be numerically unsafe for extreme inputs.
    linear = direction.left != direction.right
    y[..., linear] += direction.fraction[linear] * (
        other_values[..., direction.right[linear]] - y[..., linear]
    )

    # Reject constant vectors explicitly: their computed mean can round away from
    # the repeated value and leave a spurious nonzero centered norm.
    variable = np.any(x != x[..., :1], axis=-1) & np.any(y != y[..., :1], axis=-1)
    x -= np.mean(x, axis=-1, keepdims=True)
    y -= np.mean(y, axis=-1, keepdims=True)
    denom = np.linalg.norm(x, axis=-1) * np.linalg.norm(y, axis=-1)
    numer = np.sum(x * y, axis=-1)
    valid = variable & (denom > 0) & np.isfinite(denom) & np.isfinite(numer)
    return np.divide(numer, denom, where=valid, out=np.full(np.shape(numer), np.nan))


def lag_scores(a_values, b_values, geom):
    """Score a single pair or batched pairs with the same cadence."""
    batch_shape = np.broadcast_shapes(a_values.shape[:-1], b_values.shape[:-1])
    result = np.full((*batch_shape, geom.lags.size), np.nan)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        for i, (ab, ba) in enumerate(geom.directions):
            if ab.supported and ba.supported:
                result[..., i] = (
                    _direction_score(a_values, b_values, ab)
                    + _direction_score(b_values, a_values, ba)
                ) / 2
    return result


def _tie_key(lag):
    return (abs(lag), lag)


def winning_peak(lags, scores):
    finite = np.isfinite(scores)
    if not finite.any():
        return None
    score = float(np.max(scores[finite]))
    lag = int(min(lags[scores == score], key=_tie_key))
    return {"lag_days": lag, "score": score}


def fit_ou(curve):
    """Fit the independent constant-mean OU null by scalar innovations."""
    mean = float(np.mean(curve.value))
    r = float(max(np.std(curve.value, ddof=1), np.median(curve.uncertainty)))
    grid = []
    best = None
    if not np.isfinite(mean) or not np.isfinite(r):
        return {"mean_mag": mean if np.isfinite(mean) else None, "r_mag": None, "best": None, "grid": []}

    values = curve.value - mean
    noise_variance = curve.uncertainty ** 2
    gaps = np.diff(curve.time)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        for k in range(10):
            damping = 5 * 2**k
            transition = np.exp(-gaps / damping)
            innovation_fraction = -np.expm1(-2 * gaps / damping)
            for j in range(-4, 2):
                sigma = r * 2.0**j
                stationary_variance = np.float64(sigma) ** 2
                state = 0.0
                variance = stationary_variance
                likelihood = 0.0
                for i, (value, noise) in enumerate(zip(values, noise_variance)):
                    if i:
                        state *= transition[i - 1]
                        variance = (
                            transition[i - 1] ** 2 * variance
                            + stationary_variance * innovation_fraction[i - 1]
                        )
                    residual = value - state
                    pred_var = variance + noise
                    likelihood -= 0.5 * (np.log(pred_var) + residual ** 2 / pred_var)
                    state += variance / pred_var * residual
                    variance *= noise / pred_var
                row = {
                    "damping_days": damping,
                    "stationary_sd_mag": sigma,
                    "damping_exponent": k,
                    "sd_exponent": j,
                    "log_likelihood_without_constant": float(likelihood) if np.isfinite(likelihood) else None,
                }
                grid.append(row)
                if np.isfinite(likelihood) and (best is None or likelihood > best["log_likelihood_without_constant"]):
                    best = row
    if best is not None:
        best = {
            **best,
            "damping_boundary": best["damping_exponent"] in (0, 9),
            "sd_boundary": best["sd_exponent"] in (-4, 1),
        }
    return {"mean_mag": mean, "r_mag": r, "best": best, "grid": grid}


def stationary_ou(times, damping, sigma, rng):
    gaps = np.diff(times)
    transition = np.exp(-gaps / damping)
    scale = sigma * np.sqrt(-np.expm1(-2 * gaps / damping))
    draws = rng.standard_normal(times.size)
    latent = np.empty(times.size)
    latent[0] = sigma * draws[0]
    for i in range(1, times.size):
        latent[i] = transition[i - 1] * latent[i - 1] + scale[i - 1] * draws[i]
    return latent


def null_draws(a, b, geom, primary):
    fit = fit_ou(b)
    null_values = np.full((N_DRAWS, b.time.size), np.nan)
    scores = np.full((N_DRAWS, geom.lags.size), np.nan)
    peaks = [None] * N_DRAWS
    if fit["best"] is not None:
        rng = np.random.Generator(np.random.PCG64(NULL_SEED))
        damping = fit["best"]["damping_days"]
        sigma = fit["best"]["stationary_sd_mag"]
        for i in range(N_DRAWS):
            latent = stationary_ou(b.time, damping, sigma, rng)
            null_values[i] = fit["mean_mag"] + latent + rng.normal(scale=b.uncertainty)
        scores = lag_scores(a.value, null_values, geom)
        peaks = [winning_peak(geom.lags, row) for row in scores]
    valid = sum(peak is not None for peak in peaks)
    exceedances = (
        sum(peak["score"] >= primary["score"] for peak in peaks)
        if primary is not None and valid == N_DRAWS
        else None
    )
    p_value = (1 + exceedances) / (N_DRAWS + 1) if exceedances is not None else None
    return {
        "ou_fit": fit,
        "draws": peaks,
        "successful_draws": valid,
        "failed_draws": N_DRAWS - valid,
        "exceedances": exceedances,
        "p_value": p_value,
        "assessment": "valid" if p_value is not None else "inconclusive",
    }, {"b_values": null_values, "scores": scores}


def loss(x, y, ex, ey, direction):
    i,l,r,f = direction.anchor,direction.left,direction.right,direction.fraction
    weights = 1/(ex[i]**2 + ((1-f)*ey[l])**2 + (f*ey[r])**2)
    weights /= weights.sum()
    delta = x[...,i] - (y[...,l] + f*(y[...,r]-y[...,l]))
    centered = delta - np.sum(delta*weights,axis=-1,keepdims=True)
    return np.sum(weights*centered**2,axis=-1)


def compare(a,b,geometry):
    peak = winning_peak(geometry.lags,lag_scores(a.value,b.value,geometry))
    null,draws = null_draws(a,b,geometry,peak)
    values = np.vstack([b.value,draws["b_values"]])
    scores = np.full((len(values),len(geometry.lags)),np.nan)
    for j,(ab,ba) in enumerate(geometry.directions):
        if ab.supported and ba.supported:
            scores[:,j] = -(loss(a.value,values,a.uncertainty,b.uncertainty,ab)
                           + loss(values,a.value,b.uncertainty,a.uncertainty,ba))/2
    best = winning_peak(geometry.lags,scores[0])
    maxima = np.nanmax(scores[1:],axis=1)
    if null["successful_draws"] != 99 or not np.isfinite(maxima).all():
        raise ValueError("Incomplete conditional null")
    return dict(pearson=dict(**peak,k=null["exceedances"]),
                dispersion=dict(**best,k=int(sum(maxima >= best["score"]))))


def survey_csv(data):
    reader = csv.DictReader(StringIO(data.decode("utf-8-sig"), newline=""))
    fields = reader.fieldnames
    required = {"oid", "expid", "mjd", "mag", "magerr", "catflags", "filtercode",
                "ra", "dec", "field", "ccdid", "qid"}
    if fields is None or not required <= set(fields):
        raise ValueError("ZTF response lacks required columns")
    rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("malformed ZTF CSV row")
    return fields, rows


def angular_separation(a, b):
    ra1, dec1, ra2, dec2 = map(radians, (*a, *b))
    hav = sin((dec2 - dec1) / 2)**2 + cos(dec1) * cos(dec2) * sin((ra2 - ra1) / 2)**2
    return 2 * asin(min(1, sqrt(hav))) * 648000 / pi


class AmbiguousCrossmatch(ValueError):
    """Rows or object IDs cannot be uniquely assigned by the frozen rules."""


def matched_rows(rows, components):
    coordinates = [(source["ra_deg"], source["dec_deg"]) for source in components]
    accepted = []
    counts = Counter()
    oids = defaultdict(set)
    for line, row in enumerate(rows, start=2):
        if row["filtercode"] != "zr":
            raise ValueError("unexpected filter in r-band response")
        t, mag, err, ra, dec = (float(row[key] or "nan") for key in ("mjd", "mag", "magerr", "ra", "dec"))
        if not isfinite(t) or not 58500 <= t <= 60300:
            raise ValueError("unexpected MJD in bounded response")
        if not isfinite(ra) or not isfinite(dec):
            counts["invalid_position"] += 1
            continue
        distances = [angular_separation((ra, dec), point) for point in coordinates]
        near = [i for i, d in enumerate(distances) if d <= 0.8]
        if len(near) > 1:
            raise AmbiguousCrossmatch(f"survey line {line} matches both Gaia sources")
        if not near:
            counts["outside_match_radius"] += 1
            continue
        if int(row["catflags"]) != 0:
            counts["nonzero_catflags"] += 1
            continue
        if not (isfinite(mag) and isfinite(err) and err > 0):
            counts["invalid_photometry"] += 1
            continue
        component = near[0]
        oids[row["oid"]].add(component)
        if len(oids[row["oid"]]) > 1:
            raise AmbiguousCrossmatch(f"ZTF object ID {row['oid']} matches both Gaia sources")
        accepted.append({
            "component": component, "mjd": t, "mag": mag, "magerr": err, "raw_line": line,
            "separation_arcsec": distances[component], "oid": row["oid"], "expid": row["expid"],
            "detector": tuple(int(row[key], 0) for key in ("field", "ccdid", "qid")),
        })
    counts["passed"] = len(accepted)
    if sum(counts.values()) != len(rows):
        raise ValueError("QC accounting mismatch")
    return accepted, dict(counts)


def row_preference(row):
    return row["separation_arcsec"], row["magerr"], row["oid"]


def paired_exposures(rows):
    detectors = defaultdict(lambda: (defaultdict(list), defaultdict(list)))
    for row in rows:
        detectors[row["detector"]][row["component"]][row["expid"]].append(row)

    ranked = []
    for detector, (a, b) in detectors.items():
        ranked.append({
            "detector": detector, "detections": [sum(map(len, a.values())), sum(map(len, b.values()))],
            "unique_exposures": [len(a), len(b)],
            "shared_exposures": len(a.keys() & b.keys()),
        })
    ranked.sort(key=lambda entry: (-entry["shared_exposures"], entry["detector"]))
    if not ranked or not ranked[0]["shared_exposures"]:
        return ranked, [], {}

    a, b = detectors[ranked[0]["detector"]]
    shared = sorted(a.keys() & b.keys(), key=int)
    pairs = []
    duplicate_rows = 0
    for expid in shared:
        best = []
        for group in (a[expid], b[expid]):
            duplicate_rows += len(group) - 1
            preferred = min(group, key=row_preference)
            tied = [row for row in group if row_preference(row) == row_preference(preferred)]
            if len({(row["mjd"], row["mag"]) for row in tied}) > 1:
                raise AmbiguousCrossmatch(f"conflicting equally ranked rows for exposure {expid}")
            best.append(preferred)
        if best[0]["mjd"] != best[1]["mjd"]:
            raise AmbiguousCrossmatch(f"A and B have differing MJD for exposure {expid}")
        pairs.append(best)

    groups = defaultdict(list)
    for pair in pairs:
        groups[pair[0]["mjd"]].append(pair)
    unique = [
        min(groups[mjd], key=lambda pair: (sum(row["magerr"]**2 for row in pair), int(pair[0]["expid"])))
        for mjd in sorted(groups)
    ]
    retained = unique[:180]
    return ranked, retained, {
        "rows_other_detectors": sum(sum(item["detections"]) for item in ranked[1:]),
        "rows_at_unshared_exposures_in_chosen_detector": sum(
            len(group) for side in (a, b) for expid, group in side.items() if expid not in a or expid not in b
        ),
        "duplicate_rows_at_shared_exposures": duplicate_rows,
        "duplicate_mjd_exposures": len(pairs) - len(unique),
        "shared_distinct_exposures_before_cap": len(unique),
        "shared_exposures_excluded_by_cap": len(unique) - len(retained),
    }


def designations(cones, components):
    a, b = cones
    accepted, counts = matched_rows(a + b, components)
    first_b = 2 + len(a)
    designated = [row for row in accepted if row["component"] == int(row["raw_line"] >= first_b)]
    for row in designated:
        if row["component"] == 1:
            row["raw_line"] -= len(a)
    return designated, {**counts, "accepted_other_cone": len(accepted) - len(designated)}


def availability(anchor, other, depth):
    if not anchor:
        return None
    center = median(depth[k] for k in anchor)
    cells = {}
    for k in anchor:
        label = "deep" if depth[k]>center else "shallow" if depth[k]<center else "tie"
        cell = cells.setdefault(label,dict(n=0,both=0))
        cell["n"] += 1
        cell["both"] += int(k in other)
    return dict(median=center,cells=cells)
