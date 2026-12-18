---
title: 'indus-decipherment-eval: A Pre-Registered, Fail-Closed Neutral Referee Harness for Computational Script-Decipherment Claims'
tags:
  - Python
  - computational linguistics
  - epigraphy
  - reproducibility
  - statistical evaluation
  - ancient languages
authors:
  - name: Sanjay Bhargava
    affiliation: 1
affiliations:
  - name: Independent Researcher, Dharamshala, India
    index: 1
date: 17 June 2027
bibliography: ../papers/alp2027/references.bib
---

<!-- DRAFT SKELETON FOR JOSS SUBMISSION (PROVISIONAL ELIGIBILITY CHECKPOINT: JUNE 17, 2027 — REQUIRES SUSTAINED PUBLIC DEV HISTORY, EXTERNAL FEEDBACK, AND DISTINCT SCOPE FROM ALP 2027) -->

# Summary

`indus-decipherment-eval` is an offline-first, deterministic Python evaluation harness for auditing computational claims about short-inscription ancient scripts. Rather than proposing a decipherment key, the package implements a cryptographically frozen confirmatory referee that separates exploratory hypothesis search from held-out evaluation. It enforces transitive source-group clustering (over source document identifiers and identical full-document text) prior to prefix truncation or reference-sequence perturbation, reference-fitted vocabularies, group-clustered BCa confidence intervals against a fixed block-8 permutation comparator, exact within-line permutation order advantage, bounded-mean betting e-processes under online e-BH multiplicity control, and a six-gate rights, provenance, and file-size preflight.

# Statement of Need

Computational arguments over short ancient inscriptions—most visibly the Indus Valley script (mean length roughly 3.7–4.5 signs)—frequently conflate key search with confirmatory evaluation. When the same pipeline selects corpora, tunes hyperparameters, tests repeated candidate sign mappings, and evaluates duplicate records as independent observations, false positives become difficult to detect. Epigraphers, historical linguists, and NLP researchers lack a lightweight, reproducible, license-auditing software referee that fails closed when a corpus has insufficient post-split evaluation groups, non-compliant licensing, or unigram-only signal.

# State of the Field

Prior computational studies of short scripts have focused on entropic or structural comparisons [@rao2009entropic; @sproat2014statistical] or ad-hoc decipherment pipelines without standardized negative-control suites, transitive source-group clustering, or sequential multiplicity bounds. `indus-decipherment-eval` complements open corpus resources such as MTAAC [@chiarcos2018mtaac], UD Vedic [@hellwig2020treebank], UD Akkadian RIAO [@luukko2020akkadian], and LIST [@kase2024list] by providing a frozen, repeatable evaluation layer with machine-verifiable bundle digests (`manifest.json`) and a key-free variable-alphabet structural diagnostic module (`phase4/structural.py`).

# Software Design

The package runs deterministically offline under pinned Python 3.11 dependencies (`uv run --offline --frozen`) with strict static typing (`mypy`), linting (`ruff`), and 160 automated tests at 92.21% branch coverage. Core components include:

- **Frozen protocol gates (`registry/registry_v3.yaml`, `registry/protocol_manifest_v2.json`):** Cryptographic SHA-256 verification before any scoring executes.
- **Confirmatory referee (`indus_eval.v3_cli`, `indus_eval.empirical.cli`, `indus_eval.phase4.cli`):** Requires four simultaneous criteria against a fixed block-8 permutation comparator (`G >= 32` independent evaluation groups, clustered BCa lower bound `> 0.25` bits/token, exact within-line order advantage `>= 0.35` bits/token, and betting e-value `E >= 40` under online e-BH) to emit `supported`.
- **Six-gate rights & provenance preflight (`indus_eval.phase4.preflight`):** Enforces explicit OSI/CC licensing (hard-blocking `CC-BY-NC`), pinned provenance, a `<= 20 MiB` vendored file guard, mutation tests verifying invariance across blocked CoNLL-U/CDLI-CoNLL annotation columns and extra JSONL metadata fields, explicit reconciliation of preflight vs. post-split group-floor abstention, and a frozen pre-empirical Indus gate.
- **Structural-only diagnostics (`indus_eval.phase4.structural`):** Key-free held-out bigram gain and finite-alphabet NSB entropy [@nemenman2002entropy] for arbitrary sign inventories (`V <= 1024`), hardcoded to `not_applicable_structural_only`.

# Research Impact and Calibration

With thresholds pre-registered on OSF (`10.17605/OSF.IO/ZGH5M`) prior to Tier-2 implementation, `indus-decipherment-eval` achieves zero observed false positives across five tested synthetic negative controls (including bounded `B = 1000` swap-search attacks) and a real Japanese cross-language decoy, while known-answer positives (Sumerian Ur III, Vedic Sanskrit, and a bounded 2,500-inscription Roman Latin subset) pass `supported`—holding even after removing post-truncation reference-prefix overlaps—and decline monotonically under 50% and 75% reference-sequence random-token corruption. Skewed epigraphic splits (Akkadian RIAO, `5/6` preflight gates, `26` eval groups) fail closed to `inconclusive`, and non-compliant corpora (`igcyr_v0_3_greek`, `proto_elamite_cdli`) fail closed at preflight.

# AI Usage Disclosure

The human author designed the statistical protocol, pre-registration freeze, verification gates, corpus-rights policy, and experimental conclusions. Generative AI coding and writing assistants were used during development for software scaffolding, refactoring, test-case generation, and documentation editing; every statistical calculation, SHA-256 digest, citation, and software test was independently verified by the author via deterministic offline execution.

# References
