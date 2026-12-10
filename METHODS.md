# What failed and what the evidence can support

The three modules are selected case studies. They do not represent every attempted analysis. Local experiment plans existed before the particular tests described as frozen. Those records were not an external preregistration. Results influenced later designs. These specific examples were selected for this release after inspection.

## 1. Two algorithms can share a false alarm

For a projected pair with discordant redshifts, the peak of each statistic exceeded its conditional simulation threshold. The shared observing calendar, red noise and imperfect simulations can affect both statistics. Reversing the components is a sensitivity test on the same data. The exact source of the false alignment is unresolved. Later dates for rank 13 did not support testing its original lags. The rank-16 later window did support the earlier lag and returned a different peak. The raw scoring logic and sampling choices are documented in [time_delay](time_delay/README.md).

## 2. Catalog absence changes the experiment

In J0826+7002, the pool of accepted A measurements has 472 exposures. Restricting the analysis to the 418 accepted pairs removes the 54 occasions needed to study B's absence. The median seeing of the A-only selection frame differs from the median computed on complete pairs. Seeing, limiting depth and astrometric matching interact. The availability gap is conditional, observational and specific to one field. [Methods and matching rules](seeing/README.md).

## 3. Detecting a change is different from locating its source

The joint score compares a diffuse template against a point competitor at the best positions on a two-dimensional grid. It uses twice the weaker band's fit improvement at common geometry. Endpoint hosts, two point sources, sky and derivatives are nuisance terms. A real foreground galaxy would still be insufficient to prove that two quasars are lensed copies.

The seven control backgrounds were exposed in earlier development. Some classifications used the absence of a visible deflector in the same survey. The three projected controls here use the northern layer. Survey and class effects are entangled. Simulations keep the observed noise fixed and inject matching template shapes. Local resampling misses long correlations and may miss central contaminants. A 99th-percentile simulated cutoff has no guaranteed 1% error rate on sky data.

The patch-5 threshold was the primary local test. Patch sizes 3 and 7 are sensitivity checks. Seven controls provide little information about rare errors. No test should count repeated placements as independent systems. The [imaging module](imaging/README.md) preserves the development gate and its failure.

## Suggested use

1. Run your method on the published counterexamples and retain every failure.
2. Document any parameter changes made after seeing these results.
3. For a generalization claim, freeze your design and evaluate new sky systems, including spectroscopically classified difficult negatives. Separate catalog coverage, alert rate, delay accuracy and source localization.
4. Keep unobservable cases separate from negative results. Do not train on these cases and describe them as a blind test.

## AI use and responsibility

This is a non-institutional hobby project. Its human initiator set the research direction and chose to document negative results. Codex and ChatGPT helped generate hypotheses, choose provisional rules, write and run analyses, audit outputs and draft the release. Some checks used separate AI sessions. These were internal checks, with shared tools and assumptions. They are not independent human replication. Errors in code, source attribution and interpretation remain possible. No telescope time was requested.
