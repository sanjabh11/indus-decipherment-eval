# Governance & Neutral Referee Model

## Purpose
`indus-decipherment-eval` operates as a **pre-registered neutral referee** for evaluating computational decipherment claims, distinct from self-graded proponent pipelines.

## Decision & Protocol Freeze Authority
- **Frozen Thresholds:** Decision boundaries (`lower_bca > 0.25`, `order_advantage >= 0.35`, `joint_first_min_e >= 40`, `min_groups >= 32`, online `e-BH` at `alpha = 0.05`) are locked in `registry/registry_v3.yaml`.
- **No Post-Hoc Tuning:** Empirical corpora are evaluated strictly under the frozen v3 rules. Passes, failures, and `inconclusive` abstentions (e.g., when independent source groups `< 32`) are reported without threshold or seed adjustment.
- **Oracle-Calibration Boundary:** Known-language empirical positives (`ur3_mtaac_manual`, `ur3_mtaac_etcsri`, `egyptian_pc`, `classical_chinese_kyoto`) establish harness sensitivity only; they do not constitute blind decipherment of an undeciphered script.

## Rights & Attribution
- Software code in `src/indus_eval/` is MIT-licensed.
- Empirical datasets under `data/empirical/<corpus_id>/` retain their upstream licenses (`CC0-1.0`, `CC-BY-SA-3.0`, `CC-BY-SA-4.0`) and are segregated from repository source code.
