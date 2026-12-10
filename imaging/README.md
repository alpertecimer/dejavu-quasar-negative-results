# PH06b imaging replay

PH06b is an educational, AI-assisted negative result on archival images of gravitational-lens and comparison systems. Resampling 5 × 5 outer pixel patches improved the localization of artificial extended sources from **3/112** to **34/112** compared with outer-PSF scaling. The primary method fell short of the prespecified **56/112** gate. Three of the seven control fields account for **30 of the 34** successes.

## Run offline

From this directory, use Python 3.9 or newer with its standard library.

```text
python reproduce.py
python reproduce.py --json
```

The script recomputes thresholds, flags, localization counts, per-field concentration and the decision from saved measurements. This is a post-fit replay. The script starts from recorded scores, localization errors and simulated null maxima. For the separate workflow that starts from FITS, see [FITS replay](../fits_replay/README.md).

## Results

All methods use the same 112 extended injections across seven comparison fields. A trial is localized when its score exceeds the cutoff and its best diffuse position is within 0.25 arcsec of the injection. The point and host columns count flags on 56 injected point sources and 28 injected endpoint hosts, respectively. The lens column counts flags on eight untouched known-lens fields.

| Method | Extended flags | Localized | Point flags | Host flags | Control fields with impostor flags | Untouched control flags | Untouched lens flags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 0/112 | 0/112 | 1 | 0 | 1 | 0/7 | 6/8 |
| Outer-PSF scale | 5/112 | 3/112 | 1 | 0 | 1 | 0/7 | 6/8 |
| Patch 5, primary | 54/112 | 34/112 | 0 | 0 | 0 | 0/7 | 7/8 |
| Patch 3, sensitivity | 60/112 | 40/112 | 0 | 0 | 0 | 0/7 | 7/8 |
| Patch 7, sensitivity | 56/112 | 36/112 | 0 | 0 | 0 | 0/7 | 7/8 |

The gain was 31/112 (27.7 percentage points), clearing the 15-point improvement requirement. Patch 5 also cleared the limits of one control field with new impostor flags and zero untouched control flags. Patch sizes 3 and 7 were sensitivity checks. The strongest contributors were J1424+3439 (12/16), J0154-0048 (10/16) and J0043+0424 (8/16). Dual-quasar controls contributed 31/64 and projected controls 3/48. All projected controls use the northern survey layer, so the comparison cannot isolate the control class from survey effects.

The raw best position was already outside the tolerance in 56 of 112 trials, including every trial on J1246+5030. The remaining 22 localization misses were within tolerance but below the cutoff. Repeated injections on exposed fields share their backgrounds. The zero false flags under patch 5 and the 99th percentile of the simulated null provide no measured survey false-alarm rate, precision, or completeness. Independent validation would be needed before use in candidate selection.

## What the replay recalculates

The joint score is the best diffuse template gain minus the best point template gain. At each template, the joint gain takes twice the smaller of the two nonnegative band gains. Original uses unscaled gains. Outer-PSF scaling divides each band's gain by the square of that field's robust outer PSF-filtered scale. Both inherited cutoffs are the largest score among 11 original calibration challenges on controls in other matched blocks, floored at zero. The replay uses the saved PH06 calibration measurements for these cutoffs and the PH06b measurements for evaluation, including the untouched field.

For patch methods the original score and location are reused. The original run used 256 tiled noise realizations per field and patch size, with replacement from valid outer-image patches in each band independently. It excluded the central 25 × 25 fit from the patch pool. For each realization the run stored the highest score over the 11 original negative challenges, each scored across the template grid. The replay takes the higher empirical 99th percentile of those maxima and floors it at zero. Band-independent draws, patch edges and the use of outer pixels limit how closely this null can represent long-range covariance and central source residuals.

## Files and archive provenance

| File | Contents |
| --- | --- |
| `fields.csv` | Fifteen public sky identifiers with control/lens class, matched block and archive layer. DQ denotes dual-quasar controls and PQ projected controls. |
| `cases.csv` | Eleven calibration cases, including the untouched case, and 28 PH06b evaluation placements. Fraction is measured from the first toward the second component. Offset is perpendicular to that axis in arcsec. Sigma is the injected Gaussian width in arcsec, with zero used for a point. Weighted norm is the dimensionless injected inverse-variance-weighted amplitude in each band before nuisance projection. |
| `trials.csv` | Derived scores and localization errors in arcsec by field and case. Errors are present for extended injections. The final two columns carry the earlier PH06 scores used only to derive the inherited cutoffs. |
| `null_maxima.csv` | Recorded maximum score per field, patch size in pixels and zero-based draw index. |
| `measurement_provenance.json` | Original PH06b run receipt references and hashes for the exported data. |
| `archive_manifest.json` | Sixty exact requests for 15 fields × 2 bands × 2 products. Each entry carries the archival URL, retrieval time, expected file name, byte length and SHA-256. |

The archive manifest records the two image sources (PH04 r and PH03 z), their native cutouts with inverse variance and corresponding PSF files. The package contains no FITS or other pixel arrays. The recorded fetches were limited to exact URLs, 15 seconds and 256 KiB per response, with at least two seconds between requests and an early stop on HTTP 429. Keep any retrieved FITS outside the package and compare length and SHA-256 to the manifest before using it. The archived receipts describe historical responses. Consult the layer's terms and the [Legacy Surveys acknowledgment guidance](https://www.legacysurvey.org/acknowledgment/) for use of the source imagery.
