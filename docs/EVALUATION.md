# Evaluation protocol

The bundled JSON fixture set contains manually constructed, intentionally simple positives, negatives and review cases. All cases are assessed independently, with no train/test split. The candidate groups simulate feedback-guided revision by ranking supplied records; the harness does not generate repairs.

- Verdict accuracy = exact three-way verdict matches / all cases.
- Failure detection recall = predicted fail / expected fail cases.
- Valid pass rate = predicted pass / expected pass cases.
- Candidate group accuracy = correct first admitted attempt (including no admission) / groups.

For future research, create a blinded expert-labeled set separated by chemistry family and computational method, define provenance requirements, measure false acceptance and false rejection with confidence intervals, and compare a standalone LLM, tool-augmented LLM and bounded feedback harness on exactly the same allowed evaluation cases. Report independent adjudication and disagreements. Safety evaluation should remain defensive, with abstract labels or vetted benign test cases. Do not conflate these metrics with ReTRACE's Audit@k.


## v0.2 controlled policy simulation

Three deliberately simple strategies are evaluated on the same five synthetic groups: always adopt the first candidate (no tool), audit only the first candidate, and audit supplied alternatives until one passes or the budget is exhausted. Exact agreement with the hand-assigned first admissible candidate (or no selection) and false admissions are reported. The unaudited baseline is intentionally naive, not representative of a trained LLM. This comparison is a regression fixture demonstrating control flow, not an empirical evaluation of AI accuracy.

For a publishable experiment, collect an independent expert-reviewed data set with blinded labels and provenance, define task equivalence, report inter-rater agreement, use separated calibration/evaluation splits, preregister thresholds and report sample-size-aware confidence intervals. Evaluate all models under a matching tool budget; do not include protected raw files or unsafe procedural prompts.
