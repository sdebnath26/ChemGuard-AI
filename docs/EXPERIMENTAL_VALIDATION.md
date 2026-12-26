# Independent experimental geometry validation (v0.5)

The external reference is experimental spectroscopy, rather than another run of the same computational method. The curated NIST CCCBDB manifest records four gas-phase neutral singlet diatomics, the reported equilibrium distance, individual source URL and displayed precision. These public factual values are not calculated by ChemGuard. The manifest SHA-256 binds the report to the reference snapshot.

## Reproduce

```bash
python -m pip install -e ".[science,dev]"
chemguard experiment datasets/nist_diatomic_manifest.json --output my_experiment.json
```

This executes eight independent PySCF electronic-energy minimizations: all-electron RHF and MP2/cc-pVDZ, with fixed search brackets and local slope/curvature checks. The recorded report contains actual energies, distances, engine version, signed and absolute errors, method summaries and structured findings. No fitting was performed. An exit code of 1 means at least one tolerance failure (expected here), 2 means unresolved cases only, 3 means invalid input. A calculation failure is review, not a fabricated prediction.

| Molecule | NIST re (Å) | RHF (Å) | MP2 (Å) |
|---|---:|---:|---:|
| H2 | 0.741 | 0.74795 | 0.75436 |
| N2 | 1.098 | 1.07730 | 1.12930 |
| LiH | 1.595 | 1.61902 | 1.61195 |
| Li2 | 2.673 | 2.80818 | 2.77162 |

Exploratory absolute tolerance: 0.020 Å, fixed before the calculations. Three comparisons pass and five fail; RHF MAE 0.04671 Å, MP2 MAE 0.04006 Å. These errors are informative: a numerically converged electronic minimum need not match experiment. The reference precision is not an experimental uncertainty estimate, and this tolerance is not a universal accuracy target. Small basis sets, electron correlation, and the distinction between electronic and spectroscopic equilibrium geometries matter. Four species cannot establish general accuracy, model safety, or training-set independence.

## Local revised MD17 adapter (experimental integration)

The official [rMD17 NPZ distribution](https://github.com/andersx/rmd17-npz) contains DFT molecular dynamics snapshots, energies and forces. Obtain data separately subject to the source terms. Only canonical keys nuclear_charges, coords, energies and forces are used; legacy values are ignored. Convert a selected subset to ASE extended XYZ:

```bash
chemguard rmd17 /path/to/rmd17_ethanol.npz reference.extxyz --start 0 --stride 10 --count 100
```

Coordinates are in Å; energy and forces convert from kcal/mol and kcal/mol/Å to eV and eV/Å. Archive digest and original array index provide frame identity. Supply matching candidate frames to the existing extxyz auditor, with a justified common energy reference and thresholds. Conversion does not calculate candidate predictions. The adapter has been tested with synthetic shape/unit fixtures, not a downloaded rMD17 archive. No raw rMD17 files are bundled. Verify source checksums and licensing independently; the digest records local identity rather than certifying origin.

## References

- NIST Computational Chemistry Comparison and Benchmark Database, individual experimental geometry pages: [H2](https://cccbdb.nist.gov/expgeom2x.asp?casno=1333740), [N2](https://cccbdb.nist.gov/expgeom2x.asp?casno=7727379), [LiH](https://cccbdb.nist.gov/expgeom2x.asp?casno=7580678), [Li2](https://cccbdb.nist.gov/expgeom2x.asp?casno=14452596).
- Christensen and von Lilienfeld, revised MD17 dataset, [NPZ repository](https://github.com/andersx/rmd17-npz).
- PySCF: https://pyscf.org/; ASE: https://wiki.fysik.dtu.dk/ase/.
