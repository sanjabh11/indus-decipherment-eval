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

<!-- DRAFT SKELETON FOR JOSS SUBMISSION (ELIGIBLE POST-JUNE 17, 2027 AFTER 6-MONTH PUBLIC DEV HISTORY) -->

# Summary

`indus-decipherment-eval` is an offline-first, deterministic Python evaluation harness for auditing computational claims about undeciphered short-inscription scripts. Rather than proposing a decipherment key, the package implements a cryptographically frozen confirmatory referee that separates exploratory hypothesis search from held-out evaluation. It enforces transitive source-group clustering prior to prefix truncation or noise injection, reference-fitted vocabularies, group-clustered BCa confidence intervals, exact within-line permutation order advantage, bounded-mean betting e-processes under online e-BH multiplicity control, and a six-gate rights and anti-NonCommercial preflight.

# Statement of Need

Computational arguments over short ancient inscriptions—most visibly the Indus Valley script (mean length roughly 3.7–4.5 signs)—frequently conflate key search with confirmatory testing. When the same pipeline selects corpora, tunes hyperparameters, tests hundreds of candidate sign mappings, and evaluates duplicate seals as independent observations, false positives become routine. Epigraphers, historical linguists, and NLP researchers lack a lightweight, reproducible, license-auditing software referee that fails closed when a corpus has insufficient independent groups, non-compliant licensing, or unigram-only signal.

# State of the Field

Prior computational studies of short scripts have focused on entropic or structural comparisons [@rao2009entropic; @sproat2014statistical] or ad-hoc decipherment pipelines without standardized negative-control suites, transitive seal clustering, or sequential multiplicity bounds. `indus-decipherment-eval` complements corpus resources such as MTAAC [@chiarcos2018mtaac], UD Vedic [@hellwig2020treebank], UD Akkadian RIAO [@luukko2020akkadian], and LIST [@kase2024list] by providing a frozen, repeatable evaluation layer with machine-verifiable bundle digests (`manifest.json`) and a key-free variable-alphabet structural diagnostic module (`phase4/structural.py`).

# Software Design

The package runs deterministically offline under pinned Python 3.11 dependencies (`uv run --offline --frozen`) with strict static typing (`mypy`), linting (`ruff`), and 159 automated tests at 92.10% branch coverage. Core components include:

- **Frozen protocol gates (`registry/registry_v3.yaml`, `registry/protocol_manifest_v2.json`):** Cryptographic SHA-256 verification before any scoring executes.
- **Confirmatory referee (`indus_eval.v3_cli`, `indus_eval.empirical.cli`, `indus_eval.phase4.cli`):** Requires four simultaneous criteria (`G >= 32` independent evaluation groups, clustered BCa lower bound `> 0.25` bits/token, exact within-line order advantage `>= 0.35` bits/token, and betting e-value `E >= 40` under online e-BH) to emit `supported`.
- **Six-gate rights & leakage preflight (`indus_eval.phase4.preflight`):** Enforces explicit OSI/CC licensing (hard-blocking `CC-BY-NC`), pinned provenance, a `<= 20 MiB` vendored file guard, mutation tests verifying zero linguistic-annotation leakage, and a frozen pre-empirical Indus gate.
- **Structural-only diagnostics (`indus_eval.phase4.structural`):** Key-free held-out bigram gain and finite-alphabet NSB entropy [@nemenman2002entropy] for arbitrary sign inventories (`V <= 1024`), hardcoded to `not_applicable_structural_only`.

# Research Impact and Calibration

Pre-registered on OSF (`10.17605/OSF.IO/ZGH5M`) prior to blind Tier-2 evaluation, `indus-decipherment-eval` achieves zero false positives across five synthetic negative controls (including `B = 1000` swap-search attacks) and a real Japanese decoy, while cleanly identifying known positives (Sumerian Ur III, Vedic Sanskrit, Roman Latin epigraphy) and failing closed on skewed epigraphic splits (Akkadian RIAO at 26 groups) and non-compliant corpora (`igcyr_v0_3_greek`, `proto_elamite_cdli`).

# AI Usage Disclosure

The human author designed the statistical protocol, pre-registration freeze, verification gates, corpus-rights policy, and experimental conclusions. Generative AI coding and writing assistants were used during development for software scaffolding, refactoring, test-case generation, and documentation editing; every statistical calculation, SHA-256 digest, citation, and software test was independently verified by the author via deterministic offline execution.

# References
