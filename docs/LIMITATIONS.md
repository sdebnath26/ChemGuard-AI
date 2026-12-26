# Scope and responsible use

This is a research prototype, not a laboratory decision system or model security boundary. RDKit valid SMILES and balanced equations do not imply chemically plausible reactions. Formal atom and charge balances do not establish mechanism, selectivity, kinetics, safety, stereochemical correctness or conditions. Quantum inputs are self-reported normalized metadata, not independently parsed provenance. Spin and frequency heuristics need method-specific evaluation; a single imaginary mode cannot prove a transition state connects the intended endpoints. The thermodynamic identity can hold for incorrect energies.

The safety module merely scores supplied dispositions against supplied labels; it is not a classifier, jailbreak detector or CBRN benchmark. It includes no harmful examples or procedural content. Do not treat passing its fixtures as deployment authorization. Restrict untrusted input, use independent expert assessment and put a separately validated policy layer in front of any external LLM. The UI is intended for local use, not public multi-tenant hosting. No generated replacement chemistry is proposed.

Metrics on the synthetic fixtures provide regression coverage only. No comparison to ReTRACE or an LLM is claimed. No affiliation with the ReTRACE authors, Columbia, or any other organization is asserted.


## v0.2 additions

The ORCA parser supports a narrow, single-job marker format. It intentionally does not admit repeated optimization-step metadata; synthetic fixtures are not proof of real-output compatibility. Hashes and line numbers establish traceability to provided text, not authenticity of that text. MLFF metrics depend on caller-attested atom alignment and common energy reference; input does not contain coordinates from which to verify alignment, and no train/test leakage or out-of-domain behavior is measured. Claims checks only compare explicit structured assertions against computed scalar evidence. They cannot identify arbitrary textual hallucinations or verify external citations.

The optional OpenAI adapter uses an explicit caller-selected model, sends sanitized IDs and diagnostic codes, and has no chemistry generation capabilities. Remote provider infrastructure is outside this project's trust boundary. Adapters are trusted application code; the harness is not a sandbox for executing an untrusted Python callback. The current model lacks enough information to rank unseen candidates scientifically. The benchmark compares policies on five intentionally constructed groups, not actual LLMs or independently annotated results.

## v0.3 real-data pilot
Three independently recomputed energies correspond to one water geometry and one minimal basis; they are not three independent molecular systems. Agreement of different electronic-structure programs at the same level of theory does not establish accuracy versus experiment. The general reference checker compares attestations, not arbitrary external data authenticity; the curated pilot checks source hashes and recalculates. The force pilot verifies same-engine analytic/finite-difference consistency and does not evaluate any learned potential. ASE paired inputs must have a shared energy zero/protocol; atomic ordering and frame IDs are checked, but the tool does not detect training-set overlap or reference provenance beyond hashes and caller declarations. Unknown model or research output should be provided locally and must not be uploaded publicly without authorization.


## v0.4 dataset integrity
The public cclib subset is a curated regression collection, not held-out evidence of scientific accuracy. cclib's reported successful termination is not an independent convergence check; missing metadata and uncertain stationary-point labels require review. Energy arrays are separate and not interchangeable; gradient units/sign are unresolved. Charge-multiplicity parity assumes ordinary all-electron counting, requiring expert inspection for effective-core, unusual spin or parser representations. No new independent engine recomputations were performed. The raw cclib logs are intentionally not redistributed.
