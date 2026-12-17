# indus-decipherment-eval

Deterministic computational-epigraphy evaluation harness.

This branch preserves the original **isolated synthetic v1 milestone** and adds a
**protocol-v2 synthetic calibration candidate** for local review:

- deterministic synthetic audit and calibration cases only;
- no real corpus ingestion;
- no published Indus decipherment keys;
- no external adapters or network access;
- deliberate split/provenance leakage probes that fail closed before scoring.

The preserved v1 synthetic audit command is:

```bash
uv run python -m indus_eval.cli audit-synthetic --out artifacts/synthetic-run --seed 42
```

The protocol-v2 calibration command is:

```bash
uv run python -m indus_eval.cli audit-calibration --out artifacts/calibration-run --seed 42
```

Both commands write `audit_card.md`, `audit_card.html`, `audit_card.json`, and
`manifest.json` into the selected clean output directory. Outputs are byte-stable
for fixed input code, registry, runtime, and seed: they contain no wall-clock
timestamps or local paths.
Protocol v2 additionally verifies the registry and protocol-manifest freeze chain
before scoring. See `docs/CALIBRATION_PROTOCOL_V2.md` for scope, limitations, and
exploratory-run disclosure.
