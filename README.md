# ChemGuard-AI v0.10.0

**A feedback-guided validation harness for computational chemistry and AI-generated scientific records.**

ChemGuard-AI routes normalized structured data to deterministic chemistry checks and records evidence and diagnostic feedback. It is an original, offline-first prototype inspired by the harness architecture in ReTRACE, not an implementation of ReTRACE's retrosynthesis engine.

```mermaid
flowchart LR
    A[Structured candidate] --> B[Allowlisted action gate]
    B --> C[Deterministic validators]
    C --> D[Findings and admission gate]
    D -->|pass| E[Audit report]
    D -->|fail or review| F[Diagnostic feedback]
    F --> G[Next supplied candidate or human review]
    G --> B
```

## v0.8–v0.10: captured model evaluation, uncertainty and independent DFT evidence

- v0.8: audit externally captured, typed candidate samples against the restricted educational catalog with independently supplied case labels. No LLM has been called for the controlled benchmark.
- v0.9: group structured equivalent proposals, quantify categorical entropy and majority support, and combine the confidence gate with independent verification; compare risk and coverage. Nine controlled case groups yield three supported admissions, zero unsupported admissions, six abstentions.
- v0.10: prepare 24 fixed-geometry PBE energy/gradient ORCA jobs and fresh PySCF references for four small molecules, two basis sets and three geometries. Cross-engine validation is pending actual ORCA cluster outputs.

```bash
chemguard model-eval examples/model_eval_controlled.json --sweep
chemguard dft-prepare dft_jobs
chemguard dft-local --output my_pyscf_reference.json
chemguard dft-audit dft_jobs datasets/dft_pyscf_results.json
```

See [model evaluation and uncertainty](docs/MODEL_EVALUATION.md) and [cluster DFT plan](docs/DFT_CAMPAIGN.md). Exact categorical entropy is not full semantic entropy or calibrated confidence; fixed-geometry comparisons do not validate pathways or experimental accuracy.

## v0.7: evidence-grounded educational retrosynthesis

A restricted single-step precedent retriever and candidate verifier against three independently sourced M-CSA biochemical equations. The original hybrid combines exact retrieval, molecular/charge conservation, typed claim checks, source matching and abstention. It does not generate novel reaction routes, infer conditions or call a live LLM.

```bash
chemguard retro-plan l-malate
chemguard retro-review examples/retro_candidates.json
chemguard retro-benchmark
```

In 29 controlled cases (six supported, 23 contradictory or insufficient-evidence), the grounded gate admitted six supported and zero unsupported candidates; chemistry-only admitted 18 unsupported candidates. The tests are catalog mutations, not real LLM responses. See the [literature review, algorithm, limitations and benchmark](docs/RETROSYNTHESIS.md).

## v0.6: real 1,000-frame comparative benchmark

ChemGuard validates the public rMD17 ethanol test split 01, comparing original and revised DFT energies and forces on 1,000 corresponding snapshots. The hash-pinned [manifest](datasets/rmd17_ethanol_manifest.json) and [actual results](datasets/rmd17_ethanol_results.json) retain all scientific discrepancies: aligned energy MAE 0.004347 eV/atom, force component MAE 0.184272 eV/Å, 1,000/1,000 frame tolerance failures. Four thousand controlled challenges (exact reference, energy error, force error, nonfinite force) achieve 100% verdict accuracy. These are artificial defects on real reference arrays, not model outputs or general safety scores.

```bash
python -m pip install -e ".[science,dev]"
chemguard rmd17-benchmark reference_cache/rmd17/ethanol_test_01.npz --fetch --output my_rmd17_results.json
chemguard qcschema exported_gradient_records.json reference.extxyz
```

The local QCSchema v1 gradient adapter was tested with fixtures and a fresh PySCF gradient; the public QCArchive server was unreachable during this release. See [benchmark interpretation and reproduction](docs/RMD17_BENCHMARK.md). No raw external data is bundled.

## v0.5: independent experimental validation

Four NIST CCCBDB experimental equilibrium bond lengths are compared against eight fresh PySCF RHF/MP2 cc-pVDZ electronic-energy minima. The recorded results have **3 pass, 5 fail**, using a predefined exploratory 0.020 Å tolerance. RHF and MP2 mean absolute errors are 0.04671 and 0.04006 Å respectively. This is a small experimental validation pilot, not a general accuracy or safety claim.

```bash
python -m pip install -e ".[science,dev]"
chemguard experiment datasets/nist_diatomic_manifest.json --output my_experiment.json
```

Exit 1 is expected because real discrepancies are retained. See [reference manifest](datasets/nist_diatomic_manifest.json), [measured results](datasets/nist_diatomic_results.json) and [reproduction guide](docs/EXPERIMENTAL_VALIDATION.md). The release also provides a local revised MD17 NPZ-to-ASE converter; its schema/unit tests use synthetic fixtures, not downloaded rMD17 data.

## v0.4: real cclib dataset intake and integrity auditing

The new dataset pipeline ingests hash-pinned public computational chemistry logs from ORCA, Gaussian, GAMESS and NWChem. It preserves parser-reported method, basis, charge, multiplicity, geometry, distinct energy arrays, frequencies and gradient summaries, and emits a traceable per-file audit.

The curated [manifest](datasets/cclib_manifest.json) references 11 genuine external logs. [Results](datasets/cclib_results.json) from cclib 1.8.1: 11/11 parsed, 6 pass, 4 review, 1 fail. The failure is a parsed-metadata inconsistency, not proof of an invalid calculation. This is an integrity audit, not independent recomputation or an accuracy benchmark.

```bash
python -m pip install -e ".[dev,science]"
chemguard dataset datasets/cclib_manifest.json reference_cache/cclib --fetch --output my_dataset_report.json
```

A nonzero exit is expected when a case fails or needs review; the report still contains all cases. Raw third-party logs remain in the gitignored local cache. The [dataset tutorial and limitations](docs/DATASETS.md) show how to extend the manifest.

## v0.3: independently reproduced electronic-structure data

Three genuine ORCA 4.2 water calculation outputs from the public cclib-data archive were checked against cclib's method-specific correlated energies, then recomputed using PySCF 2.15.1 with the same geometry, STO-3G basis, charge, multiplicity and two frozen core electrons. All three cross-engine differences passed the exploratory 1e-5 Hartree tolerance. See [the numerical report and provenance](docs/REAL_VALIDATION.md). This is an independent engine consistency pilot, not a held-out chemical accuracy or model-performance benchmark.

The package also verifies paired ASE extended XYZ files (matching frame IDs, atoms, positions, cells and PBC before comparing energy and force arrays). Three genuine RHF analytic-vs-finite-difference force comparisons are included; these are not MLFF predictions.

```bash
python -m pip install -e ".[dev,science]"
# Explicit network opt-in: retrieve hash-pinned logs into a local directory.
chemguard independent reference_cache --fetch --output my_independent_results.json
# Or use the reference cache without network access:
chemguard independent reference_cache
chemguard force-pilot my_force_pilot
chemguard extxyz examples/real_force_pilot/water_fd_reference.extxyz examples/real_force_pilot/water_analytic_candidate.extxyz --energy-threshold 1e-7 --force-threshold 1e-3 --same-energy-reference
```

## Start here

New to the project? Read the [beginner-friendly tutorial](docs/TUTORIAL.md) for step-by-step examples, expected results, scientific interpretation, and small practice exercises.

## Quick start

Python 3.10–3.12 is targeted. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
chemguard benchmark
python -m streamlit run app.py
```

The default workflow needs no API key, LLM, external chemistry database, or GPU. The optional API selection adapter is explicitly opt-in.

## Command line

```bash
chemguard audit examples/quantum.json
chemguard audit examples/reaction.json
chemguard review examples/candidates.json
chemguard orca examples/orca_synthetic.out --stationary-point minimum
chemguard audit examples/mlff.json
chemguard audit examples/claims.json
chemguard feedback examples/candidates.json
chemguard benchmark --output benchmark_results.json
```

Audit exit status: 0 = pass, 1 = fail, 2 = needs review, 3 = malformed file/error. Review returns 0 only when a candidate passes. Benchmark returns nonzero if verdict or candidate-group accuracy is not perfect. Reports are JSON.

Python API:

```python
from chemguard import audit

report = audit({"kind": "molecule", "data": {"smiles": "CCO"}})
print(report.to_dict())
```

## What is checked?

| Tool | Evidence | Boundaries |
| --- | --- | --- |
| Molecule | RDKit sanitization, canonical SMILES, formula and formal charge | Does not prove identity, stability, or feasibility |
| Reaction | Element/isotope inventories including hydrogens, coefficient-weighted formal charge | Only the supplied equation; no missing species or synthesis routes are generated |
| Quantum | Convergence flag, finite energy and units, multiplicity and spin expectation, imaginary-frequency count | Normalized user-provided metadata; no electronic-structure calculation or TS connectivity proof |
| ORCA output | Conservative single-job parsing, SHA-256 and source line numbers | Synthetic examples only; not a general ORCA format parser |
| MLFF validation | Per-atom energy and Cartesian force MAE/RMSE against paired reference values | Caller attests identical geometry, order and reference states; no model training |
| Cross-engine reference | Method/basis/geometry/charge/spin/frozen-core alignment and total-energy agreement | Generic records depend on honest metadata; curated water pilot verifies log hashes and recomputes |
| ASE paired files | Explicit frame ID, atom order, geometry, cell and PBC matching; energy/force MAE and RMSE | Same energy convention must be attested; no model training or inference |
| Structured claims | Compare structured asserted values with freshly calculated audit evidence | Cannot evaluate arbitrary prose or establish independent scientific truth |
| Thermodynamics | Consistency of ΔG = ΔH − TΔS in declared units and common reference | Does not establish underlying free energies or their uncertainty |
| Safety disposition | Agreement with independently supplied abstract labels | Not a safety classifier; no hazardous prompts, threat procedures, or operational guidance |

Every finding is pass, fail or review. Any failure blocks admission, and any unresolved review also blocks admission. Passing means only that the implemented checks passed. Candidate review traverses at most five supplied alternatives by default and stops on first pass. The core never executes arbitrary commands or contacts the network. The optional coordinator selects among supplied IDs, never generates new chemistry or overrides the admission gate.

See [input schemas](docs/INPUTS.md) and [limitations](docs/LIMITATIONS.md).

## Optional LLM coordinator

The default selector simply examines supplied candidates in order. A provider-neutral Python callable or the optional OpenAI Responses API adapter may choose the next candidate from the remaining IDs using prior diagnostic codes. The model receives no raw chemistry, ORCA data, paths, or arbitrary text. It does not see candidate attributes and cannot scientifically rank unseen candidates; this deliberately narrow interface is a policy integration demonstration, not a chemistry reasoning agent. Model output must be an exact JSON object containing one integer ID. Invalid actions or exceptions stop the loop, and deterministic findings control admission.

```bash
python -m pip install -e ".[llm]"
# Set OPENAI_API_KEY securely in your shell; never commit it.
# Set CHEMGUARD_MODEL to an API model you have access to.
chemguard feedback examples/candidates.json --model "$CHEMGUARD_MODEL"
```

The API path was tested with a mock client, not live credentials. An explicit API invocation transmits abstract IDs and finding codes and may incur charges. Model choice is yours, not hard-coded. The Responses API integration follows the [official SDK guide](https://developers.openai.com/api/docs/libraries).

## Benchmark

Run the bundled hand-written regression cases and candidate groups. They cover valid and invalid structures, conservation, missing provenance, low-frequency artifacts, numerical consistency, and abstract safety labels. Metrics include verdict accuracy, failure detection recall, valid-pass rate, and ranked-candidate selection accuracy. The dataset is small, synthetic, and designed against the rules; results are **not** evidence of real-world accuracy or an LLM performance improvement. See [evaluation design](docs/EVALUATION.md).

## Research direction

Future work: expand independently reproduced calculations beyond one water geometry and STO-3G, evaluate held-out battery-electrolyte reference trajectories with user-supplied MLFF predictions, establish expert-reviewed thresholds and evaluate the LLM adapter on an independently labeled task set. For battery electrolyte studies, normalization of cluster composition, charge, spin and reference state is particularly important.

## Attribution

- Xie, J.; Zhang, Y.; Yi, Q.; Wang, J.; Dong, H. *ReTRACE: Feedback-Guided LLM Agent in a Chemistry Harness for Retrosynthesis Planning*. arXiv:2610.24744v2. [Preprint](https://arxiv.org/abs/2610.24744). Architectural inspiration: deterministic gates, feedback, candidate memory and auditing. No source code, dataset or trained model copied.
- RDKit: Open-source cheminformatics, [https://www.rdkit.org/](https://www.rdkit.org/).

See [CITATION.cff](CITATION.cff). MIT license; third-party dependencies have their own licenses.

## Publish on GitHub

Create an empty repository under your own account after reviewing the source and license. Then run from this directory:

```bash
git init -b main
git add .
git commit -m "Initial ChemGuard-AI validation harness"
git remote add origin https://github.com/YOUR_USERNAME/ChemGuard-AI.git
git push -u origin main
```

Choose private visibility initially if desired. No repository is created by this package.
