# Repository Agent Rules

- Keep this repository deterministic, offline-first, and license-clean.
- Do not ingest proprietary or restricted ICIT/ECIT text, CISI plate scans, credentials, or local absolute paths.
- Do not enable external corpus adapters without an explicit user request and a licensing review.
- Synthetic milestone outputs must not be represented as evidence about the actual Indus script or any published decipherment key.
- Preserve exact-text deduplication and mould/site grouped splitting invariants. Leakage detection must fail closed.
- Use `uv run pytest` for tests, `uv run ruff check .` for lint, and `uv run mypy src/` for typing.
