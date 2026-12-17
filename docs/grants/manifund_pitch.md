# Manifund Project Pitch (Ready to Copy-Paste)

**Platform:** `https://manifund.org`  
**Title:** `indus-decipherment-eval`: A Pre-Registered, Fail-Closed Statistical Referee for AI & Computational Script-Decipherment Claims  
**Subtitle:** Stopping LLM decipherment mirages with frozen negative controls, multiplicity-safe e-values, and rights-verified historical benchmarks.  
**Minimum Funding:** `$8,000`  
**Target Funding:** `$18,000`  
**Category Tags:** AI Evaluations, Open Science, Metascience, Digital Humanities

---

## Project Summary

Large language models and computational pipelines are generating a growing wave of unrefereed claims to have deciphered ancient scripts—most visibly the Indus Valley script. In late November 2026, a viral AI-assisted preprint claimed to read 150 Indus signs as Old Tamil; within days, independent replication tests showed the paper's main scoring test rewarded gibberish and negative controls, while its 150 signs covered 86.2% of sign occurrences (below the 89.5% baseline of simply taking the 150 most frequent signs).

The underlying failure is an evaluation-design flaw common across AI-for-science claims: the same pipeline that searches over hypotheses also chooses the evaluation slice, tunes hyperparameters, and reports unadjusted statistics across duplicate records.

I have already built, tested, and open-sourced [`indus-decipherment-eval`](https://github.com/sanjabh11/indus-decipherment-eval) (MIT, `v0.3.1`), an offline-first, deterministic evaluation harness that separates exploratory search from a cryptographically frozen confirmatory referee. This grant funds **Phase 5**: independent epigrapher sign-crosswalk verification, lawful open-corpus rights clearance, sparse-alphabet structural scaling (`V > 1024`), and generalized referee adapters so any researcher or regrantor can audit computational decipherment claims mechanically.

## What Is Already Shipped (Verified & Reproducible)

- **Public Code & CI (`v0.3.1`):** [github.com/sanjabh11/indus-decipherment-eval](https://github.com/sanjabh11/indus-decipherment-eval) — offline GitHub Actions CI green (`ruff`, strict `mypy` across 32 modules, **159 tests passing at 92.10% branch coverage**).
- **Archival & Pre-Registration Quartet:**
  - OSF Stage 1 Pre-Registration: [DOI `10.17605/OSF.IO/ZGH5M`](https://osf.io/zgh5m) (locked before blind Tier-2 scoring).
  - Zenodo Archive (`v0.2.0`): `10.5281/zenodo.25331629`.
  - Software Heritage SWHID: `swh:1:rev:d1ad3c78d11c07aa1a7229283bd52a351e4c9284`.
- **Frozen Confirmatory Protocol (`registry_v3.yaml`, SHA-256 `e1a3692e...`):**
  - Transitive connected-component clustering *before* prefix truncation or noise injection (prevents duplicate-seal/mould leakage).
  - Four simultaneous gates for `supported`: `G >= 32` independent evaluation groups, group-clustered BCa lower bound `> 0.25` bits/token (4,096 resamples), exact within-line order advantage `>= 0.35` bits/token (defeats unigram/bag-of-signs illusions), and bounded-mean betting e-value `E >= 40` under online e-BH (`alpha = 0.05`, defending against swap-search up to `B = 1000`).
  - Six-gate mechanical rights & leakage preflight (hard-blocking `CC-BY-NC` / NonCommercial and unlicensed corpora; mutation-tested zero annotation leakage).
- **Verified Calibration Results (`--seed 42`, zero post-hoc tuning):**
  - **0 false positives** across 5 synthetic negative controls (including `shuffle` under `B = 1000` swap-search: held-out `-0.0641`, `E = 3.78`) and a real Japanese cross-language decoy (`-0.0034`, `E = 0.55`).
  - **Known historical positives pass & degrade monotonically:** Sumerian Ur III (`74` groups, `4.3814`, `E = 1.35e5`), Vedic Sanskrit (`84` groups, `1.8747`, `E = 118.80`), Roman Latin epigraphy (`LIST v1.2` bounded subset, `315` groups, `2.9662`, `E = 2.43e15`).
  - **Fail-closed abstention works on real pitfalls:** Neo-Assyrian Akkadian (`ud_akkadian_riao`) drops to `26` independent groups after transitive clustering and abstains cleanly (`inconclusive`); `igcyr_v0_3_greek` (`CC-BY-NC-4.0`) and `proto_elamite_cdli` (1,330 `.eps` glyphs, zero ATF text) are blocked at preflight.
- **Peer-Review Pipeline:** 4-page double-blind resource paper compiled in official ACL style for **ALP 2027 @ ACL Kyoto** (deadline April 1, 2027), with anonymized OSF link embedded.

## Why Funding Is Needed (6-Month Roadmap: Jan–Jun 2027)

No Indus Valley corpus (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`) has been ingested or scored yet—they are hard-blocked in `phase4/preflight.py` until rights clearance and independent sign-crosswalk verification are documented. Funding unlocks the non-code and high-leverage engineering bottlenecks:

1. **Independent Epigrapher Crosswalk Audits ($6,000):** Stipends for two independent epigraphers to verify and sign off on a versioned sign-inventory crosswalk, preventing partisan sign-mapping bias.
2. **Lawful Open-Corpus Rights Clearance ($3,500):** Securing explicit open licenses and ingesting clean text-bearing corpora (Indus + Linear A / Proto-Elamite ATF where available) passing all 6 preflight gates.
3. **Sparse-NSB Scaling (`V > 1024`) & Generalized LLM-Claim Adapters ($4,500):** Extending the key-free structural estimator beyond 1,024 sign types and adding plug-in CLI adapters so researchers can submit any LLM-generated decipherment key for automated negative-control auditing.
4. **Peer Review & Open-Source Sustainability ($4,000):** ALP 2027 Kyoto presentation/revisions, monthly maintenance releases, and JOSS submission (June 2027, after passing JOSS's 6-month public-history bar).

*(At the `$8,000` minimum tier, funds go strictly to Deliverables 1 and 3—independent crosswalk audit + sparse-NSB & generalized LLM-claim referee adapters.)*

## Risks & Mitigations

- **Corpus rights delays:** If Indus rights clearance takes longer than 6 months, Deliverables 3 and 4 still ship a fully generalizable, peer-reviewed open-source referee applicable to Linear A, Proto-Elamite, and any short-inscription or LLM scientific-claim benchmark.
- **Overclaiming risk:** The harness is strictly fail-closed and never emits decipherment verdicts in structural-only mode; every release is pre-registered and cryptographically hashed.
