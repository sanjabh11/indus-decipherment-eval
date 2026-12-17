# Public Proof Note — Ready-to-Post Distribution Pack

Use this pack alongside `docs/public/neutral_referee_note.md` (your ~950-word flagship essay). Every number below is verified against `v0.3.1` (`--seed 42`) and the public Dec 3, 2026 replication report.

---

## 1. LinkedIn Post (~210 words)

Every few months, a new computational or AI claim announces that the Indus Valley script has been deciphered. In late November 2026, an AI-assisted preprint claimed to read 150 Indus signs as Old Tamil—only for independent replication tests days later to show the main test rewarded gibberish, exact picture matches favored Sanskrit over Tamil, and the 150 signs covered 86.2% of occurrences (below the 89.5% baseline of simply taking the 150 most frequent signs).

The real bottleneck in ancient-script research isn't a shortage of hypotheses. It's that the same pipeline searching for a sign-to-sound key is also grading itself—without negative controls, duplicate-seal clustering, or multiplicity control.

So instead of publishing another decipherment claim, I built and open-sourced `indus-decipherment-eval` (MIT, v0.3.1): an offline-first, pre-registered, fail-closed neutral referee.

Before touching unseen Tier-2 corpora, I froze the statistical rules on OSF (DOI: 10.17605/OSF.IO/ZGH5M). Under locked thresholds:
- Zero false positives across 5 synthetic negative controls (including 1,000-swap search attacks) and a Japanese cross-language decoy.
- Known positives—Sumerian Ur III, Vedic Sanskrit, and Roman Latin epigraphy—pass and degrade monotonically under key noise.
- Neo-Assyrian Akkadian fails closed to `inconclusive` once transitive clustering reveals only 26 independent groups (< 32 floor).
- Zero unverified Indus corpora have been scored; they remain hard-blocked until lawful rights and independent sign crosswalks exist.

Full note & code: https://github.com/sanjabh11/indus-decipherment-eval

---

## 2. X / Twitter Thread (4 Posts)

**Post 1/4**
Every few months, an AI or statistical paper claims to crack the Indus Valley script—and collapses days later under basic negative controls.

The problem isn't a shortage of hypotheses. It's that the same pipeline searching for a key also grades it.

I built an open-source, pre-registered, fail-closed neutral referee to fix that: https://github.com/sanjabh11/indus-decipherment-eval

**Post 2/4**
To pass `indus-decipherment-eval` (v0.3.1, MIT), a proposed sign-to-token key must clear 4 locked gates simultaneously (OSF Stage 1 DOI: 10.17605/OSF.IO/ZGH5M):
- >= 32 independent transitive source groups (no duplicate-seal leakage)
- Clustered BCa lower bound > 0.25 bits/tok
- Exact within-line order advantage >= 0.35 bits/tok (blocks bag-of-signs illusions)
- Multiplicity-safe e-value >= 40 under online e-BH

**Post 3/4**
Blind Tier-2 calibration under locked thresholds (zero post-hoc tuning, 159 tests, 92.1% branch coverage):
- 0 false positives across 5 synthetic attacks (up to B=1000 swap-search) + Japanese decoy
- Sumerian Ur III, Vedic Sanskrit, and Roman Latin (LIST v1.2) pass and degrade monotonically with noise
- Akkadian RIAO fails closed (`inconclusive`) at 26 groups; CC-BY-NC Greek & glyph-only Proto-Elamite block at preflight

**Post 4/4**
Important scope boundary: zero Indus corpora (`M77`/`ICIT`/`ECIT`/`CISI`/`mayig`) have been ingested or scored. They stay hard-blocked in preflight until lawful rights clearance and independent epigrapher sign crosswalks are documented.

Neutrality only works if the referee refuses to take shortcuts. Full methodology note + reproducible CLI in the repo.

---

## 3. GitHub Discussions / Substack Title & Subtitle

- **Title:** Why AI Decipherment Claims Fail Basic Negative Controls—And How a Frozen Referee Fixes It
- **Subtitle:** Building a pre-registered, fail-closed evaluation harness for short ancient inscriptions (with blind calibration across Sumerian, Vedic Sanskrit, Akkadian, and Roman Latin—and zero shortcuts on the Indus script).
- **Body:** Copy directly from `docs/public/neutral_referee_note.md`.
