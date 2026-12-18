# indus-decipherment-eval

[![CI](https://github.com/sanjabh11/indus-decipherment-eval/actions/workflows/ci.yml/badge.svg)](https://github.com/sanjayb/indus-decipherment-eval/actions/workflows/ci.yml)

Deterministic, offline-first **pre-registered neutral referee** for evaluating computational script-decipherment claims, designed to contrast independent, fail-closed verification against self-graded proponent pipelines.

## Installation & Quick Verification

Requires Python `3.11` (see `.python-version`) and [`uv`](https://docs.astral.sh/uv/):

```bash
uv sync --frozen
uv run --offline --frozen ruff check .
uv run --offline --frozen mypy src/
uv run --offline --frozen python -m indus_eval.empirical.cli gate
uv run --offline --frozen python -m indus_eval.phase4.cli preflight
uv run --offline --frozen pytest --cov=indus_eval --cov-branch
```

## Verified CLI Entrypoints (`uv run --offline --frozen`)

All commands emit canonical, byte-identical bundles (`audit_card.json`, `audit_card.md`, `manifest.json`, plus `audit_card.html` / `sign_evidence.jsonl` / Croissant / EpiDoc / LaTeX tables where applicable) into a clean output directory:

| Protocol | Command (`--seed 42`) | Verified `bundle_sha256` |
|---|---|---|
| **v1 Synthetic** | `uv run --offline --frozen python -m indus_eval.cli audit-synthetic --seed 42 --out artifacts/v1` | `686d1aa20e6ddd26be53f572cdcf466bf74cc0bb2dde15b161b8fce6ef66d679` |
| **v2 Calibration** | `uv run --offline --frozen python -m indus_eval.cli audit-calibration --seed 42 --out artifacts/v2` | `000757d0c589db4232813c7ea41632e09d4f45862373ddf88e03500a4309b94c` |
| **v3 Full Grid** | `uv run --offline --frozen python -m indus_eval.v3_cli audit-calibration-v3 --seed 42 --full-grid --search-sweep --diagnostics --out artifacts/v3` | `55eece7d965e294fa32de551cdcc970a42ca7809300a4b802cf8b9acc1237125` |
| **3B Empirical (Tier 1)** | `uv run --offline --frozen python -m indus_eval.empirical.cli audit-empirical --seed 42 --out artifacts/empirical` | `6898fbe711e91016b507d30cd0f28cdcaeeae52f437e3e5b900c6c6c36cd9ff0` |
| **3B Gate** | `uv run --offline --frozen python -m indus_eval.empirical.cli gate` | Verifies `registry_v3.yaml` (`e1a3692e...`), `empirical_v3b.yaml`, and `LICENSE_MANIFEST.json` |
| **Phase 4 Preflight** | `uv run --offline --frozen python -m indus_eval.phase4.cli preflight` | Verifies 6-gate rights, anti-NC blocks, `phase4_catalog.yaml` (`7250dbfa...`), Akkadian reconciliation (`5/6`), and frozen Indus gate |
| **Phase 4 Held-Out Tier 2** | `uv run --offline --frozen python -m indus_eval.phase4.cli audit-phase4 --seed 42 --out artifacts/phase4_wave12` | Held-out oracle-key calibration (`ud_sanskrit_vedic`, `ud_akkadian_riao`, `list_v1_2_latin`) |

See [docs/EXECUTION_STATUS_V020.md](docs/EXECUTION_STATUS_V020.md), [docs/PHASE4_PREREGISTRATION_PLAN.md](docs/PHASE4_PREREGISTRATION_PLAN.md), [docs/phase5/CLAIM_LEDGER.md](docs/phase5/CLAIM_LEDGER.md), and [docs/phase5/INDUS_GATE_POLICY.md](docs/phase5/INDUS_GATE_POLICY.md) for the boundary between the frozen Stage 1 specification ([docs/REGISTERED_REPORT_STAGE1_V3.md](docs/REGISTERED_REPORT_STAGE1_V3.md)), executed empirical runs, and the Phase 5 Indus hard gate.

## License Boundary & Empirical Portfolio

Repository source code (`src/indus_eval/`, `tests/`) is **MIT-licensed** (`160` tests passing, `92.21%` branch coverage, `>= 85%` gate; `0` ruff and `mypy src/` issues across `32` source files). Vendored empirical datasets are strictly segregated under `data/empirical/<corpus_id>/` (Tier 1) and `data/phase4/<corpus_id>/` (Tier 2) with upstream `LICENSE` files and SHA-256 manifests (zero `-NC` or restricted corpora).

### Tier-1 Empirical Calibration Proof (`v0.2.0`, `data/empirical/`)

| Corpus | Typology | License | Realized Outcome (`--seed 42`) |
|---|---|---|---|
| `ur3_mtaac_manual` | Ur III Sumerian admin (`371` tablets) | `CC0-1.0` | `supported` (`74` eval groups, `0–75%` noise) |
| `ur3_mtaac_etcsri` | Ur III royal inscriptions (secondary) | `CC0-1.0` | `inconclusive` (`28` eval groups `< 32` threshold) |
| `egyptian_pc` | Pre-Coptic Egyptian (`dev` split) | `CC-BY-SA-4.0` | `inconclusive` (`20` eval groups `< 32` threshold) |
| `classical_chinese_kyoto` | Classical Chinese (`dev` split, book-grouped) | `CC-BY-SA-4.0` | `inconclusive` (`1` eval group `< 32` threshold) |
| `japanese_pud` | Cross-language unrelated decoy (`1,000` sents) | `CC-BY-SA-3.0` | `unsupported` (`99` eval groups, `0` false positives) |
| `cattle_brands` | Non-linguistic ownership marks | `MISSING` | `preflight_blocked` (missing GitHub `LICENSE`, fail-closed) |

### Tier-2 Held-Out Oracle Calibration (`v0.3.0`, `data/phase4/`, Pre-Registered OSF `10.17605/OSF.IO/ZGH5M`)

Executed under frozen `registry_v3.yaml` thresholds with zero post-hoc tuning (`lower_bca > 0.25`, `order_advantage >= 0.35`, `E >= 40`, `min_groups >= 32`) using identity surface mappings against deterministic block-8 comparator keys (post-truncation reference-prefix overlap sensitivity also holds: `78` Vedic groups and `269` Latin groups remain `supported`):

| Corpus | Typology | License | Eval Groups | Effect (bits/tok) | 95% BCa | Order Adv | E-value | Verdict |
|---|---|---|---:|---:|---|---:|---:|---|
| `ud_sanskrit_vedic` | Vedic Sanskrit (`dev` + `test`) | `CC-BY-SA-4.0` | 84 | 1.8747 | `[1.4527, 2.3844]` | 0.8181 | 118.80 | `supported` (50%/75% noise → `inconclusive`) |
| `ud_akkadian_riao` | Neo-Assyrian royal inscriptions (`test`) | `CC-BY-SA-3.0` | 26 | 4.4612 | `insufficient_groups` | 2.6320 | NA | `inconclusive` (`< 32` groups after clustering) |
| `list_v1_2_latin` | Roman epigraphic inscriptions (`2,500` subset) | `CC-BY-4.0` | 315 | 2.9662 | `[2.6418, 3.3431]` | 0.8369 | `2.43e+15` | `supported` (monotonic under 50%/75% noise) |
| `igcyr_v0_3_greek` | Greek epigraphy (Cyrenaica) | `CC-BY-NC-4.0` | — | — | — | — | — | `preflight_blocked` (`noncommercial_license_forbidden`) |
| `proto_elamite_cdli` | Proto-Elamite (`cdli-gh/proto-elamite_data`) | `CC-BY-4.0` | — | — | — | — | — | `preflight_blocked` (`glyph_eps_only_no_atf_text`) |

An isolated variable-alphabet structural-only diagnostics module (`src/indus_eval/phase4/structural.py`) computes key-free held-out within-script bigram gain and finite-alphabet NSB entropy for sign inventories exceeding 32 symbols (`confirmatory_verdict: "not_applicable_structural_only"`).

## AI-Assistance Disclosure

In accordance with JOSS and ACL transparency norms, the human maintainer owns the architecture, statistical design, protocol freeze decisions, and verification gates. AI coding assistants (Codex, Antigravity, Gemini) were used for implementation drafting, refactoring, and test generation under independent read-only adversarial review and mechanical verification.

## NOT VERIFIED / Scope Boundary

- **Zero Indus Script Scoring:** No Indus corpora (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`) or published Indus decipherment keys have been ingested or scored.
- **Oracle Calibration Only:** Empirical positives establish harness sensitivity on known languages; they do not demonstrate blind decipherment of an undeciphered script.
- **Archival Provenance:** `v0.2.0` is archived on Zenodo (DOI: `10.5281/zenodo.25331629`), Software Heritage (`swh:1:rev:d1ad3c78d11c07aa1a7229283bd52a351e4c9284`, dir `swh:1:dir:fdb1833e6e610a77bb385f43eb476aabc65bc5e2`, visit `2026-12-17T14:07:45Z`), and OSF Registries Stage 1 Open-Ended Registration (`zgh5m`, DOI `10.17605/OSF.IO/ZGH5M`, registered `2026-12-17T15:39Z`). Phase 4 Wave 1+2 held-out oracle calibration is tagged `v0.3.0`.
