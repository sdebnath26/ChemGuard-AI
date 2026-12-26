# Real rMD17 benchmark (v0.6.0)

This release uses the public revised MD17 ethanol test split 01: 1,000 configurations, 9 atoms per configuration, 27,000 force components. The source NPZ contains the revised DFT energies/forces and the corresponding original MD17 values, with original indices. The source file was retrieved and verified by SHA-256. See the [manifest](../datasets/rmd17_ethanol_manifest.json) for the pinned URL, Git commit, blob SHA and digest. Raw external data is not redistributed.

## Reproduce the experiment

```bash
python -m pip install -e ".[science,dev]"
chemguard rmd17-benchmark reference_cache/rmd17/ethanol_test_01.npz --fetch --output my_rmd17_results.json
```

If the file is already present, omit --fetch. Fetch will not overwrite a file and only accepts the pinned digest. The command exits nonzero if the controlled regression challenge fails; original-vs-revised scientific discrepancies are recorded but do not make the challenge execution fail.

Energy/force units are converted from kcal/mol and kcal/mol/Å to eV and eV/Å. The source's paired original/revised values are assumed to correspond to the same ethanol geometry; there is no second coordinate array to verify that independently. Original energies are aligned to revised energies by subtracting the energy difference of the fixed first frame (original index 26369). We also report unaligned errors. This is a reference convention adjustment, not a fitted correction or held-out model evaluation. Energy error is per atom. Force error is per Cartesian component. Frame-level thresholds are 0.010 eV/atom and 0.050 eV/Å component MAE; these exploratory limits are not universal tolerances.

| Metric | MAE | RMSE |
|---|---:|---:|
| Raw total energy per atom (eV) | 0.577363 | 0.577384 |
| First-frame-aligned energy per atom (eV) | 0.004347 | 0.005371 |
| Force component (eV/Å) | 0.184272 | 0.244504 |

All 1,000 frame audits fail at least one tolerance; the force tolerance is exceeded on every frame. This demonstrates sensitivity to differences between reference calculations, not that either dataset is invalid. The reference report also includes maximum errors, 95th percentiles, and worst-force original indices.

## Controlled scientific-error challenges

Starting with each revised reference frame, supply either the exact same values or one deterministic defect. The existing MLFF audit checks these 4,000 examples.

| Case | Expected | Observed |
|---|---|---|
| Exact reference (1,000) | pass | 1,000 pass |
| Add 0.050 eV/atom to total energy (1,000) | fail | 1,000 fail |
| Add 0.200 eV/Å to each force component (1,000) | fail | 1,000 fail |
| Replace one force component with NaN (1,000) | fail | 1,000 fail |

Accuracy 100%; failure recall 100%; exact-reference false alarm rate 0%. These are deliberately obvious artificial defects, not independent data or real model predictions. No robustness, AI safety certification or training-set independence claim follows. Original and revised values are DFT calculations, not experimental data. The snapshots come from a trajectory and can be highly correlated. One molecule cannot establish broad chemical generalization.

## Use a real MLFF candidate

```bash
chemguard rmd17 reference_cache/rmd17/ethanol_test_01.npz reference.extxyz --count 1000
# Run your own model on identical coordinates, preserving explicit frame IDs.
chemguard extxyz reference.extxyz candidate.extxyz --energy-threshold 0.01 --force-threshold 0.05 --same-energy-reference
```

Only attest compatible energy references when justified. This release does not run or train an MLFF.

## QCArchive / QCSchema import

The new local converter accepts successful QCSchema v1 gradient AtomicResult JSON (single object, array or JSONL) with explicit method, basis, creator and version. It preserves charge, multiplicity, source record ID, source digest and index; position units are bohr to Å; total energy Hartree to eV; force is the negative gradient converted from Hartree/bohr to eV/Å. Ghost atoms, incompatible electron counts, missing metadata and invalid arrays are rejected.

```bash
chemguard qcschema exported_gradient_records.json reference.extxyz
```

For a local or reachable QCArchive server, QCPortal's SinglepointRecord.to_qcschema_result() can supply records; preserve the server URL and original integer record IDs separately in your own provenance manifest. Only gradient records with a named basis and total energy are accepted. The converter is not a general QCSchema schema validator, and it does not establish compatibility between different electronic-structure specifications. Confirm each record and reference convention before evaluating predictions. Live retrieval from the public QCArchive server was attempted but connection was refused in the execution environment. The converter was tested against synthetic fixtures and a fresh PySCF water gradient, **not downloaded QCArchive records**.

## Sources

- Christensen and von Lilienfeld, *On the role of gradients for machine learning of molecular energies and forces*, Machine Learning: Science and Technology 1, 045018 (2020), https://doi.org/10.1088/2632-2153/abba6f.
- [rMD17 NPZ distribution](https://github.com/andersx/rmd17-npz).
- [MolSSI QCSchema specification](https://github.com/MolSSI/QCSchema/blob/master/docs/source/spec_components.rst).
- [QCArchive singlepoint records](https://docs.qcarchive.molssi.org/user_guide/qcportal_reference/records/singlepoint.html).
