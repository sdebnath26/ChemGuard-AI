# v0.8–v0.9: structured model-output evaluation and uncertainty

The v0.8 interface accepts externally captured model samples for the three approved educational targets. A sample is a restricted candidate object (as in v0.7), or JSON null for abstention. It does not invoke an LLM, fetch arbitrary molecules, or evaluate unrestricted text. The caller supplies independently assigned expected_reference_id per case (or null for a case for which no proposal should be admitted). Cases have unique IDs. Source kind is controlled_fixture or captured_model_outputs; model ID is caller-declared and does not authenticate origin. Use a blinded annotation workflow and keep raw model data local.

```bash
chemguard model-eval examples/model_eval_controlled.json --sweep --output my_eval.json
```

The example file documents the JSON schema and is explicitly synthetic, not real model predictions. For an actual evaluation, capture repeated structured outputs from a model within the approved candidate domain, record model/version, sampling parameters, date, prompts and independently assigned labels privately, and export just the typed samples and labels. Use a separate held-out test set; do not pick decision thresholds using test labels.

## v0.9 exact structured-category uncertainty

Group samples by canonical reference ID, normalized coefficient/participant multisets, and sorted typed claims. Different participant order is equivalent; distinct stereo identities and claims are not. Invalid and abstention samples have explicit categories (all invalid representations share a category, a conservative simplification). For counts n_i among N samples use p_i=n_i/N and H=-sum(p_i log2(p_i)) bits. This is **empirical categorical entropy over structured equivalence classes**, inspired by semantic entropy, not the full language-model semantic entropy estimator or calibrated probabilities.

Admission requires strict majority vote at least 0.75 and entropy at most 0.82 bits, as well as independent v0.7 evidence verification of every sample in the winning class. Zero entropy alone never implies chemical correctness. Invalid/abstention consensus and failed evidence checks abstain. At most 30 samples, 500 labelled cases, fixed domain only. Neither new reactions nor missing structures are inferred.

Default thresholds are illustrative, not learned. The predeclared risk–coverage sweep uses a range of vote/entropy cutoffs; it reports accepted fraction, error fraction among accepted cases (null if zero accepted), supported recall, and overall decision accuracy. Inspect both risk and coverage. No threshold is chosen automatically.

## Controlled benchmark

Nine controlled case groups of four samples (36 samples total); five labelled supported case groups, four unsupported. At default thresholds: three accepted (all supported), six abstain (two supported); coverage 33.3%, supported recall 60%, selective risk 0/3, decision accuracy 7/9. Unanimous fabricated references and unanimously incorrect equations/yields are rejected or abstained even at zero entropy. The benchmark is intentionally dependent on three known precedents and not evidence of real model reliability. No live model was called.

Reference: Farquhar et al., *Detecting hallucinations in large language models using semantic entropy*, Nature 630, 625–630 (2024), https://doi.org/10.1038/s41586-024-07421-0. See also [v0.7 literature review](RETROSYNTHESIS.md).
