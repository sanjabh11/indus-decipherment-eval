# Emergent Ventures (India + Archaeology) — Human-Authoring Dossier

**Program:** Emergent Ventures, Mercatus Center at George Mason University  
**Official URL:** `https://www.mercatus.org/emergent-ventures`  
**Application Form:** `https://mercatus.tfaforms.net/5099527`  
**Dedicated Tranches to Note:** **India** and **Archaeology** (rolling deadline; single online form; <= 1,500 words total).

> **CRITICAL RULE (Verified Dec 2026):** Emergent Ventures explicitly rejects AI-written applications and tests submissions for AI generation (proofreading only is permitted). **Write every sentence of your 1,500-word submission in your own voice.** Use this file strictly as a factual cheat sheet, structure guide, and budget reference.

## 1. Suggested Word Budget (~1,350 words; hard cap 1,500)

1. **Part 1 — Who you are & proof you are already shipping (~250–300 words):**
   - Lead in the first 150 words with what is *already* built, frozen, and public (do not wait until page 2 to show traction).
   - Emphasize independent execution from Dharamshala, India: software engineering + statistical governance discipline applied to a high-noise archaeological problem.
2. **Part 2 — The zero-to-one idea & why now (~650–700 words):**
   - **The failure mode:** Computational decipherment claims on short ancient scripts (especially the Indus Valley script, mean ~3.7–4.5 signs) repeatedly collapse because the same pipeline searches candidate sign-to-sound keys, picks the corpus slice, and reports unadjusted statistics. In Nov–Dec 2026, a viral AI-assisted Indus decipherment preprint was audited within days and found to reward gibberish/negative controls, with its 150 claimed signs covering 86.2% of sign occurrences (less than the 89.5% baseline of simply taking the 150 most frequent signs).
   - **The zero-to-one solution:** Instead of publishing another partisan decipherment claim, build the **independent, pre-registered, fail-closed neutral referee** (`indus-decipherment-eval`) that separates exploratory key search from a cryptographically frozen confirmatory test.
   - **What already works (stand-alone evidence; assume links go unread):** Summarize the 4-gate statistical rule, the 0 false positives across synthetic + cross-language decoys, the pre-registered blind Tier-2 calibration on Vedic Sanskrit, Akkadian, and Latin epigraphy, and the mechanical rights/anti-NC preflight.
3. **Part 3 — What the grant unlocks next (Phase 5 + 6-Month Plan, ~350 words):**
   - Explain why code alone cannot unlock the Indus Valley script: Phase 5 is blocked by **rights clearance** and **independent specialist sign-list crosswalk verification** (to prevent partisan sign-mapping bias).
   - Tie the grant directly to concrete 6-month deliverables (below) and a lean, transparent budget.

## 2. Verified Facts & Numbers (Copy-Safe Reference)

- **Repository (MIT):** `https://github.com/sanjabh11/indus-decipherment-eval`
- **Published Releases & Archival Provenance:**
  - `v0.2.0` GitHub Release + Zenodo DOI `10.5281/zenodo.25331629` + Software Heritage SWHID (`swh:1:rev:d1ad3c78...`).
  - **OSF Stage 1 Pre-Registration:** `https://osf.io/zgh5m` (DOI `10.17605/OSF.IO/ZGH5M`), frozen before blind Tier-2 scoring.
  - `v0.3.1` GitHub Release (commit `4f8de3d`, latest `main` `8889499`): offline GitHub Actions CI green (`ruff`, strict `mypy` across 32 source files, 159 tests passing at 92.10% branch coverage).
- **Frozen Protocol (`registry_v3.yaml`, SHA-256 `e1a3692e...`):**
  - Transitive source-group clustering *before* prefix truncation or noise injection (eliminates duplicate-seal/mould leakage).
  - Four simultaneous confirmatory gates: `G >= 32` independent eval groups, group-clustered BCa lower bound `> 0.25` bits/token (4,096 resamples), exact within-line order advantage `>= 0.35` bits/token, and bounded-mean betting e-value `E >= 40` under online e-BH (`alpha = 0.05`).
- **Verified Calibration Results (`--seed 42`, zero post-hoc tuning):**
  - **Synthetic ladder (v3):** Positive passes (`1.9895` bits/tok, `E = 1.13e8`); **0 false positives** across 5 negative controls (`matched_wrong`, `sigil`, `heraldic`, `decoy`, `shuffle`), including swap-search attacks up to `B = 1000` (held-out gain `-0.0641`, `E = 3.78`).
  - **Tier-1 empirical:** Sumerian Ur III (`ur3_mtaac_manual`, 74 groups) `supported` (`4.3814`, `E = 1.35e5`); Japanese cross-language decoy (`japanese_pud`, 99 groups) `unsupported` (`-0.0034`, `E = 0.55`); 3 smaller corpora abstain fail-closed (`inconclusive`, `< 32` groups); unlicensed `cattle_brands` blocked at preflight.
  - **Pre-registered blind Tier-2 (Phase 4):** Vedic Sanskrit (`84` groups, `1.8747`, `E = 118.80`) and Roman Latin epigraphy (`LIST v1.2` subset, `315` groups, `2.9662`, `E = 2.43e15`) pass `supported` with monotonic noise decay; Neo-Assyrian Akkadian (`ud_akkadian_riao`, `26` eval groups after transitive clustering) fails closed to `inconclusive`; Greek `igcyr_v0_3_greek` (`CC-BY-NC-4.0`) and `proto_elamite_cdli` (1,330 `.eps` glyphs, zero ATF text) fail closed at preflight.
- **Academic & Open-Source Trajectory:**
  - 4-page double-blind resource paper compiled in official ACL style for **ALP 2027 @ ACL Kyoto** (deadline April 1, 2027), with anonymized OSF view-only link embedded.
  - Public open-source cadence planned through June 2027 for **JOSS** eligibility.
- **Strict Scope Boundary:** Zero unverified Indus corpora (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`) or published Indus keys have been ingested or scored.

## 3. Lean Phase 5 Budget (Suggested Ask: $18,000–$22,000 USD)

| Line Item | Amount (USD) | Concrete Deliverable |
|---|---:|---|
| Independent epigrapher / sign-list crosswalk verification stipends (2 external reviewers) | $6,000 | Signed, versioned sign-inventory crosswalk & audit memo unlocking Phase 5 without partisan bias. |
| Rights clearance & lawful open-corpus preparation (Indus + Linear A / Proto-Elamite ATF) | $4,000 | Written license permissions + verified open-licensed text corpora passing all 6 preflight gates. |
| Engineering: Sparse-multiplicity NSB (`V > 1024`) + generalized LLM-claim referee adapters | $5,000 | Open-source `v0.4.0`–`v1.0.0` releases, CI, and JOSS `paper.md` submission (June 2027). |
| Publication & dissemination (ALP 2027 Kyoto registration/travel + archival infrastructure) | $5,000 | Peer-reviewed presentation at ACL 2027 Workshop on Ancient Language Processing. |
| **Total** | **$20,000** | **6-month roadmap (Jan–Jun 2027)** |

## 4. Pre-Submit Checklist (Tomorrow — Friday, Dec 18, 2026)

- [ ] Write the 1,500-word proposal yourself in plain text (zero AI-generated sentences).
- [ ] Optional: Ask for a strict word-count & factual-consistency proofread only.
- [ ] Publish `docs/public/neutral_referee_note.md` (15 min) so reviewers have one 3-minute public explainer link alongside the GitHub repo and OSF DOI.
- [ ] Submit via `https://mercatus.tfaforms.net/5099527` selecting **India** (and noting **Archaeology** fit in the proposal).
