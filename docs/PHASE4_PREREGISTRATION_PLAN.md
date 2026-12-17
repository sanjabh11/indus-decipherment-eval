# Phase 4 Pre-Empirical Preregistration & Rights-Provenance Plan

**Status:** Frozen pre-empirical specification for Phase 4. No Tier-2 corpus, Indus corpus, or published decipherment key has been ingested or scored for this plan.

## 1. Anchor & Non-Regression Freeze

Phase 4 operates strictly under the frozen statistical rules of `registry/registry_v3.yaml` (`e1a3692ee44e4461f8d86f6feb82f7e05d8528b4a2e7be5dd7ee368527b8d22e`) and `registry/empirical_v3b.yaml`, anchored to `v0.2.0` (`main`):

| Artifact / Protocol | Frozen Reference |
|---|---|
| `v1` `audit-synthetic --seed 42` | `686d1aa20e6ddd26be53f572cdcf466bf74cc0bb2dde15b161b8fce6ef66d679` |
| `v2` `audit-calibration --seed 42` | `000757d0c589db4232813c7ea41632e09d4f45862373ddf88e03500a4309b94c` |
| `v3` `audit-calibration-v3 --full-grid --search-sweep --diagnostics --seed 42` | `55eece7d965e294fa32de551cdcc970a42ca7809300a4b802cf8b9acc1237125` |
| `3B` `audit-empirical --seed 42` | `6898fbe711e91016b507d30cd0f28cdcaeeae52f437e3e5b900c6c6c36cd9ff0` |
| `data/empirical/LICENSE_MANIFEST.json` | `a96e1222e4ef218716f8dc0266c17b46f9c0044e35604c052cc9c57a474dc546` |
| Zenodo `v0.2.0` DOI | `10.5281/zenodo.25331629` |
| Software Heritage `v0.2.0` SWHID | `swh:1:rev:d1ad3c78d11c07aa1a7229283bd52a351e4c9284` (dir `swh:1:dir:fdb1833e6e610a77bb385f43eb476aabc65bc5e2`, snapshot `swh:1:snp:63a2c02e375c0b22de54b37405ecbcd0d249a53e`, `2026-12-17T14:07:45Z`) |
| OSF Stage 1 Registration | `zgh5m`, DOI `10.17605/OSF.IO/ZGH5M` (Open-Ended Registration, `2026-12-17T15:39Z`) |

Completed `v0.2.0` empirical runs (`ur3_mtaac_manual`, `ur3_mtaac_etcsri`, `egyptian_pc`, `classical_chinese_kyoto`, `japanese_pud`) establish **calibration sensitivity and decoy rejection only**. They do not constitute blind decipherment or Phase 4 confirmatory results.

## 2. Frozen Phase 4 Decision & Split Rules

1. **No Post-Hoc Tuning:** All confirmatory thresholds remain locked:
   - `lower_bca_strictly_above: 0.25` bits/token (4,096 group-clustered BCa resamples, seed 42).
   - `min_exact_order_advantage: 0.35` bits/token (exact expected within-line shuffle loss minus observed loss).
   - `joint_first_min_e: 40` (`alpha = 0.05`, bounded-mean betting mixture `{0.125, 0.25, 0.5, 0.75, 1.0}`, online `e-BH` weights `1 / (i * (i + 1))`).
   - `B = [10, 100, 1000]` tuning-only swap-attack schedule under online `e-BH`.
2. **Vocabulary Policy:** Fit vocabulary strictly on the `reference` partition (no top-31 OOV collapse); record `vocab_size` and `oov_rate` per corpus and condition.
3. **Split-Before-Truncation & Source-Group Clustering:** Construct transitive connected components over document/artifact/mould/site identifiers and identical full-document sequences **before** applying target prefix truncation (`lengths 1..8`, mean `3.74`) or `0/25/50/75%` decoy noise. Drop exact-line collisions across partitions.
4. **Honest `inconclusive` Abstention:** Any corpus or slice with `< 32` independent evaluation groups, zero variance, or a non-finite/collapsed BCa interval must fail closed to `status: "inconclusive"` with an explicit `bca_reason` code (`insufficient_groups`, `zero_variance`, or `degenerate_interval`).
5. **Zero Annotation Leakage:** Parsers must extract only document/line identifiers and surface `FORM` tokens (preserving MWT surface forms and skipping decomposed child rows); all morphological, syntactic, and gloss columns remain hard-blocked and mutation-tested.

## 3. Tier-2 Rights & Provenance Checklist (`corpus_catalog_v3b.yaml`)

Each Tier-2 candidate must pass all six `future_ur_iii` gates (`authorization`, `rights`, `pinned_source`, `independent_review`, `lineage_preflight`, `sufficient_groups`) before ingestion:

| Corpus ID | Upstream Repo | Format | Required Pre-Ingestion Checks |
|---|---|---|---|
| `ud_sanskrit_vedic` | `UniversalDependencies/UD_Sanskrit-Vedic` | `conllu` | Verify live `LICENSE.txt` (zero `-NC`), pin commit SHA, doc-stem grouping, MWT surface check, `>= 32` eval groups |
| `ud_akkadian_riao` | `UniversalDependencies/UD_Akkadian-RIAO` | `conllu` | Verify live `LICENSE.txt` (zero `-NC`), pin commit SHA, tablet/text ID grouping, `>= 32` eval groups |
| `list_v1_2_latin` | `Epigraphy/LIST` | `csv_epidoc` | Verify explicit OSI/CC license (zero `-NC`), pin release/commit SHA, inscription-ID + duplicate-text clustering |
| `igcyr_v0_3_greek` | `IGCyr/IGCyr` | `epidoc_xml` | Verify explicit CC license (zero `-NC`), pin release/commit SHA, `<lb/>`/`<w>`/`<gap/>` surface-only extraction |
| `proto_elamite_cdli` | `cdli-gh/proto-elamite_data` | `cdli_atf_conll` | Verify `CC0`/CC license (zero `-NC`), pin commit SHA, **structural-only** (`blind()` / NSB / KL — no decipherment key) |

- **Anti-NC Rule:** Any corpus carrying `CC BY-NC`, `CC BY-NC-SA`, `NonCommercial`, or missing an explicit license file in the pinned repository must **fail closed** (`preflight_blocked`), matching `cattle_brands`.
- **License Segregation:** Each cleared corpus must be isolated under `data/empirical/<corpus_id>/` with its upstream `LICENSE` file and registered in `data/empirical/LICENSE_MANIFEST.json`.

## 4. Indus Corpus & Key Evaluation Gate (Pre-Empirical)

No Indus corpus (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`) or published Indus decipherment key may be ingested or scored until all of the following are independently documented and verified:

1. **Rights & Custody:** Written rights clearance for local computation, derived statistics, and reproduction; immutable release digest and file inventory; zero unauthorized redistribution.
2. **Independent Crosswalk & Blinding:** Sign-repertoire definition, reading-direction normalization, and damaged/composite sign rules locked by an independent specialist; opaque labels assigned to candidate vs. comparator keys before analysts access held-out data.
3. **Lineage & Independence:** Transitive clustering over object joins, duplicate editions, shared moulds, site groupings, and exact texts; explicit check that `>= 32` independent evaluation groups remain (or prospective power target met).
4. **Prospective Power & Controls:** Prospective power simulation on synthetic/historical analogues plus pre-registered negative controls (`matched_wrong`, `SIGIL`, `heraldic`, `shuffle`, `decoy`, `B = [10, 100, 1000]` search-overfit) executed under the frozen v3 rules.

## 5. `NOT VERIFIED` Boundaries

- **Real Indus Data & Keys:** `M77`, `ICIT`, `ECIT`, `CISI`, `mayig`, and all published Indus decipherment claims remain **NOT VERIFIED** and uningested.
- **Tier-2 Corpora:** All five entries in `registry/corpus_catalog_v3b.yaml` remain uningested stubs (**NOT VERIFIED**).
- **Blocked Controls:** `cattle_brands` remains `preflight_blocked` due to missing GitHub `LICENSE` (**NOT VERIFIED**).
- **External Preregistration IDs:** `v0.2.0` Zenodo DOI (`10.5281/zenodo.25331629`), Software Heritage `SWHID` (`swh:1:rev:d1ad3c78d11c07aa1a7229283bd52a351e4c9284`, snapshot `swh:1:snp:63a2c02e375c0b22de54b37405ecbcd0d249a53e`, archived `2026-12-17T14:07:45Z`), and OSF Stage 1 Open-Ended Registration (`zgh5m`, DOI `10.17605/OSF.IO/ZGH5M`, registered `2026-12-17T15:39Z`) are verified; PCI RR submission timestamps remain **NOT VERIFIED** / pending.
