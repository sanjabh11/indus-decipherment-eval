# Manifund Proposal Reference Sheet (Audit-Reconciled — Write Final Text in Your Own Words)

> **CRITICAL WARNING (Verified Dec 2026):** Manifund runs **Pangram** AI-writing detection on all proposals and displays a public `"Likely AI-generated"` banner on AI-written text (recomputed on edit). **Do NOT copy-paste this file verbatim.** Use these reconciled numbers, tiers, and answers to write your Manifund submission in your own voice.

**Platform:** `https://manifund.org`  
**Title:** `indus-decipherment-eval`: Pre-Registered, Fail-Closed Statistical Referee Infrastructure for Short-Inscription & AI Decipherment Claims  
**Minimum Funding:** `$8,000` (reconciled — zero shortfall)  
**Target Funding:** `$18,000`  
**Category Tags:** AI Evaluations, Epistemics, Open Science, Metascience  
**Prior 12-Month Funding for This Project:** `$0` (self-funded to date; disclose simultaneous Emergent Ventures application and commit to zero double-funding of overlapping items).

## 1. Project Summary (Key Facts to Express in Your Own Voice)

- Computational and LLM pipelines frequently propose decipherments of short ancient inscriptions (such as the Indus Valley script, mean ~3.7–4.5 signs) while combining hypothesis search, corpus selection, tuning, and evaluation in the same pipeline.
- I built and open-sourced [`indus-decipherment-eval`](https://github.com/sanjabh11/indus-decipherment-eval) (MIT), an offline-first, deterministic evaluation harness separated into three distinct research products: (1) key-free structural diagnostics, (2) known-answer calibration controls, and (3) prospective independent claim evaluation behind a 9-gate authorization boundary.
- **Already shipped & verified offline:** OSF Stage 1 pre-registration (`10.17605/OSF.IO/ZGH5M`), Zenodo (`10.5281/zenodo.25331629`), Software Heritage SWHID (`swh:1:rev:d1ad3c78...`), `ruff` clean, strict `mypy` (32 modules), **160 tests passing at 92.21% branch coverage**.
- **Bounded calibration evidence (`--seed 42`, fixed block-8 permutation comparator):** Zero observed false positives across 5 tested synthetic controls (including bounded `B = 1000` swap-search: held-out `-0.0641`, `E = 3.78`) and a Japanese cross-language decoy (`-0.0034`, `E = 0.55`). Known-answer Sumerian Ur III (`74` groups, `4.3814`, `E = 1.35e5`), Vedic Sanskrit (`84` groups, `1.8747`, `E = 118.80`), and bounded Roman Latin (`LIST v1.2`, 2,500 inscriptions, `315` groups, `2.9662`, `E = 2.43e15`) pass `supported`—and hold even after dropping all post-truncation reference-prefix overlaps—with measured effects declining as 50% and 75% of reference sequences are replaced with random tokens of matching length. Neo-Assyrian Akkadian (`5/6` preflight gates, `26` eval groups `< 32`) fails closed to `inconclusive`; `CC-BY-NC-4.0` Greek and glyph-only Proto-Elamite block at preflight.
- **Strict embargo:** Zero unverified Indus corpora (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`) or published Indus keys have been ingested or scored.

## 2. Goals & Methods (6-Month Controllable Roadmap: Jan–Jun 2027)

Phase 5 succeeds even if no Indus corpus clears legal rights by June 2027, because it delivers independently validated evaluation infrastructure:

1. **Governance & Evidence Register (Phase 5A):** Claim-to-evidence register, reviewer charter, COI disclosure template, and statistical amendment policy.
2. **Independent Epigrapher Crosswalk (Phase 5B):** Independent sign-inventory audit by complementary external reviewers (sign identity only—no linguistic readings), measuring merge/split disagreement and freezing a versioned crosswalk with bounded uncertainty.
3. **Rights & Provenance Investigation (Phase 5C):** Written licensing verification for Indus, Linear A, and Proto-Elamite candidates without unauthorized ingestion.
4. **Sparse-NSB Scaling & Declarative AI-Claim Adapters (Phases 5D–5E):** Sparse frequency-of-frequencies NSB estimator lifting the dense `V <= 1024` cap, plus declarative JSON candidate adapters (zero arbitrary code execution) and matched negative controls for testing LLM-generated claims on synthetic fixtures.
5. **Large-Scale Null Simulation & Independent Replication (Phases 5F–5G):** Moving beyond 5 null trials (where the exact 95% upper bound on FPR is 45.1%) to a preregistered simulation matrix + clean-environment reproduction by external reviewers.
6. **Publication & Open-Source Stewardship:** ALP 2027 methodology paper submission (preliminary deadline April 1, 2027) and building public history/adoption toward a provisional June 2027 JOSS eligibility checkpoint.

## 3. How We Will Know It Worked (Measurable Exit Gates)

- Dense-vs-sparse NSB numerical equivalence within tolerance and memory independent of $V^2$.
- Published false-positive rate uncertainty and statistical power/abstention curves across simulated group sizes, lengths, and search budgets.
- Complete synthetic AI-claim evaluation workflow demonstrated with zero access to restricted corpora.
- Signed independent crosswalk audit memorandum (or documented feasibility/disagreement report) and at least one clean-environment external reproduction receipt.
- Zero violations of the 9-gate historical-evaluation embargo.

## 4. Reconciled Budget Tiers (Zero Shortfall at Minimum Tier)

| Line Item | Minimum (`$8,000`) | Target (`$18,000`) | Scope Difference |
|---|---:|---:|---|
| Independent epigraphic review | $4,000 | $6,000 | Min: focused feasibility/pilot crosswalk audit; Target: 2 full independent reviewers (subject to quotes). |
| Corpus rights & provenance investigation | $500 | $3,500 | Min: initial licensing audit; Target: comprehensive written clearance & provenance package. |
| Statistical engineering (sparse NSB + synthetic adapters) | $2,500 | $4,500 | Min: sparse NSB prototype + core JSON adapter; Target: full matched negative-control suite. |
| Independent statistical replication & null simulations | $1,000 | $2,000 | Min: focused external review; Target: full simulation matrix + clean-environment replication. |
| Publication preparation & ALP 2027 revisions | $0 | $1,500 | Target covers submission/reproducibility prep (Aug 2027 Kyoto travel is outside Jan–Jun). |
| Contingency & reproducibility infrastructure | $0 | $500 | Archival and audit-artifact hosting. |
| **Total** | **$8,000** | **$18,000** | **Every dollar accounted for in both tiers** |

## 5. Failure Modes & Mitigations (Honest Disclosure)

- **Corpus rights refusal or delay:** Keep embargoed corpora blocked, document the refusal transparently, and deliver the full reusable infrastructure on synthetic and openly licensed benchmarks.
- **Epigrapher disagreement or stipend shortfall:** Preserve disagreements explicitly as competing inventory mappings rather than forcing false consensus; obtain quotes before binding commitments.
- **Statistical failure or insufficient power:** Publish the exact applicability envelope and abstention conditions; never weaken thresholds post hoc.
- **Replication failure or ALP/JOSS rejection:** Preserve failed receipts publicly, diagnose and issue a corrected successor release, and return any unspent funds per Manifund terms.
- **Compliance note (pre-acceptance):** Verify Indian income tax, foreign-contribution compliance, and legal-expense eligibility under the Manifund Model C agreement before withdrawing funds, and post mandatory quarterly progress updates every 3 months.
