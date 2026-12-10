# Sources, provenance and acknowledgments

This independent hobby project used publicly accessible observations and catalogs. The release includes original analysis code, small derived ledgers, source identifiers, input geometry, archive request metadata and checksums. It excludes raw light curves, full source catalogs, FITS products, third-party papers and the private development history. Use the cited archives under their applicable terms and retain their required acknowledgments.

## Time series

- [Zwicky Transient Facility light curves, IRSA](https://doi.org/10.26131/IRSA598) and [ZTF release documentation](https://irsa.ipac.caltech.edu/Missions/ztf.html). The study used DR24. The light-curve DOI names the collection. Release, query and snapshot hashes specify what was analyzed. See [IRSA use terms](https://irsa.ipac.caltech.edu/data_use_terms.html).
- [QPQ IX, Table 1](https://doi.org/10.3847/1538-4357/aab78e), [QPQ VIII](https://doi.org/10.3847/0067-0049/226/2/25) and [SDSS DR16Q](https://doi.org/10.3847/1538-4365/aba623) for control selection and redshift checks. [Requests and hashes](time_delay/provenance.json).
- [Lemon et al., Gravitationally lensed quasars in Gaia IV](https://doi.org/10.1093/mnras/stac3721). [J0826 input receipts](seeing/provenance.json). The seeing metric describes the exposure quadrant, not a direct measurement of the pair's local PSF.

## Images and sky coordinates

- [DESI Legacy Imaging Surveys acknowledgments](https://www.legacysurvey.org/acknowledgment/) and [Sky Viewer services](https://www.legacysurvey.org/viewer/urls). The original coadds and PSFs came from DR9-north and DR10-south. We acknowledge the Legacy Surveys teams, participating observatories, data centers and funding partners. Follow the full acknowledgment for any publication based on these data.
- [Gaia GraL X](https://arxiv.org/abs/2603.12810) and [CDS table A.1](https://vizier.cds.unistra.fr/viz-bin/VizieR?-source=J/A%2BA/707/A345/tablea1) supplied lens positions. [He et al. article](https://doi.org/10.1051/0004-6361/202452731) and [versioned Table 6](https://arxiv.org/html/2501.08541v1) supplied the comparison pairs. DQ and PQ are adopted literature labels.
- [Image requests and hashes](imaging/archive_manifest.json). The calculations use NumPy and Astropy. See [the Astropy citation guidance](https://www.astropy.org/acknowledging.html) when reusing this work.

We acknowledge the work of the ZTF collaboration, NASA/IPAC Infrared Science Archive, ESA Gaia mission and Data Processing and Analysis Consortium, CDS/VizieR, SDSS and the authors of the source catalogs. This project has no affiliation with or endorsement from them. Original internal revision hashes in manifests identify local analysis stages. They are not links to a public Git history.
