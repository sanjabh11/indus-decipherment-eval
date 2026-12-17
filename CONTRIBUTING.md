# Contributing to `indus-decipherment-eval`

## Core Invariants
1. **Offline-First & Deterministic:** All `pytest`, `ruff`, `mypy`, and CLI `audit-*` commands must run offline with deterministic outputs and byte-identical bundle hashes.
2. **License Segregation & Anti-NC Policy:** Never ingest `CC BY-NC`, `CC BY-NC-SA`, or unlicensed corpora. Keep each vendored empirical dataset isolated under `data/empirical/<corpus_id>/` with its upstream `LICENSE` file and an updated `data/empirical/LICENSE_MANIFEST.json`.
3. **Zero Proprietary / Restricted Texts:** Do not commit ICIT, ECIT, CISI plate scans, credentials, or local absolute paths.
4. **Frozen Protocol Preservation:** Never mutate frozen v1, v2, or v3 protocol registries (`registry/registry_v3.yaml`) or golden bundles when adding new empirical adapters.
5. **Zero Annotation Leakage:** Empirical parsers (`src/indus_eval/empirical/parsers.py`) must extract only document/line IDs and surface `FORM` tokens; morphological and syntactic annotations are strictly blocked.

## Verification Before Any Pull Request
```bash
uv run --offline --frozen ruff check .
uv run --offline --frozen mypy src/
uv run --offline --frozen pytest --cov=indus_eval --cov-branch
uv run --offline --frozen python -m indus_eval.empirical.cli gate
```
