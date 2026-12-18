# A Pre-Registered, Fail-Closed Neutral Referee Harness for Computational Script-Decipherment Claims

*(Readable Markdown twin of `docs/papers/alp2027/alp2027_resource.tex` — ALP 2027 @ ACL Kyoto 4-page double-blind short resource paper; review build anonymized.)*

## Abstract
Computational claims about undeciphered short-inscription scripts—most visibly the Indus Valley script—are routinely evaluated on proponent-selected corpora, tuned post hoc across candidate sign-to-sound keys, and reported without independent multiplicity control. We present an offline-first, deterministic evaluation harness that separates a frozen confirmatory referee from exploratory search. The harness enforces transitive source-group clustering prior to length truncation or noise injection, full reference-fitted vocabularies, group-clustered BCa intervals, exact within-line order advantage, bounded-mean betting e-processes under online e-BH, and a six-gate rights and anti-NonCommercial preflight. Following Stage 1 pre-registration, we execute held-out Tier-2 oracle-key calibration under locked thresholds (zero post-hoc tuning) across Vedic Sanskrit, Neo-Assyrian Akkadian, and a bounded 2,500-inscription subset of Latin epigraphy (LIST v1.2). The referee cleanly separates known positives from cross-language decoys and adversarial swap-search attacks, abstains fail-closed when transitive epigraphic clustering leaves fewer than 32 evaluation groups (Akkadian RIAO, Ur III ETSCRI, Pre-Coptic Egyptian, Classical Chinese), and blocks non-compliant corpora prior to ingestion (IGCyr on `CC-BY-NC-4.0`; `proto-elamite_data` on glyph-only `.eps` files). No Indus script corpus or published decipherment key has been ingested or scored.

## 1. Introduction
Statistical arguments over short ancient inscriptions—especially the Indus Valley script, where mean inscription length is roughly 3.7–4.5 signs—have oscillated for two decades between linguistic-structure claims (Rao et al., 2009) and non-linguistic symbol-system critiques (Farmer et al., 2004; Sproat, 2014), with recent 2026 computational proposals and structural controls reviving the debate (Nair, arXiv:2604.17828; Raghavendra, arXiv:2608.02999; Bose, zenodo.org/records/22668356). A recent replication used an unrelated-script control to test a proposed reading (Garlapati, zenodo.org/records/24579269). A recurring defect is to choose the evaluation slice, tune the key, and report unadjusted significance using the same data, without accounting for duplicate seals, shared moulds, or repeated trials.

We present an open-source, offline-first referee harness designed for a narrower, testable job: given a proposed sign-to-token key and a rights-cleared corpus, decide deterministically whether held-out predictive gain exceeds pre-registered thresholds—or fail closed to `inconclusive` or `unsupported`.

1. **Frozen confirmatory protocol (`v3`):** Cryptographically hashed specification combining transitive split-before-truncation clustering, clustered BCa intervals (Efron, 1987), exact within-line order advantage, and bounded-mean betting e-processes (Waudby-Smith & Ramdas, 2024) under online e-BH (Wang & Ramdas, 2022; Fischer, Xu & Ramdas, arXiv:2407.20683).
2. **Tier-1 and held-out Tier-2 oracle calibration:** Empirical sensitivity verification across eight ingested historical corpora (Sumerian, Egyptian, Classical Chinese, Japanese decoy, Vedic Sanskrit, Neo-Assyrian Akkadian, 2,500-inscription Roman Latin subset) plus three fail-closed blocked stubs.
3. **Mechanical rights and leakage gates:** Six-gate preflight enforcing explicit OSI/CC licensing (hard-blocking `CC-BY-NC`), pinned provenance, `<= 20 MiB` vendored file guard, and mutation tests proving zero linguistic-annotation leakage.
4. **Variable-alphabet structural diagnostics:** Key-free module computing held-out within-script bigram gain and finite-alphabet NSB entropy (Nemenman et al., 2002) for arbitrary sign inventories (`V > 32`) without emitting decipherment verdicts.

## 2. Frozen Evaluation Protocol
All statistical rules are locked in `registry_v3.yaml` (SHA-256 `e1a3692e...`).

- **Leak-free clustering & vocabulary:** Transitive connected components over document/findspot/citation stems and identical full-document sequences are constructed *before* Indus-matched prefix truncation (lengths 1–8, mean 3.74) or reference-sequence random-token corruption (0/25/50/75%). Exact-line collisions across partitions are dropped. Vocabularies are fitted strictly on the reference partition (`vocab_size` and `oov_rate` reported). Parsers extract only document/line IDs and surface `FORM` tokens; mutation tests confirm overwriting linguistic or editorial fields leaves outputs byte-identical.
- **Confirmatory decision rule (`supported` iff all four hold):**
  1. `G >= 32` independent evaluation groups (else fail-closed `inconclusive`, `insufficient_groups`).
  2. Group-clustered 95% BCa lower bound `> 0.25` bits/token (4,096 resamples, seed 42).
  3. Exact within-line order advantage `>= 0.35` bits/token.
  4. Bounded-mean betting e-process (`lambda in {0.125, 0.25, 0.5, 0.75, 1.0}`) meets the per-claim floor `E >= 40`. This is also the first-claim threshold; sequential search uses the weighted online e-BH rule (`w_i = 1 / (i(i+1))`, `alpha = 0.05`), not a fixed threshold of 40 at every step.

## 3. Synthetic & Empirical Calibration (Verified `--seed 42`)

- **Synthetic ladder (`v3`, `55eece7d...`):** `positive` passes (`1.9895` bits/tok, BCa `[1.7523, 2.2247]`, order adv `1.6232`, `E = 1.13e+08`). All five negatives yield **0 false positives**: `matched_wrong` (`-1.9895`), `sigil` (`0.0562`), `heraldic` (`0.0623`), `decoy` (`0.0497`) → `unsupported`; `shuffle` (`0.5339`, BCa lower `0.3326 > 0.25`) is caught by order advantage (`-0.1927`) and `E = 6.60 < 40` → `inconclusive`. Up to `B = 1000` tuning swap-search on `shuffle` inflates tuning by `+0.2855` while held-out gain drops to `-0.0641` (`E = 3.78`, 0 rejections).

| Corpus | Tier / License | Comp. | Eval G | Vocab | Effect | 95% BCa | Order Adv | Verdict (E) |
|---|---|---:|---:|---:|---:|---|---:|---|
| `ur3_mtaac_manual` | T1 / CC0-1.0 | 371 | 74 | 1,770 | 4.3814 | `[3.7895, 4.9788]` | 1.9067 | **supported** (`1.35e+05`) |
| `ur3_mtaac_etcsri` | T1 / CC0-1.0 | 602 | 28 | 927 | 2.1534 | `insufficient_groups` | 1.1585 | **inconclusive** (NA) |
| `egyptian_pc` (dev) | T1 / CC-BY-SA-4.0 | 79 | 20 | 547 | 4.3570 | `insufficient_groups` | 3.3285 | **inconclusive** (NA) |
| `classical_chinese_kyoto` (dev) | T1 / CC-BY-SA-4.0 | 7 | 1 | 2,822 | 1.4145 | `insufficient_groups` | 0.2656 | **inconclusive** (NA) |
| `japanese_pud` (decoy) | T1 / CC-BY-SA-3.0 | 397 | 99 | 1,770 | -0.0034 | `[-0.1868, 0.1726]` | -0.0055 | **unsupported** (`0.55`) |
| `ud_sanskrit_vedic` | T2 / CC-BY-SA-4.0 | 341 | 84 | 9,152 | 1.8747 | `[1.4527, 2.3844]` | 0.8181 | **supported** (`118.80`) |
| `ud_akkadian_riao` | T2 / CC-BY-SA-3.0 | 137 | 26 | 2,929 | 4.4612 | `insufficient_groups` | 2.6320 | **inconclusive** (NA) |
| `list_v1_2_latin` | T2 / CC-BY-4.0 | 1,259 | 315 | 7,877 | 2.9662 | `[2.6418, 3.3431]` | 0.8369 | **supported** (`2.43e+15`) |
| `cattle_brands` | T1 / Missing | — | — | — | — | — | — | **preflight_blocked** |
| `igcyr_v0_3_greek` | T2 / CC-BY-NC-4.0 | — | — | — | — | — | — | **preflight_blocked** |
| `proto_elamite_cdli` | T2 / CC-BY-4.0 | — | — | — | — | — | — | **preflight_blocked** |

- **Reference-corruption horizon (Held-out Tier 2, before the separate Phase 5E post-truncation check):** `ud_sanskrit_vedic` decays `1.8747` (`supported`, `E=118.80`) → `1.3721` (`inconclusive`, `E=22.19`) → `0.9658` (`inconclusive`, `E=6.33`) at 0/50/75% reference-sequence random-token corruption; `list_v1_2_latin` decays monotonically `2.9662` → `2.5388` → `2.2076` across 315 findspot groups (`supported` throughout due to high epigraphic formula redundancy).
- **Reproducibility:** Offline deterministic CLI (`uv run --offline --frozen`) with `174` passing tests, `92.72%` combined line-and-branch coverage (`86.24%` branch-only), and zero `ruff` or strict `mypy` issues across `41` modules.

## Limitations (Mandatory — Excluded from 4-Page Limit)
1. Oracle calibration on known historical languages is not blind decipherment of an unknown script.
2. Indus corpora (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`) remain uningested and unscored.
3. Transitive grouping conservatively abstains (`inconclusive`) when a few long inscriptions dominate a corpus (`ud_akkadian_riao`: 26 eval groups; `ur3_mtaac_etcsri`: 28).
4. The frozen dense NSB estimator in `phase4/structural.py` caps `V <= 1024`; exploratory sparse-multiplicity NSB diagnostics live separately in `phase5/sparse_entropy.py` and remain strictly non-confirmatory.
5. `list_v1_2_latin` vendors a deterministic 2,500-inscription seed-42 subset (474 KB) to respect the `<= 20 MiB` guard.

## Ethics & AI-Assistance Disclosure
Permissive/share-alike data only (`CC-BY-NC` and unlicensed datasets hard-blocked). Generative AI tools assisted with code scaffolding, refactoring, test generation, and prose tightening; the human author owns statistical design, protocol freeze, and mechanical verification of every figure and citation.
