# indus-decipherment-eval

Deterministic computational-epigraphy evaluation harness.

This commit intentionally implements only the **isolated synthetic milestone**:

- four deterministic synthetic audit cases;
- no real corpus ingestion;
- no published Indus decipherment keys;
- no external adapters or network access;
- a deliberate cross-fold leakage probe that fails closed before scoring.

The canonical synthetic audit command is:

```bash
uv run python -m indus_eval.cli audit-synthetic --out artifacts/synthetic-run --seed 42
```

The command writes `audit_card.md`, `audit_card.html`, `audit_card.json`, and
`manifest.json` into the selected output directory. Outputs are byte-stable for
a fixed seed and registry: they contain no wall-clock timestamps or local paths.
