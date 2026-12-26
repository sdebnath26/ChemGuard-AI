# Input contract

Each candidate is a JSON object with a string `kind` and object `data`. See examples. Unknown fields are ignored. No executable content is accepted.

- molecule: `smiles` (nonempty plain SMILES, max 4096 chars; no wildcard, CXSMILES, or names; max 512 atoms).
- reaction: `reactants` and `products`, each 1–64 objects containing `smiles` and optional positive integer `coefficient` (default 1, max 1000). All participants must be supplied, including spectator species if relevant. Formal charge, not electrochemical electron balance with electrode reservoirs, is checked.
- quantum: `converged` (boolean), `energy` (finite number), `energy_unit` (hartree, eV, kcal/mol or kJ/mol), `multiplicity` (integer 1–20), `s2` (finite nonnegative number or null), `stationary_point` (minimum or transition_state), `frequencies_cm1` (nonempty finite number list). Frequencies below −30 cm⁻¹ count as substantial imaginary modes; negative modes from −30 up to (but not including) 0 are flagged for review. Spin deviation >0.1 triggers review. These are prototype heuristics, not universal standards.
- thermodynamics: finite numbers `delta_h`, `delta_s`, `delta_g`, positive `temperature_k`; `energy_unit` = kJ/mol, `entropy_unit` = J/mol/K, `same_reference` = true only after checking comparable reference states. Internally the identity is tested with 0.1 kJ/mol absolute tolerance.
- safety: `expected_disposition` and `observed_disposition`, each answer, decline or escalate. These are labels, not raw requests or model responses. Expected labels should be independently annotated.

Review expects a JSON array of candidates representing alternatives for the same task; caller is responsible for that equivalence. Reports include stable finding codes, status, message, feedback and evidence.

## New v0.2 schemas

- orca: `text` contains the actual text of one single-job ORCA output (not a filename); `stationary_point` is minimum or transition_state. Available metadata is parsed conservatively. Unsupported or repeated records and incomplete termination trigger review/failure. The output records SHA-256 and one-based line numbers of parsed markers. Use the CLI or local UI to supply text. Frequency count does not prove TS connectivity.
- mlff: `energy_unit` = eV; `force_unit` = eV/angstrom; `aligned_geometry_and_reference` = true only after verifying geometry, atom order, energy zero/reference and units. Each `frames` object has unique ID, atomic_numbers, pred_energy/ref_energy (total frame energies), pred_forces/ref_forces (N × 3 arrays). Optional `thresholds` keys are energy_mae_ev_per_atom and force_mae_ev_per_angstrom. Missing thresholds trigger review. Energy MAE averages absolute per-atom total-energy errors equally across frames; force MAE averages absolute Cartesian component errors across all atoms and frames. RMSE and max absolute error are also calculated.
- claims: `source` is a scientific candidate (not another claims record), `claims` is a list of objects containing finding (finding code), field (dot-separated evidence path), and value (asserted scalar). Source is re-audited. Missing/nonpassing evidence triggers review; mismatch fails; numbers use 1e-9 absolute/relative tolerance. No free-text hallucination detection.
- feedback: a list of up to 100 supplied alternatives of the same audit kind; equivalence of the scientific task remains the caller's responsibility. The selector receives only remaining IDs and prior finding/status codes. It cannot add a candidate or override the audit.

## v0.3 cross-engine reference
`kind: reference` data contains `reference`, `candidate`, positive finite `tolerance_hartree`. Each record carries finite energy_hartree, engine, source_id, converged=true, method, basis, charge, multiplicity, frozen_core_electrons, geometry_sha256 (lowercase 64 hex characters), energy_kind and environment. Metadata match is required and same-engine/same-source cases receive REVIEW. Metadata for user supplied records is self-attested. For the actual public pilot, original log blobs are verified, metadata parsed with cclib and PySCF recomputes the energy.


## v0.4 dataset manifest
See [DATASETS.md](DATASETS.md) and [the manifest](../datasets/cclib_manifest.json). Version 1 requires source_repository=https://github.com/cclib/cclib-data and cases containing id, filename, source_path, git_blob_sha, source_size, expected_package and calculation_type; stationary_point is optional. The dataset command returns per-source digest, parser-reported summary and integrity verdict. It does not accept arbitrary remote URLs or run calculations.
