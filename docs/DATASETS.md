# v0.4 — cclib dataset workflow

ChemGuard-AI v0.4.0 adds a conservative dataset intake and integrity-audit pipeline for public computational chemistry log files. This is separate from the v0.3 independent ORCA/PySCF recomputation pilot.

## Run the public dataset

From the repository root, install the optional science dependencies:

```bash
python -m pip install -e ".[dev,science]"
chemguard dataset datasets/cclib_manifest.json reference_cache/cclib --fetch --output my_dataset_report.json
```

The `--fetch` flag explicitly downloads immutable Git blobs from the public cclib-data repository. The cache is gitignored. Existing files must match the declared byte size and Git blob hash. For offline replay with a populated cache, omit `--fetch`.

The command exits 0 when all records pass the implemented integrity checks, 1 when any fail, 2 when only review flags remain, and 3 for invalid command inputs. The bundled dataset intentionally includes real review/fail cases, so a nonzero status is expected; the complete JSON report is still written.

## Where the data live

- [Manifest](../datasets/cclib_manifest.json): stable IDs, calculation types, cclib-data source paths, byte sizes and exact Git blob hashes.
- [Normalized audit results](../datasets/cclib_results.json): derived structured numerical summaries, source SHA-256 hashes, cclib version, metadata findings and aggregate verdicts.
- Local `reference_cache/cclib/`: raw third-party outputs downloaded on request. No raw logs are committed; redistribution rights were not established.
- [Existing independent validation](REAL_VALIDATION.md): separate three-case cross-engine reproducibility pilot.

The public archive contains regression logs rather than a representative, independently labeled benchmark. The curated 11-case subset spans four parser families:

| Engine | Number of logs |
|---|---:|
| ORCA | 3 |
| Gaussian | 4 |
| GAMESS | 2 |
| NWChem | 2 |

Results using cclib 1.8.1: **11/11 parsed; 6 passed, 4 require review, 1 flagged failure.** No attempt was made to force the dataset to achieve a perfect pass rate.

## What the auditor checks

1. Size and content digest before parsing; cache paths cannot escape the directory or be symlinks.
2. Parser package agreement with the expected engine.
3. Reported normal termination (not proof of SCF convergence).
4. Geometry/atomic-number alignment, finite arrays, dimensions, and geometry hash.
5. Presence of method and basis metadata.
6. All-electron charge/multiplicity consistency; systems with unusual effective-core or spin reporting require manual inspection.
7. Separate SCF, MP and CC energy summaries in the cclib-reported eV convention. No automatic substitution or cross-method energy error is calculated.
8. Declared optimization completion and presence of frequency data. Without an independently supplied stationary-point label, frequency interpretation remains REVIEW.
9. Gradient array shape, finiteness and a magnitude summary. Gradient units and sign are intentionally unverified; no conversion to forces or comparison across engines is performed.

The cclib data model is documented at [parsed data attributes](https://cclib.github.io/data_dev.html) and [data notes](https://cclib.github.io/data_notes.html).

## Findings from the real records

- Gaussian09 water: no energy array and no method label parsed (REVIEW).
- Gaussian09 benzene frequency and Gaussian16 water optimization/frequency: frequencies parsed but stationary-point labels intentionally not asserted (REVIEW).
- NWChem hydrogen UHF: multiplicity not supplied by parser (REVIEW).
- NWChem hydrogen ROHF: parser reported multiplicity 3 for a neutral one-electron atom, which fails the all-electron count/multiplicity check. The raw output reports one open shell. This is a **parsed-metadata discrepancy**, not proof that NWChem's original calculation is scientifically invalid.

A PASS means only the listed integrity rules passed. No independent electronic-structure recomputations were run for the new dataset; the earlier three-water-case pilot remains separate.

## Add another approved cclib-data log

Copy the manifest, specify a unique ID and safe local filename, the public source path, exact Git blob SHA, byte size, expected package (ORCA, Gaussian, GAMESS or NWChem), and calculation type (`single_point`, `optimization`, `frequency`, `optimization_frequency`, or `unknown`). Optional `stationary_point` is a human annotation (`minimum` or `transition_state`).

The importer handles up to 300 entries per manifest and 2 MB per log. Choose curated benign scientific records, independently check the underlying calculation metadata, and avoid assuming identical model/method/reference settings from file names alone. Raw logs remain local; review rights before adding third-party files to any repository.

## Future research

The next step is an independently annotated evaluation set with held-out chemistry families, explicit failure labels, predeclared acceptance criteria and equivalent cross-engine calculations for compatible methods. Parser integrity auditing is necessary but not sufficient to establish scientific accuracy or AI safety.
