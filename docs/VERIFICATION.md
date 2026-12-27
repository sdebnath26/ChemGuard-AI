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

## v0.6.0 verification

- Full local test suite: 98 passed, including actual cached rMD17 data and a freshly calculated PySCF gradient. A generic third-party pytest deprecation warning was observed.
- Original synthetic regression runner: verdict accuracy, candidate-group accuracy, failure detection recall all 1.0.
- Real rMD17 CLI rerun exactly reproduced the recorded JSON on the verification environment.
- Actual 1,000-frame rMD17 NPZ conversion to ASE extended XYZ succeeded; a self-pair audit returned zero error for all 27,000 force components (a unit/round-trip control, not independent model validation).
- The QCArchive public API connection failed; local QCSchema adapter verified using synthetic fixtures and fresh PySCF output.
- CI can execute the deterministic tests without external datasets; the real-data test explicitly skips if the pinned archive is not cached. To exercise it, run the documented rMD17 fetch and benchmark command first.

## v0.7.0 verification

- Local full test suite: 112 passed (one third-party pytest deprecation warning), including the v0.6 cached real dataset and the new Streamlit interaction tests.
- Existing synthetic regression still achieves 1.0 verdict and candidate-group accuracy.
- New 29-case controlled benchmark reproduces the recorded triage verdicts and policy ablation exactly. Six supported cases admitted, 23 unsupported cases blocked by the full grounded gate.
- CLI example rejected a fabricated reference and admitted a matching catalog precedent. No external LLM was called.
- Three source equations are manually curated; the benchmark cases are dependent mutations, not an estimate of real-world hallucination rates.

## v0.10.0 verification (cumulative v0.8–v0.10)

- Full local test suite: 127 passed, one third-party pytest deprecation warning. Previous synthetic benchmark remains 100% verdict and candidate-group accuracy.
- Nine controlled model-output case groups reproduce exactly, with three supported admissions, zero unsupported admissions, six abstentions; no real LLM outputs were acquired.
- All 24 actual PySCF PBE energy/analytic-gradient calculations converged. One water calculation was freshly rerun as part of the tests and agreed with the saved result.
- ORCA inputs and manifest were generated and SHA-256 checked; synthetic formatting fixtures exercise ORCA artifact ingestion, modified input rejection, geometry alignment and numeric mismatch detection.
- Actual ORCA comparison is pending; audit of the input-only directory returned 24 review, zero pass/fail, exit 2. No cluster jobs were submitted.
- The standalone job package includes an optional site-specific Slurm template (syntax checked only); actual cluster ORCA version and output format may need parser adaptation.
