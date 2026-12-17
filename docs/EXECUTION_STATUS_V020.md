# Execution Status & Preregistration Boundary (`v0.2.0`)

**Status:** `v0.2.0` (`phase-3-empirical-and-standards`) completes **Ratchet 3A** (pre-empirical statistical calibration & protocol freeze) and **Ratchet 3B** (multi-database empirical calibration proof on pinned Tier-1 corpora).

## Completed Empirical Calibration Proof (`v0.2.0`)
The following rights-cleared, pinned datasets have been ingested and evaluated strictly under the frozen v3 rules (`registry/registry_v3.yaml`) as **oracle/gold-known empirical calibration positives** and **cross-language unrelated decoys**:
- `ur3_mtaac_manual` (`CC0-1.0`, 371 tablets, 74 eval groups -> `supported`)
- `ur3_mtaac_etcsri` (`CC0-1.0`, 609 files, 28 eval groups -> `inconclusive`, `< 32` groups)
- `egyptian_pc` (`CC-BY-SA-4.0`, `dev` split, 20 eval groups -> `inconclusive`, `< 32` groups)
- `classical_chinese_kyoto` (`CC-BY-SA-4.0`, `dev` split, 1 book group -> `inconclusive`, `< 32` groups)
- `japanese_pud` (`CC-BY-SA-3.0`, 99 eval groups -> `unsupported` cross-language decoy)
- `cattle_brands` (`preflight_blocked` on missing GitHub `LICENSE`)

## Blind Stage 1 Registered Report Target (Unseen)
`docs/REGISTERED_REPORT_STAGE1_V3.md` remains frozen and unmodified (`protocol_manifest_v3.json` preserved). **Phase 4** — covering the unseen Tier-2 databases registered in `registry/corpus_catalog_v3b.yaml` (`UD_Sanskrit-Vedic`, `UD_Akkadian-RIAO`, `LIST v1.2`, `IGCyr v0.3`, `cdli-gh/proto-elamite_data`) and any future rights-cleared Indus evaluation — remains **unseen and unexecuted**, serving as the blind Stage 1 Registered Report target.
