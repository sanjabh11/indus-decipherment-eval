# Indus Corpus & Key Evaluation Hard-Gate Policy (Phase 5)

**Status:** Active embargo (`indus_gate.status: frozen_pre_empirical`, `ingested: false`).  
**Scope:** Applies to any Indus Valley script corpus (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`, or any derivative/regional sign corpus) and any published or proposed Indus decipherment key.

No Indus corpus or key may be ingested, converted, cached, or scored in `indus-decipherment-eval` until **all** gates below are satisfied in writing and signed off separately from engineering execution.

## 1. Rights, Licensing & Custody Clearance
- [ ] **Written Rights Verification:** Obtain explicit written license or rights-holder permission covering (a) local computational analysis, (b) derived statistical summaries, (c) long-term archival of evaluation receipts, and (d) any redistribution limits.
- [ ] **Anti-NC & Anti-Leakage Check:** Confirm zero `CC-BY-NC` / `NonCommercial` terms for repository-vendored data (or maintain strict non-vendored local-only custody with zero redistribution if restricted).
- [ ] **Immutable Snapshot & Inventory:** Record exact upstream version, retrieval date, file inventory, and SHA-256 digests in a segregated manifest without committing restricted texts to public git history.

## 2. Independent Epigrapher Crosswalk & Blinding
- [ ] **Sign-Inventory Audit (No Linguistic Readings):** Engage at least one independent epigrapher/specialist to audit sign repertoire, variant merging/splitting, damaged-sign handling, reading direction, and composite sign rules—strictly without assuming phonetic or semantic values.
- [ ] **Disagreement Preservation:** Freeze a versioned crosswalk encoding unresolved merge/split disagreements as explicit competing sensitivity specifications rather than forcing consensus.
- [ ] **Analyst Blinding:** Assign opaque identifiers to candidate vs. comparator keys and hold out evaluation partitions before analysts or tuning scripts inspect held-out data.

## 3. Lineage, Grouping & Power Verification
- [ ] **Transitive Source Clustering:** Build connected components across object joins, duplicate editions, shared moulds, archaeological site/stratigraphic groupings, and identical full-inscription sequences prior to any truncation or scoring.
- [ ] **Sufficient Evaluation Groups:** Verify that `>= 32` independent evaluation groups survive post-split (`min_groups >= 32` under `registry/registry_v3.yaml`); if `< 32`, document infeasibility and fail closed (`inconclusive`).
- [ ] **Prospective Power & Null Calibration:** Verify power (`>= 0.90` lower 95% bound under minimally interesting alternative) and false-positive rate bounds on matched synthetic/historical analogues before opening held-out Indus data.

## 4. OSF Stage 2 Pre-Registration & Separate Authorization Sign-Off
- [ ] **OSF Stage 2 Lock:** Register the exact corpus digest, frozen crosswalk version, candidate/comparator key hashes, and negative-control schedule on OSF prior to execution.
- [ ] **Separate Authorization Sign-Off:** Obtain explicit operator/maintainer written authorization to unlock `indus_gate` for the specific registered run; no automated agent or script may bypass `_INDUS_IDS` in `src/indus_eval/phase4/preflight.py`.
