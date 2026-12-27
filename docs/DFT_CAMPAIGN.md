# v0.10: independent DFT campaign and cluster checklist

## Objective

Calibrate the numerical evidence pipeline with independent cross-engine energy and analytic-gradient comparisons on stable, benign molecular systems. This is separate from the curated retrosynthesis precedent gate: single-point molecular DFT does **not** validate a reaction, barrier, synthetic feasibility or experimental accuracy. No synthesis routes, transition-state searches or condition optimization are supplied.

## Calculation list (24 jobs)

| Molecule | Charge/multiplicity | Fixed geometries | PBE/def2-SVP | PBE/def2-TZVP |
|---|---|---|---:|---:|
| Water | 0/1 | base, xplus, zminus | 3 | 3 |
| Carbon dioxide | 0/1 | base, xplus, zminus | 3 | 3 |
| Ammonia | 0/1 | base, xplus, zminus | 3 | 3 |
| Methane | 0/1 | base, xplus, zminus | 3 | 3 |
| **Total** | | **12 fixed geometries** | **12** | **12** |

The base geometries are approximate illustrative structures, with two modest fixed perturbations (last atom +0.04 Å in x or -0.03 Å in z). These are not optimized or experimental geometries. Geometry digests pin atom order and coordinates. Perform one energy+gradient calculation per job, not a geometry optimization. The [manifest](../datasets/dft_campaign_manifest.json) enumerates every job and its expected input SHA-256.

## Cluster execution

```bash
chemguard dft-prepare dft_jobs
cd dft_jobs
# After loading your cluster's ORCA/MPI environment, use the actual absolute executable path:
export ORCA_BIN=/path/to/orca
"$ORCA_BIN" water-base-def2-svp.inp > water-base-def2-svp.out
```

Input settings: PBE, def2-SVP or def2-TZVP, TightSCF, DEFGRID3, NoRI, EnGrad, gas-phase neutral singlets, no dispersion. NoRI intentionally removes the density-fitting approximation for a more comparable cross-engine check on these small molecules. Four processes, 1000 MB maxcore per process; a starter reservation of at least 6 GB is reasonable, but customize by cluster policy and measured pilot runtime. Submit the smallest pilot first, check termination and gradient file, then the remainder. ORCA's driver should be invoked directly with its absolute path, not launched using mpirun. Scheduler account, partition, modules, CPU and walltime need local confirmation. The standalone cluster package includes an optional Slurm template and CSV checklist; it has not been executed on a cluster.

Retain all original .inp files, full .out files, corresponding .engrad files, and manifest. Return them for audit. Keep raw cluster files private absent explicit publication approval.

## Local reference and audit

```bash
chemguard dft-local --output my_pyscf_reference.json
chemguard dft-audit /path/to/completed_jobs datasets/dft_pyscf_results.json --output cluster_comparison.json
```

Fresh PySCF restricted Kohn–Sham PBE with unpruned level-5 quadrature, no density fitting, SCF tolerance 1e-11, all-electron spherical basis, gas phase, analytic gradient. ORCA and PySCF quadrature and SCF conventions can differ; cross-engine residuals should be interpreted in that light. All 24 fresh PySCF calculations converged; [recorded energies and gradients](../datasets/dft_pyscf_results.json) are available. The stored values are a numerical reference, not experimental ground truth. The audit uses the same fixed molecular campaign, checks the original input byte-for-byte, echoed keyword line, explicit SCF convergence and normal termination, one energy, ORCA program version, .engrad coordinates, atom order, energy consistency, and metadata compatibility. Hashes identify the input, output and engrad. It is a narrow format parser tested with synthetic ORCA-style files, not yet with a real cluster run of these exact inputs. Source hashes record identity, not authenticity; the user must confirm the run provenance.

Energy tolerance 1e-4 Hartree (~0.063 kcal/mol), maximum absolute Cartesian gradient difference 1e-4 Hartree/bohr (~0.00514 eV/Å). These exploratory bounds are predeclared, not guaranteed. The gradient is dE/dR, negative of force. Compare Cartesian axes without rotating; same coordinates and order required. Absent or malformed outputs are review; actual tolerance failures are retained. Audit CLI exit: 0 all pass, 1 numerical/metadata failure, 2 review only, 3 malformed input. No result is inferred for missing jobs.

## References

- [PySCF DFT documentation](https://pyscf.org/user/dft) and [API](https://pyscf.org/pyscf_api_docs/pyscf.dft.html).
- [ORCA 6.1 manual](https://www.faccts.de/docs/orca/6.1/manual/) (EnGrad single-point gradients, NoRI, integration grids).
- PBE: Perdew, Burke and Ernzerhof, Phys. Rev. Lett. 77, 3865 (1996), https://doi.org/10.1103/PhysRevLett.77.3865.
- def2 basis sets: Weigend and Ahlrichs, Phys. Chem. Chem. Phys. 7, 3297 (2005), https://doi.org/10.1039/B508541A.
