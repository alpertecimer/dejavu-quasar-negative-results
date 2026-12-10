# False time-delay crossings in projected quasar pairs

Two unrelated quasars can pass this lag-scoring guard on ZTF archival photometry. This case study covers six prospectively chosen QPQ IX projected pairs, ranks 13–18. Four met cadence eligibility. In the discovery window, Pearson crossed in one of four and dispersion in two of four. Rank 13 crossed both methods in both component orders. An alignment of the light curves at a trial lag is therefore insufficient evidence for a gravitational lens.

| Rank | Discovery epochs (all available) | Forward Pearson lag, k | Forward dispersion lag, k | Reverse k (Pearson / dispersion) |
|---|---:|---:|---:|---:|
| 13 | 180 (283) | +270 d, 0 | +240 d, 0 | 1 / 0 |
| 14 | 7 (7), ineligible | | | |
| 15 | 20 (20), ineligible | | | |
| 16 | 180 (680) | +55 d, 50 | +55 d, 0 | 41 / 7 |
| 17 | 180 (452) | −135 d, 11 | −215 d, 43 | 5 / 84 |
| 18 | 148 (148) | −585 d, 8 | −680 d, 6 | 10 / 0 |

A crossing requires **k ≤ 1**, where k of 99 maximum null scores equal or exceed the measured maximum. The Monte Carlo value is (k + 1)/100. A positive lag compares the first curve at t with the second at t + lag. The table lists the winning lag for each method even when its score falls below the guard.

Rank 13 is J114435.54+095921.7 and J114436.65+095904.9, with a separation of 23.476 arcsec. QPQ IX lists redshifts 2.9734 and 3.1600. Published Keck/NIRSPEC [O III] gives foreground z = 2.9731, and the positional DR16Q counterpart gives background z = 3.1510. The original QPQ background value traces to SDSS, so DR16Q corroborates it without establishing a distinct observing epoch. [QPQ IX](https://doi.org/10.3847/1538-4357/aab78e) · [QPQ VIII](https://doi.org/10.3847/0067-0049/226/2/25) · [DR16Q](https://doi.org/10.3847/1538-4365/aba623)

## Later dates and depth

- Rank 13 had 103 later common epochs. Both later-only peaks were +195 days and fell below the guard. The later window lacked support at the two original peaks, leaving direct replication inconclusive. The overlapping 283-epoch analysis returned +270 days (k = 40) and +235 days (k = 1).
- Rank 16 had 500 later common epochs that supported its original dispersion lag of +55 days. The later-only dispersion maximum was −480 days (k = 80), and the overlapping 680-epoch maximum was −615 days (k = 45).
- Rank 17 had 272 later common epochs and no later forward crossing. Rank 18 had no later common epochs.
- On rank 13's selected detector, conditional on an accepted B measurement, A was accepted on 104 of 187 exposures below the median limiting magnitude and 177 of 188 above it. Both median ties had A measurements. The association with observing depth leaves the mechanism of the lag crossing unresolved.

The sample is small and selected. The crossing counts do not estimate a search-wide false-discovery rate. The two methods share photometry, support geometry and null draws. Reverse order retains the photometry and changes which curve supplies the conditional null. Combined-window scores reuse discovery epochs.

## Replay

Use Python 3.10 or newer. The verification run used Python 3.13.5 and NumPy 2.3.5. Run from this directory in a Python environment where you can install the pinned dependency.

```text
python -m pip install -r requirements.txt
python -B replay.py replay --cache /path/to/original/DEJAVU
```

The cache is a directory outside the source tree with the twelve CSVs at the relative `path` entries in `provenance.json`. Point directly at an existing DEJAVU checkout with a populated raw cache or place preserved archive snapshots at those paths in a separate cache. Replay reads those files without network access, checks their exact lengths and SHA-256 hashes before parsing, checks the expected CSV schema and row counts, and prints aggregate results to stdout after comparing every result to `expected.json`. Floating results use a relative tolerance of 1e-12 and an absolute tolerance of 1e-14. Counts, eligibility, lag and all crossing decisions must match exactly.

If the preserved files are unavailable, attempt restoration from the recorded IRSA URLs.

```text
python -B replay.py fetch --cache /path/to/separate/cache
python -B replay.py replay --cache /path/to/separate/cache
```

Fetch makes at most twelve sequential requests, each bounded to 15 seconds and less than 1 MiB, with no redirects or automatic retries. It only writes responses matching the recorded byte lengths and hashes. Existing snapshots are verified in place. Archive reserialization or other changes can prevent exact restoration even if the service continues to return observations. This package includes no raw photometry or catalog table. [ZTF DR24 data DOI](https://doi.org/10.26131/IRSA598) · [IRSA data use terms](https://irsa.ipac.caltech.edu/data_use_terms.html)

## Frozen method

1. Select pairs from the QPQ IX frame with nonnegative declination, redshift gap of at least 0.10 and separation from 6 to 40 arcsec. Use ascending SHA-256 allocation order outside the original panel, excluding component positions within 1 arcsec of those already allocated or inspected. Freeze ranks 13–14 and then 15–18 before their respective requests. Replay starts at these frozen requests.
2. Query each component in a 1 arcsec DR24 r-band cone over MJD 58500–60300. Require a unique assignment within 0.8 arcsec to the designated component, zero catalog flags, finite magnitude and positive finite magnitude uncertainty. Use archive MJD in days and magnitudes as supplied. Select the detector tuple (field, CCD, quadrant) with the most shared exposure IDs, breaking ties lexicographically. Within each component and exposure choose smallest separation, then smallest uncertainty, then object ID. Collapse equal MJD by smallest sum of squared magnitude errors and then numeric exposure ID. Use the earliest 180 common epochs for discovery.
3. Scan a 5-day symmetric grid out to the smaller of 2000 days and 45% of the shorter time span, rounded down to a multiple of 5 days. At each offset compare the curves in both directions. Use exact matches within 1e-9 days or interpolate between enclosing epochs at most 30 days apart. For each direction require 25 anchors, 15 distinct interpolation endpoints, an anchor span of 180 days, and at least three fixed 60-day bins with five anchors each, measured from the earliest epoch. A window qualifies with at least 40 epochs, 365 days of coverage, 21 supported trial lags and a run of five consecutive supported lags.
4. Average the two directional Pearson correlations. For dispersion, subtract the weighted mean from the magnitude differences and take the negative average of the two weighted residual variances. Use inverse variance weights with the anchor error and squared linear interpolation weights for the two endpoint errors. For ties at the maximum, prefer the smallest absolute lag, then the smaller signed lag.
5. Leave the first curve fixed. Fit a stationary Ornstein–Uhlenbeck process to the second curve using a constant mean and scalar innovations likelihood with measurement errors. The damping grid is 5 × 2^j days for j = 0 through 9. Stationary scatter is r × 2^j for j = −4 through 1, where r is the larger of sample standard deviation and median magnitude uncertainty. Use 99 seeded PCG64 draws (seed 2026112102) at the exact second-curve dates with Gaussian measurement noise. Apply the same lag scan to each draw and count maxima at least as large as the observed maximum. Repeat in reverse component order.
6. For eligible discovery fields, replay the same detector/epoch rules on the full time series. Score the first 180 epochs, disjoint later epochs, and all epochs where eligible. Record later support at the original forward maxima and whether each new peak is within 10 days of the original peak after orienting its sign consistently.

`methods.py` carries the required numerical and QC routines from the original DEJAVU implementation with local imports. `provenance.json` records both freeze timestamps and revisions, hashes of the original source files and study records, and acquisition receipts with precise query positions, retrieval times and archive hashes. The extraction revision identifies the local repository head at packaging. File hashes identify the source bytes used for extraction.
