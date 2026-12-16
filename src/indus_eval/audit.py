"""Deterministic synthetic audit-card generation."""

import html
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from indus_eval.cv import validate_no_explicit_fold_leakage
from indus_eval.fixtures import leakage_probe_rows, synthetic_cases
from indus_eval.registry import load_registry, registry_sha256
from indus_eval.scoring import score_case

CARD_FILES = ("audit_card.md", "audit_card.html", "audit_card.json")


def run_synthetic_audit(*, seed: int, leakage_probe: bool = False) -> dict[str, Any]:
    """Run the closed four-case audit or trigger the fail-closed leakage probe."""

    registry = load_registry()
    if leakage_probe:
        # This must raise before any key scoring, artifact serialization, or output write.
        validate_no_explicit_fold_leakage(leakage_probe_rows())
        raise AssertionError("leakage probe unexpectedly passed validation")

    cases = [score_case(case, registry=registry, seed=seed) for case in synthetic_cases()]
    return {
        "schema_version": "synthetic-audit-card/v1",
        "milestone_scope": "isolated_synthetic_only",
        "seed": seed,
        "registry_version": registry["registry_version"],
        "registry_sha256": registry_sha256(),
        "case_count": len(cases),
        "cases": cases,
        "scope_limits": [
            "no real corpus ingestion",
            "no published Indus key scoring",
            "no external adapters",
            "no network access",
            "synthetic results are harness-validation evidence only",
        ],
        "leakage_guard": {
            "mode": "fail_closed_before_scoring",
            "probe_case_excluded_from_card": True,
        },
    }


def render_markdown(card: dict[str, Any]) -> str:
    lines = [
        "# Synthetic Decipherment Audit Card",
        "",
        f"- Schema: `{card['schema_version']}`",
        f"- Scope: `{card['milestone_scope']}`",
        f"- Seed: `{card['seed']}`",
        f"- Registry version: `{card['registry_version']}`",
        f"- Registry SHA-256: `{card['registry_sha256']}`",
        "",
        (
            "| Case | Role | Verdict | Coverage | Order advantage (bits) | Shuffle p | "
            "Key agreement | Exact duplicates removed | Quarantined |"
        ),
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for case in card["cases"]:
        metrics = case["metrics"]
        quality = case["data_quality"]
        lines.append(
            (
                "| {case_id} | {role} | {verdict} | {coverage:.6f} | "
                "{advantage:.6f} | {pvalue:.6f} | {agreement:.6f} | "
                "{dupes} | {quarantine} |"
            ).format(
                case_id=case["case_id"],
                role=case["case_role"],
                verdict=case["verdict"],
                coverage=metrics["token_coverage"],
                advantage=metrics["order_advantage_bits"],
                pvalue=metrics["shuffle_pvalue"],
                agreement=metrics["cross_fold_key_agreement"],
                dupes=quality["exact_duplicate_rows_removed"],
                quarantine=quality["quarantined_rows"],
            )
        )
    lines.extend(
        [
            "",
            "## Scope limits",
            "",
            *[f"- {item}" for item in card["scope_limits"]],
            "",
            "## Leakage guard",
            "",
            (
                "Explicit cross-fold mould or exact-text leakage raises `LeakageError` "
                "before scoring. The deliberate leakage probe is not a scored row in this card."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def render_html(card: dict[str, Any]) -> str:
    rows = []
    for case in card["cases"]:
        metrics = case["metrics"]
        rows.append(
            "<tr>"
            f"<td>{html.escape(case['case_id'])}</td>"
            f"<td>{html.escape(case['case_role'])}</td>"
            f"<td>{html.escape(case['verdict'])}</td>"
            f"<td>{metrics['token_coverage']:.6f}</td>"
            f"<td>{metrics['order_advantage_bits']:.6f}</td>"
            f"<td>{metrics['shuffle_pvalue']:.6f}</td>"
            f"<td>{metrics['cross_fold_key_agreement']:.6f}</td>"
            "</tr>"
        )
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Synthetic Decipherment Audit Card</title></head>
<body>
<h1>Synthetic Decipherment Audit Card</h1>
<p>Scope: <code>{html.escape(card["milestone_scope"])}</code>; seed: <code>{card["seed"]}</code></p>
<p>Registry SHA-256: <code>{card["registry_sha256"]}</code></p>
<table>
<thead><tr><th>Case</th><th>Role</th><th>Verdict</th><th>Coverage</th><th>Order advantage</th>
<th>Shuffle p</th><th>Key agreement</th></tr></thead>
<tbody>{"".join(rows)}</tbody>
</table>
<p>This closed-world synthetic card is harness-validation evidence only.</p>
</body>
</html>
"""


def canonical_json(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write_audit_bundle(out_dir: Path | str, *, seed: int) -> dict[str, Any]:
    """Write deterministic Markdown/HTML/JSON cards and return their manifest."""

    out = Path(out_dir)
    card = run_synthetic_audit(seed=seed)
    out.mkdir(parents=True, exist_ok=True)
    payloads = {
        "audit_card.md": render_markdown(card),
        "audit_card.html": render_html(card),
        "audit_card.json": canonical_json(card),
    }
    file_hashes: dict[str, str] = {}
    for name in CARD_FILES:
        encoded = payloads[name].encode("utf-8")
        (out / name).write_bytes(encoded)
        file_hashes[name] = sha256(encoded).hexdigest()

    bundle_material = "".join(
        f"{name}\0{file_hashes[name]}\n" for name in sorted(file_hashes)
    ).encode("utf-8")
    manifest: dict[str, Any] = {
        "schema_version": "synthetic-audit-manifest/v1",
        "seed": seed,
        "registry_sha256": card["registry_sha256"],
        "file_sha256": file_hashes,
        "bundle_sha256": sha256(bundle_material).hexdigest(),
    }
    (out / "manifest.json").write_text(canonical_json(manifest), encoding="utf-8")
    return manifest
