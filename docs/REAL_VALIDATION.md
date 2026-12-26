# v0.3 validation on real computational chemistry data

## Experiment 1 — Independent electronic-structure implementations

Source: [cclib/cclib-data](https://github.com/cclib/cclib-data), ORCA/ORCA4.2 public regression calculations water_mp2.out, water_ccsd.out, water_ccsd_t.out. Each source is pinned by Git blob SHA-1 and additionally hashed with SHA-256. Raw archive outputs are not redistributed because the repository's license metadata did not identify an explicit license. The numeric results and geometry metadata extracted from the original outputs are in independent_results.json. The optional fetch command downloads the exact blob by hash; offline reruns accept a local directory containing those exact output files.

- Geometry: one neutral water molecule (3 atoms, 10 electrons), identical coordinates in all three jobs.
- Charge: 0; multiplicity: 1; gas phase; STO-3G; two frozen core electrons (one occupied orbital in PySCF).
- Reference: ORCA 4.2.0 printed FINAL SINGLE POINT ENERGY, cross-checked against cclib 1.8.1 method-specific MP2 or CC energy using cclib's unit conversion. The SCF energy is not substituted for the correlated total.
- Candidate: PySCF 2.15.1 RHF convergence 1e-12 Eh, frozen-core MP2 or CCSD (CCSD amplitude tolerance 1e-9 and energy tolerance 1e-11), with perturbative triples for CCSD(T). Same atom ordering and six-decimal Angstrom coordinates. No solvent, ZPE, dispersion correction or thermal correction.
- Compared quantity: total electronic energy including nuclear repulsion, in Hartree.
- Exploratory numerical agreement threshold: 1e-5 Eh (about 0.006275 kcal/mol). It is not a universal chemistry tolerance, not preregistered, and not a thermochemical accuracy target.

| Method | ORCA (Eh) | PySCF (Eh) | Absolute difference (kcal/mol) |
|---|---:|---:|---:|
| MP2 | -74.999373813841 | -74.999374666102 | 0.000534802 |
| CCSD | -75.013487813642 | -75.013488102614 | 0.000181333 |
| CCSD(T) | -75.013556309605 | -75.013556564184 | 0.000159751 |

The correlated energies agree within the pilot threshold. This validates cross-engine numerical agreement for one geometry and three methods only. It does not establish accuracy relative to experiment, completeness of the basis, broad chemistry coverage, or robustness of arbitrary ORCA logs.

## Experiment 2 — Actual computed force arrays

The included water_fd_reference.extxyz and water_analytic_candidate.extxyz are original generated computations. Three fixed water geometries were calculated at RHF/STO-3G with PySCF. A central finite difference of total energies with 0.001 Å coordinate displacement provides a numerical force reference. Analytic force = negative nuclear gradient, converted to eV/Å. The same base energies are written to both files, so zero energy MAE is by construction and is not an independent energy comparison. This is a same-engine algorithmic consistency test, not an MLFF benchmark.

- Force component MAE: 7.32852e-6 eV/Å.
- Force component RMSE: 1.27868e-5 eV/Å.
- Maximum component error: 2.999e-5 eV/Å.
- 27 Cartesian force components across 3 frames. Extended XYZ storage rounds coordinates and forces; metrics are from re-reading the delivered files.

## Using arbitrary paired model and reference files

Export both predictions and reference calculations in ASE extended XYZ format, with identical atom order, explicit matching unique string frame_id, coordinates, cell/PBC, total energy (eV) and forces (eV/Å). ChemGuard compares ordered frames, never auto-reorders atoms or matches structures by approximate similarity. It does not rescale inconsistent model energy zeros; the user must establish they are commensurate before using --same-energy-reference. Energy MAE is the macro-average of absolute total-energy errors divided by atom count per frame; force MAE is the micro-average of absolute Cartesian component errors. The validator does not execute a model.

## Controlled fault injection

Unit tests use copies of the genuine reference result records. Deliberately wrong method, basis, charge, multiplicity, frozen-core count, geometry, energy definition, environment, and a 0.001 Eh energy perturbation must fail. Duplicate engine identity triggers review. A displaced coordinate in a real force file is rejected. These are labeled negative controls, not independently observed calculation failures.

## Reproducibility

Install the science extra. Run the CLI commands in the README. The result JSON includes engine versions, method and basis, geometry SHA-256, source blob IDs, raw-file SHA-256, parsed values, recomputed values and findings. Use a new output path for independent reruns. No live LLM API is needed.

## Research benchmark still needed

Use several chemistry families and multiple conformations per system, separate calibration and evaluation by composition/trajectory (not random neighboring frames), use external reference energies and forces with documented methods and independent expert labels. For battery systems, begin with approved nonreactive solvent/ion solvation clusters and reference calculations, then examine transferability to the intended domain with appropriate scientific oversight. Compare prediction errors and uncertainty against a prespecified application threshold. Do not make accuracy or safety claims based on this narrow pilot.
