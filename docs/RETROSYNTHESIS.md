# Evidence-grounded retrosynthesis and hallucination mitigation (v0.7.0)

## Literature review and design decision

No single published method guarantees hallucination-free output. Reported performance is task- and model-dependent. Our original hybrid is a conservative, offline verification pipeline, not a reproduction of one of the cited algorithms.

| Research | Main idea | Relevance and limitation |
|---|---|---|
| Dhuliawala et al., Chain-of-Verification (ACL 2024), [DOI](https://doi.org/10.18653/v1/2024.findings-acl.212) | Independently verify claims before revising a draft | Inspires decomposition and independent checks. Model-only self-checks can share errors. |
| Asai et al., Self-RAG (ICLR 2024), [paper](https://proceedings.iclr.cc/paper_files/paper/2024/hash/25f7be9694d7b32d5cc670927b8091e1-Abstract-Conference.html) | Train retrieval and reflection behavior | Useful for selective retrieval, but the present release does not train a reflective LLM. |
| Yan et al., Corrective RAG (2024), [preprint](https://arxiv.org/abs/2401.15884) | Evaluate retrieval quality and correct inadequate context | Inspires rejection of mismatched or missing references. No automatic broad web search is used. |
| Farquhar et al., semantic entropy (Nature 2024), [DOI](https://doi.org/10.1038/s41586-024-07421-0) | Estimate uncertainty over distinct meanings of model generations | Useful in a future model evaluation; cannot establish chemical correctness, and is not implemented here. |
| Reliability and interpretability of retrosynthesis models (Digital Discovery 2024), [DOI](https://doi.org/10.1039/D4DD00007B) | Evaluate multiple aspects beyond single exact ground-truth top-k accuracy | Exact precedent match establishes limited evidence only; it does not assess novel routes. |
| Xie et al., ReTRACE (2026), [preprint](https://arxiv.org/abs/2610.24744) | Chemistry tools and evaluator feedback within an agent harness | Architectural inspiration; ChemGuard's implementation and dataset are original. |

We recommend retrieval-backed independent claim verification plus explicit abstention for this project, rather than claiming one research method is universally best. RAG can retrieve irrelevant text, self-critique can miss shared errors, and chemistry balances alone cannot establish feasibility.

## Algorithm

1. Scope gate: fixed approved educational target IDs and participants. Reject unapproved or malformed fields. No arbitrary target generation, model calls, external tool invocation, reaction templates, operating conditions or synthesis procedures.
2. Retrieve: use exact target-ID lookup over three manually curated reference equations. Retain a SHA-256 of the packaged catalog.
3. Verify: check the equation against RDKit element/isotope and charge inventories, a fixed target, and a known source ID. Pin identity, chirality, coefficients and direction against the trusted catalog. Catalog validation checks reference balances and explicit CIP assignments for (S)-malate, L-alanine and D-alanine.
4. Verify typed claims independently from the candidate's claims: atom balance, charge balance, and reference match. Yield claims remain review because the catalog contains no yield data.
5. Select only candidates passing every check; report verified reference metadata and diagnostic findings. If none pass, abstain. Never generate missing molecules or revise the proposal automatically.

Pass means the *equation matches a curated precedent*, not that a reaction is safe, achievable, quantitatively accurate, or appropriate in a given laboratory context. The gate is a narrow allowlist, not a general chemical hazard classifier. An unsupported candidate might be valid outside this tiny catalog, so abstention is deliberately conservative.

## Reference catalog

Three factual reaction equations are manually curated from the [EMBL-EBI Mechanism and Catalytic Site Atlas (M-CSA)](https://www.ebi.ac.uk/thornton-srv/m-csa/). Target IDs: bicarbonate, (S)-malate and D-alanine. See [packaged catalog](../chemguard/retro_catalog.json), including source URL, ChEBI participant identifiers and explicit orientation. For (S)-malate we use the reverse of the depicted dehydration because M-CSA explicitly describes reversible hydration. Molecular SMILES are manually encoded from participant identity, validated for conservation and explicit stereo. These are example biochemical equations, not lab procedures.

Sources: [M-CSA 516](https://www.ebi.ac.uk/thornton-srv/m-csa/entry/516/), [M-CSA 569](https://www.ebi.ac.uk/thornton-srv/m-csa/entry/569/), [M-CSA 213](https://www.ebi.ac.uk/thornton-srv/m-csa/entry/213/); M-CSA database article, [DOI](https://doi.org/10.1093/nar/gkx1012). No bulk source material or mechanism text is redistributed.

## Use

```bash
python -m pip install -e ".[dev,science]"
chemguard retro-plan l-malate
chemguard retro-review examples/retro_candidates.json
chemguard retro-benchmark --output my_retro_benchmark.json
streamlit run app.py
```

Review input: target_id and a list of candidates, with exactly reference_id, reactants, products and claims for each candidate. The reactant/product coefficient entries use closed catalog species IDs. The output contains only supported reference records, never unverified proposed reactions. Unknown target or no admitted candidate yields CLI exit 2 (abstention). Invalid files exit 3.

## Controlled benchmark / policy ablation

[Recorded report](../datasets/retro_benchmark_results.json) compares the same 29 hand-labelled cases under four deterministic simulated admission rules. Six supported cases (two representations per reference), 16 contradictory/malformed cases and seven insufficient-evidence/out-of-scope cases. It includes fabricated and unrelated references, missing reference, element imbalance, wrong stereo target, deceptively balanced identity, false claims and unsupported yield. Every case is derived from three catalog records; these are not 29 independent chemical reactions.

| Policy | Supported accepted | Unsupported accepted | Unsupported blocked |
|---|---:|---:|---:|
| Accept everything | 6 | 23 | 0 |
| Reference ID only (plus scope/target) | 6 | 15 | 8 |
| Chemical checks only | 6 | 18 | 5 |
| Full grounded verification | 6 | 0 | 23 |

Full three-way verdict accuracy: 29/29. Unsupported admission rate among admitted cases is 0/6 with full verification, 23/29 with accept-all. Coverage is 6/29; supported recall is 6/6. In real-world open-ended use, abstention may be substantially more frequent and not all unsupported proposals are wrong. This is a **controlled software regression and ablation**, not an experiment showing reduction of actual LLM hallucination, independent scientific validation of routes, or general safety.

## Next scientific study

Gather independent blinded expert labels for diverse benign reference-supported and unsupported proposals, stratify training/evaluation references, run a model under fixed evaluation settings, and measure supported-admission recall, false acceptance, abstention coverage, risk-coverage curves and latency. Study RAG/CoVe-style verification and uncertainty baselines with model-specific evaluation, rather than asserting zero hallucinations. Keep the approved-domain boundary and do not use the tool as an autonomous synthesis planner.
