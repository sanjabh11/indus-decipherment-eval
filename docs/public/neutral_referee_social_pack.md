# Public Proof Note — Ready-to-Post Distribution Pack (Audit-Reconciled)

Use this pack alongside `docs/public/neutral_referee_note.md`. Every number and scope boundary below is reconciled against the post-audit codebase (`160 passed`, `92.21%` branch coverage, `--seed 42`).

## 1. LinkedIn Post (~205 words)

Computational claims announcing that an undeciphered ancient script—most often the Indus Valley script—has been cracked appear regularly. A recurring methodological defect undermines many automated pipelines on short inscriptions: the same system that searches for a sign-to-sound key also selects the evaluation slice, tunes hyperparameters, and grades itself without negative controls or multiplicity adjustment.

Instead of publishing another decipherment claim, I built and open-sourced `indus-decipherment-eval` (MIT): an offline-first, pre-registered, fail-closed evaluation harness.

Before Tier-2 known-answer calibration, the statistical thresholds were frozen on OSF (DOI: 10.17605/OSF.IO/ZGH5M). Under locked thresholds against a fixed block-8 permutation comparator:
- Zero observed false positives across 5 tested synthetic negative controls (including bounded B=1000 swap-search) and a Japanese cross-language decoy.
- Known-answer Sumerian Ur III, Vedic Sanskrit, and Roman Latin (bounded 2,500-inscription LIST v1.2 subset) controls pass `supported`—and remain `supported` even after dropping all post-truncation reference-prefix overlaps—while their effects decline as 50% and 75% of reference sequences are replaced with random tokens.
- Neo-Assyrian Akkadian fails closed to `inconclusive` at 26 evaluation groups (< 32 floor); CC-BY-NC Greek and glyph-only Proto-Elamite block at preflight.
- Zero unverified Indus corpora (`M77`/`ICIT`/`ECIT`/`CISI`/`mayig`) have been ingested or scored.

Code & full note: https://github.com/sanjabh11/indus-decipherment-eval

## 2. X / Twitter Thread (4 Posts)

**Post 1/4**
Computational claims to have deciphered short ancient scripts keep stumbling on the same methodological flaw: the pipeline searching for a sign-to-sound key is also grading itself.

I built an open-source, pre-registered, fail-closed referee harness to separate search from verification: https://github.com/sanjabh11/indus-decipherment-eval

**Post 2/4**
To earn `supported` under frozen `v3` thresholds (OSF Stage 1 DOI: 10.17605/OSF.IO/ZGH5M), a candidate mapping must clear 4 gates against a fixed block-8 permutation comparator:
- >= 32 independent source-clustered eval groups
- Clustered BCa lower bound > 0.25 bits/tok
- Exact within-line order advantage >= 0.35 bits/tok
- Betting e-value >= 40 under online e-BH

**Post 3/4**
Pre-registered locked-threshold Tier-2 known-answer calibration (zero post-hoc threshold tuning; 160 tests, 92.2% branch coverage):
- 0 observed false positives across 5 tested synthetic controls (up to B=1000 swap-search) + Japanese decoy
- Vedic Sanskrit & Roman Latin (2,500-record LIST v1.2 subset) pass `supported` (and hold after post-truncation prefix-overlap removal), declining under 50%/75% reference-sequence random-token corruption
- Akkadian RIAO fails closed (`inconclusive`, 26 groups); CC-BY-NC Greek & glyph-only Proto-Elamite block at preflight

**Post 4/4**
Strict scope boundary: zero Indus corpora (`M77`/`ICIT`/`ECIT`/`CISI`/`mayig`) or published Indus keys have been ingested or scored. They stay hard-blocked until independent epigrapher sign crosswalks and written corpus rights exist.

Full methodology note & reproducible offline CLI in the repo.

## 3. GitHub Discussions / Substack Title & Subtitle

- **Title:** Why Computational Decipherment Claims Fail Basic Negative Controls—And How a Frozen Referee Helps
- **Subtitle:** Building a pre-registered, fail-closed evaluation harness for short ancient inscriptions—with known-answer calibration across Sumerian, Vedic Sanskrit, Akkadian, and Roman Latin, and a hard embargo on unverified Indus corpora.
- **Body:** Copy directly from `docs/public/neutral_referee_note.md`.
