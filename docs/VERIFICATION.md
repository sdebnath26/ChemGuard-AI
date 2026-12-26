# v0.3 local verification
Python 3.12.16, PySCF 2.15.1, cclib 1.8.1, ASE 3.30.0, pytest 9.2.0, RDKit 2026.09.3, Streamlit 1.69.0.

- Editable installation: successful.
- 64 tests passed; one preinstalled AnyIO pytest plugin deprecation warning.
- Existing synthetic benchmark: 37/37 expected verdicts.
- Real ORCA outputs fetched via GitHub connector, original Git blob SHA matches checked; cclib correlated energies compared to printed final energies.
- Independent PySCF recomputation: 3/3 real cross-engine comparisons passed. The cases share one water geometry.
- Real force-pilot: pass, component MAE 7.3285185e-06 eV/Å (27 components).
- Raw public third-party logs intentionally excluded, reproducible via pinned blob fetch; fetch code not exercised in restricted runtime (logs obtained with connector).
- CI workflow prepared but not yet run on GitHub. Actual battery-electrolyte/MLFF validation remains outstanding.

## v0.4 local verification
- Python 3.12 / cclib 1.8.1. All 11 original Git blob digests verified; original raw files retrieved using GitHub connector and locally parsed from verified bytes.
- Batch dataset: 11/11 parsed; six pass, four review, one parsed metadata failure. Expected nonzero exit; complete derived JSON report saved.
- 76 automated tests passed (one dependency deprecation warning); 37-case synthetic regression benchmark rerun successfully.
- Dataset retrieval tested with a mocked HTTP transport; live CLI download not exercised in this restricted workspace. Raw cclib logs excluded from Git.
- Existing cross-engine pilot retained, not independently rerun as part of the v0.4 batch.
