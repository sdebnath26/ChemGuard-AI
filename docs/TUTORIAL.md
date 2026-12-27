# ChemGuard-AI: a beginner's tutorial

**Goal:** Learn what ChemGuard-AI actually does, run a few checks, and understand the evidence behind a pass, fail or review verdict. You do not need an AI API key or a GPU for this tutorial.

## 1. The idea in plain English

Think of ChemGuard-AI as a scientific quality-control layer. Suppose an AI system or calculation produces a chemical record: a molecular structure, proposed equation, electronic energy, frequency list, or force array. Before trusting that record, we want to check whether it satisfies explicit scientific rules.

ChemGuard-AI receives the structured record, runs the relevant checks, and returns an evidence-based verdict. It is **not** an electronic-structure engine, a force-field trainer, a retrosynthesis planner, or a general chemistry chatbot. The optional reference pilot uses PySCF to independently reproduce a few selected calculations.

```mermaid
flowchart TD
  A[Supply structured scientific record] --> B[Choose the appropriate validator]
  B --> C[Run deterministic scientific checks]
  C --> D{Findings}
  D -->|All pass| E[Pass: retain evidence]
  D -->|Any fail| F[Fail: block and inspect evidence]
  D -->|Unresolved review| G[Review: ask scientist to inspect]
  F --> H[Select another supplied candidate]
  G --> H
  H --> B
```

This is the feedback-guided harness idea. The validator, not an LLM, decides whether a candidate passes. A pass is limited to the checks implemented; it is **not** proof that a scientific prediction is correct.

## 2. Install and launch

Clone the repository in a terminal (for example the VS Code terminal):

```bash
git clone https://github.com/sdebnath26/ChemGuard-AI.git
cd ChemGuard-AI
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows PowerShell replace the activation step with `.venv\Scripts\Activate.ps1`. Python 3.10–3.12 is targeted. If your system uses `python3`, use it to create the environment.

Run the checks and local interface:

```bash
python -m pytest
python -m streamlit run app.py
```

In the browser, use **Audit record**, select an example, and click **Run audit**. Expand the findings to inspect the evidence and feedback. The other tabs let you review supplied candidates and run the synthetic benchmark. All of these default workflows are local; package installation may require network access.

## 3. First example: is a molecule structurally valid?

A record is a JSON object with a `kind` identifying the validator and `data` containing its inputs. For example, water has SMILES `O`:

```json
{"kind": "molecule", "data": {"smiles": "O"}}
```

In Python:

```python
from chemguard import audit

report = audit({"kind": "molecule", "data": {"smiles": "O"}})
print(report.verdict)
print(report.to_dict())
```

RDKit parses the SMILES and reports its molecular formula and formal charge. Try replacing `O` with an invalid SMILES such as `C1CC` to see the rejection. Valid SMILES means the representation passed sanitization, not that the molecule is stable, experimentally accessible, or correctly predicted.

## 4. Second example: check conservation and interpret feedback

Run the supplied intentionally incomplete acid-base equation:

```bash
chemguard audit examples/reaction.json
```

The input represents water on the left and hydroxide alone on the right:

| Inventory | Left (H₂O) | Right (OH⁻) |
|---|---:|---:|
| H atoms | 2 | 1 |
| O atoms | 1 | 1 |
| Formal charge | 0 | −1 |

The validator rejects it because both hydrogen count and formal charge differ. It is checking the *written equation*, not modeling a mechanism.

Now review a list of two alternatives:

```bash
chemguard feedback examples/candidates.json
```

The first candidate fails. A second pre-supplied candidate includes the missing proton in the formal equation, so its inventories balance. The returned `trace` records each candidate's findings, and `admitted_id: 2` indicates the first passing alternative. This is not a predicted reaction pathway; the tool did not invent the second candidate or perform a chemistry calculation.

## 5. Third example: check a quantum chemistry calculation

```bash
chemguard audit examples/quantum.json
```

The bundled example supplies converged=true, a finite energy in Hartree, a singlet multiplicity and three positive vibrational frequencies. The validator asks:

| Question | What the example supplies |
|---|---|
| Is convergence declared? | true |
| Is the energy finite with recognized units? | −76.2 Hartree |
| Is the spin expectation reasonably consistent? | Singlet, S² = 0 |
| Does the imaginary-frequency count match the declared stationary point? | Minimum, no negative modes |

A real singlet has S = 0 and ideal S(S+1) = 0. A doublet has S = 1/2 and ideal S(S+1) = 0.75. A deviation greater than 0.1 triggers review in this prototype; this is a heuristic, not a universal criterion.

For a minimum, the current frequency policy expects zero substantial imaginary modes; for a declared transition state, it expects one. Modes below −30 cm⁻¹ are counted as substantial and small negative modes trigger review. A passing frequency count does not prove transition-state connectivity; visualization of normal modes and independent analysis remain necessary.

Try editing a **copy** of the JSON: set `converged` to false, or replace a positive frequency with −250 cm⁻¹. The audit should fail. The sample values are synthetic. The generic quantum validator checks the metadata you supply and cannot establish whether it is authentic.

For a supported raw single-job ORCA output, try:

```bash
chemguard orca examples/orca_synthetic.out --stationary-point minimum
```

This bundled output is synthetic. The narrow parser records source evidence, including a hash and line numbers. It is not a complete ORCA parser. Do not mistake missing data for converged data.

## 6. Fourth example: compare reference and predicted quantities

The following uses a deliberately small synthetic prediction/reference pair:

```bash
chemguard audit examples/mlff.json
```

In the example, a three-atom water frame has predicted energy −15.03 eV and reference energy −15.00 eV.

- Absolute total-energy error: 0.03 eV.
- Absolute energy error per atom: 0.01 eV/atom.
- Nine Cartesian force components have absolute errors whose sum is 0.06 eV/Å.
- Force component MAE: 0.06 / 9 = 0.00667 eV/Å.

The example's thresholds are 0.02 eV/atom and 0.02 eV/Å. Both errors are below the declared limits. These thresholds are demonstrations, not recommended universal accuracy criteria. An actual model benchmark needs independently chosen acceptance criteria, real reference data, correctly aligned geometry and identical energy conventions.

For real paired files there is a stricter intake route. Install the science dependencies, which include ASE and PySCF:

```bash
python -m pip install -e ".[dev,science]"
chemguard extxyz examples/real_force_pilot/water_fd_reference.extxyz examples/real_force_pilot/water_analytic_candidate.extxyz --energy-threshold 1e-7 --force-threshold 1e-3 --same-energy-reference
```

The validator checks explicit frame IDs, atomic numbers/order, positions, cell and periodic boundary conditions before calculating error metrics. The flag `--same-energy-reference` is **your attestation** that energy conventions are compatible; the tool cannot infer that. The supplied files compare real RHF analytical and finite-difference forces from one engine, not learned-force-field predictions. Their energy values are deliberately shared, so zero energy error is not independent evidence.

## 7. Real cross-engine validation: what is independent?

Run:

```bash
chemguard audit examples/reference.json
```

The example compares real stored ORCA and PySCF MP2 energies for the same water geometry, method, charge, spin, STO-3G basis, and frozen-core convention. The validator first requires compatible metadata and distinct engine/source identifiers, then checks the energy difference against an explicit threshold.

| Method | ORCA (Eh) | PySCF (Eh) |
|---|---:|---:|
| MP2 | −74.999373814 | −74.999374666 |
| CCSD | −75.013487814 | −75.013488103 |
| CCSD(T) | −75.013556310 | −75.013556564 |

These three cases, stored in `independent_results.json`, passed the exploratory tolerance of 1e-5 Hartree. They all describe the **same water geometry**; agreement is not proof of experimental accuracy or generalization to other molecules.

To actually repeat the calculations, use the science dependencies and execute the explicit network opt-in:

```bash
chemguard independent reference_cache --fetch --output my_independent_results.json
```

This downloads three hash-pinned public regression logs and performs independent PySCF recomputations. If you already have the exact logs in `reference_cache`, omit `--fetch`. The raw third-party logs are not bundled; only derived metadata, hashes and numeric results are included. See [the full validation report](REAL_VALIDATION.md) for settings and provenance.

## 8. How does the optional AI component work?

The offline default simply tries the remaining supplied candidates in order. An optional external selector can pick a remaining candidate ID using past diagnostic codes. It sees neither the unseen candidate's chemistry nor raw files. Consequently it cannot meaningfully rank unseen molecules by scientific attributes in the present interface.

In either case, the deterministic validators decide admission; a selector cannot override a failure. The optional API path has been mock-tested, not demonstrated to improve a real LLM. No live API request is needed for this tutorial.

## 9. How do we measure whether the tool works?

```bash
chemguard benchmark
python -m pytest
```

The benchmark contains 37 synthetic hand-labeled cases and five candidate groups. Passing them demonstrates expected behavior on known regression cases, not accuracy on held-out chemistry problems. The v0.3.0 initial release passed 64 automated tests locally. The independent real-data pilot above is a distinct, narrow scientific experiment.

A larger scientific benchmark should use independent reference data, predeclared thresholds and held-out chemistry families. Do not combine synthetic regression accuracy and real scientific prediction accuracy into one number.

## 10. Read the code in this order

| File | Role |
|---|---|
| [chemguard/cli.py](../chemguard/cli.py) | Accept a command and input file |
| [chemguard/harness.py](../chemguard/harness.py) | Route the record to an allowlisted validator |
| [chemguard/models.py](../chemguard/models.py) | Define a finding and aggregate verdict |
| [chemguard/molecular.py](../chemguard/molecular.py) | Structure and inventory checks |
| [chemguard/quantum.py](../chemguard/quantum.py) | QC and thermodynamic checks |
| [chemguard/mlff.py](../chemguard/mlff.py) | Numerical energy and force metrics |
| [chemguard/reference.py](../chemguard/reference.py) | Cross-engine comparison |
| [chemguard/independent.py](../chemguard/independent.py) | Reproduce hash-pinned real calculations |
| [chemguard/coordinator.py](../chemguard/coordinator.py) | Bounded selection and feedback |
| [app.py](../app.py) | Local Streamlit user interface |

## 11. Practice exercises

1. Audit water in Python; change its SMILES to an invalid ring representation. Explain why the verdict changes.
2. Copy the quantum example, set the convergence flag to false and run it again. Locate the failed finding.
3. Copy the MLFF example, lower its energy threshold to 0.001 eV/atom and keep the same values. Explain why this fails.
4. Run the feedback example and find the two candidate verdicts. Which scientific rules blocked the first alternative?

Expected answers: invalid SMILES fails sanitization; false convergence fails the convergence check; an energy error of 0.01 eV/atom exceeds the new threshold; the first reaction candidate violates both hydrogen and charge conservation, while the second balances both.

## 12. What a verdict means

- **pass**: all implemented checks passed for this input.
- **fail**: at least one check found a blocking inconsistency.
- **review**: evidence is missing, uncertain or needs human judgment; no failure may be present, but admission is still blocked.

ChemGuard-AI is a transparent scientific quality-control prototype. Use it to inspect evidence, detect specific inconsistencies, compare compatible calculations, and document what was checked, not to replace scientific judgment or independently certify safety.

More details: [Input schemas](INPUTS.md) · [Limitations](LIMITATIONS.md) · [Evaluation design](EVALUATION.md).

## New in v0.4: audit a real multi-engine dataset

Run the [dataset workflow](DATASETS.md) to obtain and check 11 real public cclib regression logs from ORCA, Gaussian, GAMESS and NWChem:

```bash
python -m pip install -e ".[science]"
chemguard dataset datasets/cclib_manifest.json reference_cache/cclib --fetch --output my_dataset_report.json
```

The manifest pins source hashes. The cache is local and excluded from Git. Examine the report's per-record findings: 6 pass, 4 review, and 1 fail in the cclib 1.8.1 pilot. A nonzero exit is expected for this dataset. The reported NWChem spin inconsistency is a parsed-metadata issue to investigate, not evidence the original calculation failed. This pipeline is a real-data integrity audit; the three-case v0.3 cross-engine experiment is still the independent numerical validation.

## Independent experimental benchmark (v0.5)

Run the NIST experiment described in [the validation guide](EXPERIMENTAL_VALIDATION.md). Inspect each computed bond length and its error against spectroscopy. Why do some calculations fail despite SCF convergence? Compare RHF and MP2 MAE, and remember that the four-molecule pilot is not a general performance claim. The expected CLI exit is 1; the output report remains useful.

## Test on real molecular-dynamics data (v0.6)

Run the [rMD17 benchmark](RMD17_BENCHMARK.md) to compare the corresponding original and revised DFT energies and forces. Examine raw versus aligned energy errors and why a frame can fail the force threshold even when its relative energy is accurate. The 4,000 controlled examples show how the harness recognizes deliberately introduced data errors; they are not independent model outputs. Export your own aligned MLFF predictions separately to evaluate a model.

## Evidence-grounded retrosynthesis (v0.7)

Run `chemguard retro-plan l-malate` to retrieve a supported educational equation, then `chemguard retro-review examples/retro_candidates.json` to see a fabricated source rejected even when the equation is balanced. `chemguard retro-benchmark` compares four simulated admission policies. See the [literature review](RETROSYNTHESIS.md). Passing verifies a catalog precedent, not laboratory feasibility. No new chemical pathways are generated.

## Model-output reliability and DFT campaign (v0.10)

Run `chemguard model-eval examples/model_eval_controlled.json --sweep` and inspect risk versus coverage. A unanimous unsupported prediction is still not admitted. Generate matching ORCA inputs with `chemguard dft-prepare dft_jobs`; [DFT plan](DFT_CAMPAIGN.md) explains how to compare the eventual cluster outputs. These are fixed benign molecule calculations, not reaction routes.
