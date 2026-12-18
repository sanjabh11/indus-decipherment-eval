# Emergent Ventures (India + Archaeology) — Human-Authoring Dossier (Audit-Reconciled)

**Program:** Emergent Ventures, Mercatus Center at George Mason University  
**Official URL:** `https://www.mercatus.org/emergent-ventures`  
**Application Form:** `https://mercatus.tfaforms.net/5099527`  
**Dedicated Tranches to Note:** **India** and **Archaeology** (rolling deadline; single online form; <= 1,500 words total).

> **CRITICAL RULES (Verified Dec 2026):**
> 1. Emergent Ventures explicitly rejects AI-written applications and tests submissions for AI generation (proofreading only is permitted). **Write every sentence of your 1,500-word submission in your own voice.**
> 2. **One application per applicant and project**; no edits, feedback, or status updates after submit. Do not submit until the final Phase 4E commit is pushed and verified.

## 1. Suggested Word Budget (~1,350 words; hard cap 1,500)

1. **Part 1 — Who you are & proof you are already shipping (~250–300 words):**
   - Lead in the first 150 words with what is *already* built, frozen, and verifiable offline (treat every link as unread).
   - Emphasize independent execution from Dharamshala, India: systems engineering and statistical governance applied to a contentious archaeological evaluation problem.
2. **Part 2 — The zero-to-one idea & verified evidence (~650–700 words):**
   - **The failure mode:** Automated decipherment claims on short ancient scripts (Indus texts average ~3.7–4.5 signs) frequently combine hypothesis search, corpus selection, hyperparameter tuning, and evaluation in one pipeline without independent negative controls, source-group clustering, or multiplicity control.
   - **The zero-to-one solution:** Build **reusable, pre-registered, fail-closed evaluation infrastructure** (`indus-decipherment-eval`) separated into three explicit products: (1) key-free structural diagnostics, (2) known-answer calibration controls, and (3) prospective independent claim evaluation behind a 9-gate authorization and scientific-readiness boundary.
   - **What already works (bounded, audit-verified claims):** Cite the frozen `v3` 4-gate rule against a fixed block-8 permutation comparator, zero observed false positives across 5 tested synthetic controls + Japanese decoy, known-answer calibration on Sumerian, Vedic Sanskrit, and bounded Roman Latin (`LIST v1.2`) holding even after post-truncation prefix-overlap removal, reference-sequence random-token corruption sensitivity, fail-closed Akkadian abstention (`26` eval groups `< 32`), and mechanical preflight blocks on `CC-BY-NC` Greek and glyph-only Proto-Elamite.
3. **Part 3 — What the grant unlocks in Phase 5 (6-Month Plan & Budget, ~350 words):**
   - Explain why **Phase 5 succeeds even if no Indus corpus clears legal rights by June 2027**: funding builds independent epigrapher sign-crosswalk methodology, sparse-NSB scaling (`V > 1024`), declarative synthetic AI-claim adapters, large-scale null false-positive simulations (moving beyond 5 null trials, where the 95% exact upper bound is 45.1%), and independent clean-environment replication.
   - Include a lean, reconciled `$20,000` budget and state prior funding (`$0` raised to date; disclose any simultaneous Manifund application so identical work is never double-funded).

## 2. Audit-Verified Facts & Numbers (Copy-Safe Reference)

- **Repository (MIT):** `https://github.com/sanjabh11/indus-decipherment-eval`
- **Archival Provenance:**
  - `v0.2.0` (`d1ad3c7`): Zenodo DOI `10.5281/zenodo.25331629`, Software Heritage SWHID `swh:1:rev:d1ad3c78d11c07aa1a7229283bd52a351e4c9284`.
  - **OSF Stage 1 Pre-Registration:** `https://osf.io/zgh5m` (DOI `10.17605/OSF.IO/ZGH5M`), locking `registry_v3.yaml` thresholds prior to Tier-2 implementation commits (pre-registered threshold lock; not independent third-party analyst blinding).
  - **Offline Verification Suite:** `ruff` clean, strict `mypy` (0 issues in 32 files), `empirical.cli gate` PASS, `phase4.cli preflight` PASS, `pytest --cov=indus_eval --cov-branch` **160 passed, 92.21% branch coverage**.
- **Frozen Protocol (`registry_v3.yaml`, SHA-256 `e1a3692e...`):**
  - Phase 4 clusters records into transitive components over source `doc_id` and identical full-document text prior to truncation (cross-face/mould equivalence depends on upstream source identifiers).
  - Four simultaneous gates vs. a **fixed block-8 permutation comparator**: `G >= 32` independent eval groups, group-clustered BCa lower bound `> 0.25` bits/token (4,096 resamples), exact within-line order advantage `>= 0.35` bits/token, and bounded-mean betting e-value `E >= 40` under online e-BH (`alpha = 0.05`).
- **Verified Known-Answer Calibration Results (`--seed 42`, zero post-hoc threshold tuning):**
  - **Synthetic ladder (v3):** Positive passes (`1.9895` bits/tok, `E = 1.13e8`); **0 observed false positives** across 5 tested negative controls (`matched_wrong`, `sigil`, `heraldic`, `decoy`, `shuffle`), including bounded swap-search up to `B = 1000` (held-out `-0.0641`, `E = 3.78`).
  - **Tier-1 empirical:** Sumerian Ur III (`ur3_mtaac_manual`, 74 groups) `supported` (`4.3814`, `E = 1.35e5`); Japanese cross-language decoy (`japanese_pud`, 99 groups) `unsupported` (`-0.0034`, `E = 0.55`); 3 smaller splits abstain fail-closed (`inconclusive`, `< 32` groups); unlicensed `cattle_brands` blocked at preflight.
  - **Pre-registered locked-threshold Tier-2 (Phase 4):** Vedic Sanskrit (`84` groups, `1.8747`, `E = 118.80`) and bounded Roman Latin (`LIST v1.2`, 2,500 inscriptions, `315` groups, `2.9662`, `E = 2.43e15`) pass `supported`—and remain `supported` after dropping all post-truncation overlaps against reference prefixes (1–8)—with measured effects declining as 50% and 75% of reference sequences are replaced with random tokens of matching length. Neo-Assyrian Akkadian (`ud_akkadian_riao`, `5/6` preflight gates, `realized_eval_groups: 26`) fails closed to `inconclusive`; Greek `igcyr_v0_3_greek` (`CC-BY-NC-4.0`) and `proto_elamite_cdli` (1,330 `.eps` glyphs, zero ATF text) fail closed at preflight.
- **Publication Trajectory:**
  - 4-page double-blind methodology paper prepared for **ALP 2027 @ ACL Kyoto** (preliminary submission deadline April 1, 2027; workshop August 2027).
  - **JOSS** open-development eligibility checkpoint provisionally targeted for June 2027 (contingent on sustained public history, adoption, and external feedback).
- **Strict Scope Boundary:** Zero unverified Indus corpora (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`) or published Indus keys have been ingested or scored.

## 3. Reconciled Phase 5 Budget (Full Project Ask: $20,000 USD)

| Line Item | Amount (USD) | Concrete Deliverable (Jan–Jun 2027) |
|---|---:|---|
| Independent epigraphic review (2 external reviewers, subject to quotes) | $6,000 | Independent sign-inventory crosswalk audit, disagreement register, and signed technical memo. |
| Corpus rights & provenance investigation (no unauthorized ingestion) | $4,000 | Written license verification for Indus, Linear A, and Proto-Elamite candidates; 6-gate provenance register. |
| Statistical engineering & synthetic candidate adapters | $5,000 | Sparse-multiplicity NSB (`V > 1024`) + declarative JSON adapters and matched negative controls for AI-generated claims. |
| Independent statistical replication & null-simulation stress testing | $2,000 | Multi-condition false-positive/power curves (moving past 5 null trials) + clean-environment external reproduction. |
| Publication preparation & ALP 2027 revisions (April deadline) | $2,000 | Camera-ready preparation, reproducibility package, and open-access archival (note: Aug 2027 Kyoto travel is outside Jan–Jun). |
| Contingency & reproducibility infrastructure | $1,000 | Archival storage, CI/compute, and audit-artifact hosting. |
| **Total** | **$20,000** | **Controllable 6-month infrastructure & validation roadmap** |

## 4. Pre-Submit Compliance Checklist

- [ ] Phase 4E commit pushed and verified green on CI before submission.
- [ ] Write all ~1,350 words personally (zero AI-generated sentences; proofreading only).
- [ ] Confirm Indian tax/foreign-grant compliance and disclose any simultaneous Manifund application (never double-fund identical line items).
- [ ] Submit once via `https://mercatus.tfaforms.net/5099527` selecting **India** (noting **Archaeology** alignment).
