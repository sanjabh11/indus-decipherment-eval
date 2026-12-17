# Why AI Decipherment Claims Fail Basic Negative Controls—And How a Frozen Referee Fixes It

Every few months, a new computational claim announces that an undeciphered ancient script—most often the Indus Valley script—has finally been cracked. In late November 2026, an AI-assisted preprint claimed to read 150 Indus signs as Old Tamil. Within days, independent replication tests exposed a familiar structural failure: the paper's main scoring test rewarded gibberish and negative controls, exact picture matches favored Sanskrit (+17.9) over Tamil (+12.4) with roughly 70% of Tamil's apparent edge coming from loose sound-alike matches, and the 150 signs covered 86.2% of sign occurrences—less than the 89.5% baseline of simply taking the 150 most frequent signs.

This pattern is not unique to one author or one language family. For twenty years, statistical debates over short ancient inscriptions (Indus texts average roughly 3.7 to 4.5 signs) have suffered from the same engineering flaw: **the pipeline that searches for a sign-to-sound key is also the pipeline that grades it.** When the same researcher chooses the corpus slice, tunes smoothing hyperparameters, tries hundreds of sign swaps, and reports unadjusted scores across duplicate seals or shared moulds, almost any plausible language hypothesis can be coaxed into looking significant.

The field does not need another AI decipherment claim. It needs a **neutral, pre-registered, fail-closed referee**.

## Separating Search from Verification

Over the past several months, I built and open-sourced [`indus-decipherment-eval`](https://github.com/sanjabh11/indus-decipherment-eval) (MIT license, `v0.3.1`), an offline-first, deterministic evaluation harness designed for one narrow, testable job: given a proposed sign-to-token key and a rights-cleared corpus, decide mechanically whether held-out predictive gain exceeds pre-registered thresholds—or fail closed to `inconclusive` or `unsupported`.

Before scoring any unseen historical corpora, the statistical protocol (`registry_v3.yaml`, SHA-256 `e1a3692e...`) was frozen and pre-registered on the Open Science Framework ([DOI `10.17605/OSF.IO/ZGH5M`](https://osf.io/zgh5m)), alongside a Zenodo archive (`10.5281/zenodo.25331629`) and Software Heritage snapshot.

To earn a `supported` verdict, a candidate mapping must clear **four gates simultaneously**:

1. **Leak-free group floor ($G \ge 32$):** Inscriptions are clustered into transitive connected components over document stems, findspots, and identical sequences *before* prefix truncation or noise injection. Duplicate seals and multi-line royal inscriptions cannot masquerade as independent samples. If fewer than 32 independent evaluation groups remain, the referee abstains (`inconclusive`).
2. **Clustered BCa lower bound ($> 0.25$ bits/token):** Evaluated across 4,096 group-clustered bootstrap resamples (fixed seed 42), using vocabularies fitted strictly on the reference partition.
3. **Exact within-line order advantage ($\ge 0.35$ bits/token):** Observed held-out loss must beat the exact expected loss under within-line token permutations, blocking bag-of-signs unigram illusions.
4. **Multiplicity-safe e-value ($E \ge 40$):** A bounded-mean betting e-process under online e-BH ($\alpha = 0.05$) defends against sequential key-search and swap-budget overfitting ($B \in \{10, 100, 1000\}$).

Alongside the statistical gates, a **six-gate rights preflight** enforces explicit open licensing (hard-blocking `CC-BY-NC` / NonCommercial and unlicensed datasets), pinned commit or checksum provenance, a 20 MiB vendored file guard, and mutation tests proving that parsers read only surface tokens with zero linguistic-annotation leakage.

## What Happened Under Blind Calibration

Running the frozen harness offline (`uv run --offline --frozen`, 159 tests at 92.10% branch coverage) across synthetic attacks, Tier-1 controls, and pre-registered blind Tier-2 epigraphic corpora produced three clear lessons:

- **Zero false positives on decoys and swap-search attacks:** On the six-case synthetic ladder, the positive control passes (`1.9895` bits/tok, $E = 1.13 \times 10^8$), while all five negative controls fail cleanly. Notably, a `shuffle` control that mimics unigram frequencies (`0.5339` bits/tok, BCa lower bound `0.3326 > 0.25`) is caught immediately by its negative order advantage (`-0.1927`) and low e-value ($E = 6.60 < 40$). Even under adversarial swap-search attacks up to $B = 1000$, tuning inflation (`+0.2855`) collapses on held-out data (`-0.0641`, $E = 3.78$). On real text, a Japanese cross-language decoy (`99` groups) scores `-0.0034` bits/tok ($E = 0.55$, `unsupported`).
- **Known ancient languages pass—and degrade honestly under noise:** Under locked thresholds with zero post-hoc tuning, Sumerian Ur III administrative tablets (`74` groups, `4.3814`, $E = 1.35 \times 10^5$), Vedic Sanskrit (`84` groups, `1.8747`, $E = 118.80$), and a deterministic 2,500-inscription Roman Latin epigraphy subset from LIST v1.2 (`315` groups, `2.9662`, $E = 2.43 \times 10^{15}$) all resolve to `supported` and degrade monotonically under 50% and 75% key-substitution noise.
- **Fail-closed abstention catches hidden epigraphic pitfalls:** Neo-Assyrian Akkadian royal inscriptions (`ud_akkadian_riao`) yield a high raw point effect (`4.4612` bits/tok), yet transitive clustering reveals a single 517-sentence royal inscription cluster that drops independent evaluation groups to `26` ($< 32$). The referee abstains honestly as `inconclusive`. Likewise, two Tier-2 candidates—Greek `igcyr_v0_3_greek` (`CC-BY-NC-4.0`) and `proto_elamite_cdli` (1,330 `.eps` vector glyphs with zero ATF transliterations)—were blocked mechanically before ingestion rather than silently patched.

## What Has Not Been Done Yet (And Why That Matters)

**No Indus Valley corpus (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`) or published Indus decipherment key has been ingested or scored.** They remain hard-blocked inside `phase4/preflight.py`.

Scoring an Indus hypothesis before securing explicit corpus rights and an independently audited sign-list crosswalk would repeat the exact shortcuts this harness was built to eliminate. The next phase is therefore governance and scholarly infrastructure—not more hyperparameter tuning: securing lawful open-corpus clearance, funding independent epigrapher sign-crosswalk verification, scaling the key-free structural NSB estimator beyond $V = 1024$ signs, and submitting the methodology for peer review at ACL 2027's Workshop on Ancient Language Processing (ALP 2027) and JOSS.

Anyone proposing a computational decipherment—human or AI-assisted—can run the referee offline today against public historical benchmarks and inspect every hash, seed, and abstention gate: [`github.com/sanjabh11/indus-decipherment-eval`](https://github.com/sanjabh11/indus-decipherment-eval).
