# DEJAVU | When quasar lens searches fail

**Three reproducible case studies from an independent hobby project conducted with Codex and ChatGPT.** Version 1.0.1 · English · Unreviewed technical note

Two quasars at different redshifts passed both of our time-delay checks. Reversing their order did not eliminate the false alarm. We kept the example because it gives anyone building a new detector a concrete way to test it.

[Read the illustrated report](report/DEJAVU.pdf) · [Check the results](REPRODUCIBILITY.md) · [Data credits](SOURCES.md) · [Survey acknowledgments](ACKNOWLEDGMENTS.md) · [Rights](RIGHTS.md)

Version 1.0.1 expands the survey credits and AI disclosure and clarifies the scope of each license. All code and numerical records match v1.0.0.

## What you can test

| Case | Observation | Question for your own method |
|---|---|---|
| [01 · A false delay](time_delay/README.md) | An unrelated pair produced peaks of +270 and +240 days. Both methods crossed the guard in both orders. | Does your procedure also accept rank 13? |
| [02 · Missing measurements](seeing/README.md) | Given detection of component A, B passed selection in 233/236 sharper and 185/236 broader exposures. | Do you keep the dates when only A was accepted? |
| [03 · A localization failure](imaging/README.md) | On seven control fields, local patch calibration found 54 of 112 injected sources above threshold. Only 34 were also within 0.25 arcsec. | Can you reduce position errors without adding false flags? |

## Check the release in under a minute

Extract the archive, open a terminal in its root, and run this command with Python 3.10 or newer.

```console
python -I -B verify.py
```

No network access or third-party packages are needed for this check. It verifies checksums, reads saved delay decisions, reconstructs exposure counts and recalculates imaging thresholds from derived records. A successful check reproduces a **failed scientific gate**. For the optional numerical rebuild from original archive inputs see [replay levels](REPRODUCIBILITY.md).

## Scope

We started with a question about whether two points of light might be delayed images of one quasar. We did not establish a new gravitational lens or a reliable survey detector. This release selects three informative failures from a larger development history. It contains no new discovery claims, no population false-positive estimate and no claim that the underlying methods always fail.

The observations were public archival data. The images and dates were reused during development. The 112 injections share seven backgrounds. Three fields supplied 30 of the 34 localized detections. This package is suitable for debugging and teaching. Reserve other systems for an independent assessment.

## Who made this

Ahmet Alper Tecimer initiated and directed DEJAVU as an independent hobby project. He questioned the methods, approved the change of approach and chose to publish the negative results. ChatGPT and Codex helped design the tests, interpret results and draft the report. Codex wrote and ran the analysis code and produced the figures. AI-assisted checks share assumptions and cannot replace independent expert review. No professional affiliation or peer review is claimed. [Process and limitations](METHODS.md)

If the examples help you, cite the version in [CITATION.cff](CITATION.cff) and the original surveys and papers. Include the case and field identifier when reporting a correction. This release has no dependency on a Codex or ChatGPT account.

Original code uses the [MIT License](LICENSE-MIT.txt). Original writing and results use [CC BY 4.0](LICENSE-CC-BY-4.0.txt). See [rights and attribution](RIGHTS.md) for scope. A [machine-readable index](CASES.json) links the three cases to their evidence.
