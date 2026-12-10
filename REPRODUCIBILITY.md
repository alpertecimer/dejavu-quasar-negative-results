# How to check this release

Start in the directory containing verify.py. Keep downloads outside this directory. The source tree is identical in the GitHub and Zenodo packages.

## 1. Check recorded evidence offline

Run `python -I -B verify.py` with Python 3.10 or later. It checks each listed SHA-256 digest, counts forward crossings and checks rank 13 in both orders, sums the seeing cells, and reconstructs imaging thresholds and decisions. The last line should begin with **Offline verification passed**. Checksums detect changes relative to the supplied list. They cannot authenticate the author.

This check reads stored delay statistics and aggregated exposure counts. It does not fit light curves, reconstruct exposure matches or measure pixels. No account or third-party package is needed.

## 2. Rebuild from matching archive snapshots

Use separate environments for the time and image calculations. Follow the linked instructions for paths, dependencies and optional downloads.

| Procedure | Exact inputs used for the release check | Expected comparison |
|---|---|---|
| [Time delay](time_delay/README.md) | 12 cached light-curve responses | Python 3.13.5 and NumPy 2.3.5. Refit six pairs and compare against expected.json. |
| [Seeing](seeing/README.md) | 5 cached tables | Standard library. Rebuild the conditional exposure counts and matched comparisons. |
| [Image scores](fits_replay/README.md) | 60 FITS files and supplied geometry | Python 3.14.7, NumPy 2.5.5 and Astropy 8.0.3. Compare 585 trial records and 11,520 simulated maxima. |
| [Image decisions](imaging/README.md) | Bundled derived records | Rebuild 75 thresholds and the localization gate. |

The authoring workflow checked these calculations against local snapshots. We have not verified that fresh archive queries still return identical bytes. A changed file or unavailable endpoint blocks exact replay of that step. Record any new snapshot as a separate experiment. Never replace a reference hash to force a pass.

## 3. Test a new method

Use these exposed examples for debugging. State which examples informed your choices. Freeze the model and thresholds before evaluating untouched fields. Retain missing measurements, track the number of distinct fields and distinguish an alert from a correct position. See [methods and limits](METHODS.md).
