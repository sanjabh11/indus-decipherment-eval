# Contributing to `indus-decipherment-eval`

Contributions—bug reports, rights-cleared corpus parsers, statistical diagnostics, and documentation improvements—are welcome via GitHub issues and pull requests.

## Non-Negotiable Protocol Invariants

Before opening a pull request, confirm that none of the frozen protocol anchors have been altered:

1. **Frozen Protocol Files:** Do not modify `registry/protocol_manifest_v2.json`, `registry/registry_v3.yaml`, `registry/empirical_v3b.yaml`, `pyproject.toml`, `uv.lock`, or `src/indus_eval/__init__.py` without a versioned protocol amendment.
2. **Non-Regression Golden Hashes:** `v1`, `v2`, `v3`, and `3B` CLI outputs (`--seed 42`) must remain byte-identical.
3. **Rights & Anti-NC Policy:** Never commit `CC BY-NC` / `NonCommercial` corpora, unlicensed datasets, files larger than `20 MiB`, or unverified Indus script corpora (`M77`, `ICIT`, `ECIT`, `CISI`, `mayig`). Every vendored corpus must sit in its own subdirectory with an upstream `LICENSE` file and a verified SHA-256 entry in `LICENSE_MANIFEST.json`.
4. **Zero Annotation Leakage:** Corpus parsers must read only document/line identifiers and surface tokens, verified by a mutation test proving that modifying linguistic/morphological/editorial columns leaves parsed outputs byte-identical.

## Local Verification Checklist

Run the full offline suite before submitting a pull request:

```bash
uv run --offline --frozen ruff check .
uv run --offline --frozen mypy src/
uv run --offline --frozen python -m indus_eval.empirical.cli gate
uv run --offline --frozen python -m indus_eval.phase4.cli preflight
uv run --offline --frozen pytest --cov=indus_eval --cov-branch
```

All checks must pass with zero lint/type errors and `>= 85%` branch coverage.

## Reporting Issues & Seeking Support

- Open a GitHub issue with the exact CLI command, `--seed` value, Python version, and full traceback.
- For rights-clearance questions on candidate epigraphic corpora, include the upstream repository/DOI URL and verbatim license text.
