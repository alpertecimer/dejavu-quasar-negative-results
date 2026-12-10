# Seeing and catalog availability in J0826+7002

On ZTF DR24 field 840, CCD 11, quadrant 4, the fainter component B passed the catalog and matching cuts in 233/236 sharper exposures and 185/236 broader exposures, conditional on an accepted detection of the brighter component A. Those rates were 98.7% and 78.4%, a difference of 20.34 percentage points. J0826+7002 is a previously confirmed lens. The audit uses two catalog components separated by 5.8295 arcsec. [Lens classification and system description](https://doi.org/10.1093/mnras/stac3721)

## Offline replay

Run from this directory with Python 3.10 or newer. The default uses the bundled aggregate counts and requires only the Python standard library.

```text
python replay.py
```

For an independent rebuild from the archived inputs, place the five CSV files named in [provenance.json](provenance.json) in a local directory and run the following. The script checks file size, SHA-256 and row count before rebuilding and comparing the aggregate counts.

```text
python replay.py --raw-dir /path/to/local-snapshots
```

## Sample and method

Use the frozen A and B object-ID groups from the ZTF DR24 r-band (`zr`) light-curve API in MJD 58500–60300, inclusive. Retain detections assigned unambiguously to the expected component within 0.8 arcsec of its fixed sky position, with `catflags = 0`, finite magnitude and positive finite magnitude uncertainty. Restrict to the original field 840, CCD 11, quadrant 4 (readout channel 43). Join to IRSA science quadrant rows by exposure ID and confirm the exact `filefracday`, detector and filter. Require finite positive FWHM. All 472 accepted A exposures joined successfully, including all 418 with an accepted B detection. [IRSA light-curve API](https://irsa.ipac.caltech.edu/docs/program_interface/ztf_lightcurve_api.html) · [IRSA image metadata definitions](https://irsa.ipac.caltech.edu/onlinehelp/ztf/ztf/results.html)

Split the A pool at its median quadrant FWHM of 1.98659 arcsec and count any median ties separately. The broader side had 43 exposures with no row for the selected B object and eight with a B position outside the match radius. The sharper side had three exposures with no row for the selected B object. The denominator throughout is accepted A exposures in the respective subset.

The chronological check pairs each earliest unused A exposure with its next neighbor if the gap is at most seven days. It advances one exposure after a larger gap and skips equal-FWHM pairs. Of 224 pairs, 31 had B only on the sharper side and three only on the broader side. The depth-matched check considers pairs within seven days, with a FWHM difference of at least 0.25 arcsec and a limiting-magnitude difference of at most 0.10 mag. It greedily assigns disjoint pairs in ascending order of time gap, then absolute depth difference, then exposure IDs. Of 58 pairs, five had B only on the sharper side and zero only on the broader side. The aggregate files also record both/neither counts and the depth-by-FWHM cells.

## Interpretation

This exploratory audit conditions on an extracted A detection in a single, previously inspected lens and on the selected B catalog identity. The rates depend on survey depth, extraction, matching radius and catalog selection. All 54 missing B measurements occurred below the A-pool median limiting magnitude (20.85 mag), and the broader exposures were disproportionately in that shallower bin. The five discordant depth-matched pairs provide limited leverage to distinguish image quality from other causes. The quadrant-level FWHM supplies no direct measurement of the local PSF or flux mixing. These counts support no survey-wide completeness estimate or physical time-delay measurement.

## Provenance and retrieval

The case study derives from the DEJAVU E04 seeing, attrition and depth audits at revision `10dff3082ed3a3220b35717d22746cf574aa2f25`, with the frozen E02 J0826+7002 object selection. The source artifacts were `results/E04-SEEING/{comparison,attrition,depth,depth_cells,receipt}.json` and the lens selection, ID grouping and retrieval receipts in `results/E02-FRESH-SURVEY/`. This directory contains the aggregate audit counts, snapshot receipts and replay code. Keep downloaded source data outside this directory under the archive's terms. [ZTF data release reference](https://doi.org/10.26131/IRSA598) · [IRSA ZTF archive](https://irsa.ipac.caltech.edu/Missions/ztf.html) · [IRSA terms of use](https://irsa.ipac.caltech.edu/data_use_terms.html)

To attempt fresh retrieval from IRSA, use the recorded URLs verbatim. This PowerShell example downloads one file per request into a sibling directory. Use the preserved original files if the live science metadata response has changed. The replay requires exact receipt matches, including for a response that contains the same rows in a different order.

```powershell
$snapshots = New-Item -ItemType Directory -Force ../seeing-local-snapshots
$receipts = (Get-Content provenance.json -Raw | ConvertFrom-Json).snapshot_inputs
foreach ($entry in $receipts) {
    $destination = Join-Path $snapshots.FullName $entry.filename
    if (-not (Test-Path -LiteralPath $destination)) {
        curl.exe --fail --silent --show-error --max-time 150 --max-filesize 1048576 --output $destination $entry.url
        if ($LASTEXITCODE -ne 0) { throw "IRSA request failed for $($entry.filename)" }
    }
}
python replay.py --raw-dir $snapshots.FullName
```
