# indus-decipherment-eval

Deterministic, offline-first **pre-registered neutral referee** for evaluating computational script-decipherment claims (contrasting independent, fail-closed verification against self-graded proponent pipelines).

## Verified CLI Entrypoints (`uv run --offline --frozen`)

All commands emit canonical, byte-identical bundles (`audit_card.json`, `audit_card.md`, `audit_card.html`, `manifest.json`, plus `sign_evidence.jsonl` in v3/3B and Croissant/Tasks/EpiDoc/tables in 3B) into a clean output directory:

| Protocol | Command (`--seed 42`) | Verified `bundle_sha256` |
|---|---|---|
| **v1 Synthetic** | `uv run --offline --frozen python -m indus_eval.cli audit-synthetic --seed 42 --out artifacts/v1` | `686d1aa20e6ddd26be53f572cdcf466bf74cc0bb2dde15b161b8fce6ef66d679` |
| **v2 Calibration** | `uv run --offline --frozen python -m indus_eval.cli audit-calibration --seed 42 --out artifacts/v2` | `000757d0c589db4232813c7ea41632e09d4f45862373ddf88e03500a4309b94c` |
| **v3 Full Grid** | `uv run --offline --frozen python -m indus_eval.v3_cli audit-calibration-v3 --seed 42 --full-grid --search-sweep --diagnostics --out artifacts/v3` | `55eece7d965e294fa32de551cdcc970a42ca7809300a4b802cf8b9acc1237125` |
| **3B Empirical** | `uv run --offline --frozen python -m indus_eval.empirical.cli audit-empirical --seed 42 --out artifacts/empirical` | `6898fbe711e91016b507d30cd0f28cdcaeeae52f437e3e5b900c6c6c36cd9ff0` |
| **3B Gate** | `uv run --offline --frozen python -m indus_eval.empirical.cli gate` | Verifies `registry_v3.yaml` (`e1a3692e...`), `empirical_v3b.yaml`, and `LICENSE_MANIFEST.json` |

See [docs/EXECUTION_STATUS_V020.md](docs/EXECUTION_STATUS_V020.md) for the boundary between completed `v0.2.0` empirical calibration proof and the unseen Stage 1 Registered Report target ([docs/REGISTERED_REPORT_STAGE1_V3.md](docs/REGISTERED_REPORT_STAGE1_V3.md)).

## License Boundary & Empirical Portfolio

Repository source code (`src/indus_eval/`, `tests/`) is **MIT-licensed**. Vendored empirical datasets are strictly segregated under `data/empirical/<corpus_id>/` with their upstream `LICENSE` files and tracked in `data/empirical/LICENSE_MANIFEST.json` (zero `-NC` or restricted corpora):

| Component / Corpus | Typology | License | Realized Outcome (`--seed 42`) |
|---|---|---|---|
| Repository source & tests | Evaluation harness code | `MIT` | `147` tests passing (`93.66%` combined / `>= 85%` branch coverage) |
| `ur3_mtaac_manual` | Ur III Sumerian admin (`371` tablets) | `CC0-1.0` | `supported` (`74` eval groups, `0–75%` noise) |
| `ur3_mtaac_etcsri` | Ur III royal inscriptions (secondary) | `CC0-1.0` | `inconclusive` (`28` eval groups `< 32` threshold) |
| `egyptian_pc` | Pre-Coptic Egyptian (`dev` split) | `CC-BY-SA-4.0` | `inconclusive` (`20` eval groups `< 32` threshold) |
| `classical_chinese_kyoto` | Classical Chinese (`dev` split, book-grouped) | `CC-BY-SA-4.0` | `inconclusive` (`1` eval group `< 32` threshold) |
| `japanese_pud` | Cross-language unrelated decoy (`1,000` sents) | `CC-BY-SA-3.0` | `unsupported` (`99` eval groups, `0` false positives) |
| `cattle_brands` | Non-linguistic ownership marks | `MISSING` | `preflight_blocked` (missing GitHub `LICENSE`, fail-closed) |

`ur3_mtaac_etcsri`, `egyptian_pc`, and `classical_chinese_kyoto` resolve honestly to `inconclusive` because document-level transitive splitting leaves fewer than `32` independent evaluation groups under the frozen `min_groups >= 32` gate.

## AI-Assistance Disclosure

In accordance with JOSS transparency norms, the human maintainer owns the architecture, statistical design, protocol freeze decisions, and verification gates. Codex and Antigravity AI coding assistants were used for implementation drafting, refactoring, and test generation under independent read-only adversarial review and mechanical verification.

## NOT VERIFIED / Scope Boundary

- **Zero Indus Script Scoring:** No Indus corpora (`M77`, `ICIT`, `ECIT`, `CISI`) or published Indus decipherment keys have been ingested or scored.
- **Oracle Calibration Only:** Empirical positives establish harness sensitivity on known languages; they do not demonstrate blind decipherment of an undeciphered script.
- **External Provenance & Pending Scope:** Tier-2 corpora in `registry/corpus_catalog_v3b.yaml` are declarative stubs only; `v0.2.0` is archived on Zenodo (DOI: `10.5281/zenodo.25331629`), Software Heritage (`swh:1:rev:d1ad3c78d11c07aa1a7229283bd52a351e4c9284`, dir `swh:1:dir:fdb1833e6e610a77bb385f43eb476aabc65bc5e2`, visit `2026-12-17T14:07:45Z`), and OSF Registries Stage 1 Open-Ended Registration (`zgh5m`, DOI: `10.17605/OSF.IO/ZGH5M`, registered `2026-12-17T15:39Z`).
