"""Deterministic synthetic audit-card generation."""

import html
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from indus_eval.calibration import run_calibration_audit
from indus_eval.cv import validate_no_explicit_fold_leakage
from indus_eval.fixtures import leakage_probe_rows, synthetic_cases
from indus_eval.registry import load_registry, registry_sha256
from indus_eval.scoring import score_case

CARD_FILES = ("audit_card.md", "audit_card.html", "audit_card.json")


class OutputDirectoryNotEmptyError(RuntimeError):
    """Raised instead of silently overwriting a prior audit bundle."""


def _ensure_output_target_is_clean(out: Path) -> None:
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise OutputDirectoryNotEmptyError(
            f"output path is not a clean empty directory: {out}; refusing to overwrite artifacts"
        )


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
    _ensure_output_target_is_clean(out)
    card = run_synthetic_audit(seed=seed)
    out.mkdir(parents=True, exist_ok=True)
    payloads = {
        "audit_card.md": render_markdown(card),
        "audit_card.html": render_html(card),
        "audit_card.json": canonical_json(card),
    }
    file_hashes = _write_card_files(out, payloads)
    manifest: dict[str, Any] = {
        "schema_version": "synthetic-audit-manifest/v1",
        "seed": seed,
        "registry_sha256": card["registry_sha256"],
        "file_sha256": file_hashes,
        "bundle_sha256": _bundle_sha256(file_hashes),
    }
    (out / "manifest.json").write_text(canonical_json(manifest), encoding="utf-8")
    return manifest


def _write_card_files(out: Path, payloads: dict[str, str]) -> dict[str, str]:
    file_hashes: dict[str, str] = {}
    for name in CARD_FILES:
        encoded = payloads[name].encode("utf-8")
        (out / name).write_bytes(encoded)
        file_hashes[name] = sha256(encoded).hexdigest()
    return file_hashes


def _bundle_sha256(file_hashes: dict[str, str]) -> str:
    bundle_material = "".join(
        f"{name}\0{file_hashes[name]}\n" for name in sorted(file_hashes)
    ).encode("utf-8")
    return sha256(bundle_material).hexdigest()


def _optional_number(value: float | int | None) -> str:
    return "na" if value is None else f"{float(value):.6f}"


def _markdown_text(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_calibration_markdown(card: dict[str, Any]) -> str:
    """Render the protocol-v2 calibration ladder as deterministic Markdown."""

    lines = [
        "# Synthetic Calibration Audit Card",
        "",
        f"- Schema: `{card['schema_version']}`",
        f"- Scope: `{card['milestone_scope']}`",
        f"- Seed: `{card['seed']}`",
        f"- Registry version: `{card['registry_version']}`",
        f"- Registry SHA-256: `{card['registry_sha256']}`",
        f"- Protocol manifest SHA-256: `{card['protocol_manifest_sha256']}`",
        f"- Run type: `{card['run_type']}`",
        "",
        (
            "| Case | Role | Verdict | Coverage | Order advantage (bits) | Shuffle p | "
            "Gold recovery | Gold denominator | Comparator identity | "
            "Comparator advantage (mean row bits/token) | Effective groups | Canonical rows | "
            "Insufficient evidence |"
        ),
        "|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|",
    ]
    for case in card["cases"]:
        metrics = case["metrics"]
        quality = case["data_quality"]
        comparative = case["comparative_evidence"]
        lines.append(
            (
                "| {case_id} | {role} | {verdict} | {coverage} | {advantage} | "
                "{pvalue} | {gold} | {gold_denominator} | {comparator_id} | "
                "{comparative} | {groups} | {canonical} | {insufficient} |"
            ).format(
                case_id=_markdown_text(case["case_id"]),
                role=_markdown_text(case["case_role"]),
                verdict=_markdown_text(case["verdict"]),
                coverage=_optional_number(metrics["token_coverage"]),
                advantage=_optional_number(metrics["order_advantage_bits"]),
                pvalue=_optional_number(metrics["shuffle_pvalue"]),
                gold=_optional_number(metrics["gold_key_recovery"]),
                gold_denominator=metrics["gold_key_recovery_denominator"],
                comparator_id=_markdown_text(comparative["comparator_key_id"] or "na"),
                comparative=_optional_number(comparative["nll_advantage_bits"]),
                groups=quality["effective_source_group_count"],
                canonical=quality["canonical_evaluation_rows"],
                insufficient=str(case["decision"]["insufficient_evidence"]).lower(),
            )
        )

    lines.extend(["", "## Decision explanations", ""])
    for case in card["cases"]:
        lines.append(
            "- "
            f"`{_markdown_text(case['case_id'])}` — {_markdown_text(case['verdict'])}: "
            f"{_markdown_text(case['decision_explanation'])}"
        )

    lines.extend(
        [
            "",
            "## Mapping recovery and key-induction diagnostics",
            "",
            (
                "Oracle-fixed gold recovery is marked vacuous when the candidate key and "
                "gold key are identical. Induced-key recovery and cross-fold agreement are "
                "diagnostics only, not acceptance gates."
            ),
            "",
        ]
    )
    for case in card["cases"]:
        metrics = case["metrics"]
        stability = case["key_stability_diagnostic"]
        lines.append(
            "- `{case_id}`: oracle self-comparison `{oracle}`; induced fold-key mean gold "
            "recovery {induced} ({matching}/{compared}); initialization agreement {initial}; "
            "optimized agreement {optimized}; optimizer delta {delta}.".format(
                case_id=_markdown_text(case["case_id"]),
                oracle=str(metrics["gold_recovery_vacuous_by_construction"]).lower(),
                induced=_optional_number(stability.get("induced_key_mean_gold_recovery")),
                matching=stability.get("induced_key_gold_matching_sign_assignments", "na"),
                compared=stability.get("induced_key_gold_compared_sign_assignments", "na"),
                initial=_optional_number(
                    stability.get("initialization_mean_pairwise_exact_key_agreement")
                ),
                optimized=_optional_number(stability.get("mean_pairwise_exact_key_agreement")),
                delta=_optional_number(
                    stability.get("optimizer_agreement_delta_over_initialization")
                ),
            )
        )

    decomposition = card["comparator_effect_decomposition"]
    lines.extend(
        [
            "",
            "## Comparator effect decomposition diagnostic",
            "",
            (
                "Diagnostic only, not a gate. The within-shuffle reference estimates the "
                "non-sequential frequency/positional-fit component of this fixed comparator "
                "contrast; subtraction is a heuristic scale check, not an exact causal "
                "decomposition."
            ),
            "",
            (
                "- Positive-case raw comparative effect: "
                f"{_optional_number(decomposition['positive_case_comparative_effect_bits'])}"
            ),
            (
                "- Within-shuffle non-sequential reference effect: "
                f"{_optional_number(decomposition['within_shuffle_nonsequential_reference_effect_bits'])}"
            ),
            (
                "- Positive minus reference (heuristic): "
                f"{_optional_number(decomposition['positive_minus_within_shuffle_reference_heuristic_bits'])}"
            ),
            f"- Interpretation: {_markdown_text(decomposition['interpretation'])}",
        ]
    )

    uncertainty = card["positive_control_uncertainty_diagnostic"]
    lines.extend(
        [
            "",
            "## Positive-control uncertainty diagnostic",
            "",
            (
                "Diagnostic only, not a gate. The frozen verdict uses the point effect; "
                "bootstrap interval crossing means the pass is not uncertainty-robust at "
                "the frozen comparator threshold."
            ),
            "",
            (
                "- Comparator gate threshold: "
                f"{uncertainty['comparator_gate_threshold_bits']:.6f}"
            ),
            (
                "- Positive point effect / margin over gate: "
                f"{_optional_number(uncertainty['positive_point_effect_bits'])} / "
                f"{_optional_number(uncertainty['point_effect_margin_over_gate_bits'])}"
            ),
            (
                "- Bootstrap 2.5-97.5% percentiles: "
                f"{_optional_number(uncertainty['bootstrap_percentile_2_5_bits'])} to "
                f"{_optional_number(uncertainty['bootstrap_percentile_97_5_bits'])}"
            ),
            (
                "- Bootstrap interval crosses gate threshold: "
                f"`{str(uncertainty['bootstrap_interval_crosses_gate_threshold']).lower()}`"
            ),
            f"- Interpretation: {_markdown_text(uncertainty['interpretation'])}",
        ]
    )

    lines.extend(["", "## Comparator and matching limits", ""])
    emitted_notes: set[str] = set()
    for case in card["cases"]:
        for note in case["matching_notes"]:
            if note not in emitted_notes:
                emitted_notes.add(note)
                lines.append(f"- {_markdown_text(note)}")

    lines.extend(
        [
            "",
            "## Data quality and provenance accounting",
            "",
            (
                "Coverage gates use canonical exact-text rows without duplicate-witness "
                "weighting; witness-input coverage diagnostics are retained in the JSON card. "
                "Duplicate witnesses count as provenance evidence, not additional scoring weight."
            ),
            "",
            "| Case | Clean input rows | Witness rows incl. quarantine | Canonical rows | "
            "Exact duplicates removed | Witness rows represented | Extra witness rows | "
            "Quarantined | Quarantine with clean witness | Effective/total groups |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for case in card["cases"]:
        quality = case["data_quality"]
        lines.append(
            "| {case_id} | {clean} | {witness_total} | {canonical} | {dupes} | "
            "{represented} | {extra} | {quarantine} | {quarantine_witness} | "
            "{effective}/{total} |".format(
                case_id=_markdown_text(case["case_id"]),
                clean=quality["clean_primary_input_rows"],
                witness_total=quality["witness_rows_total_including_quarantine"],
                canonical=quality["canonical_evaluation_rows"],
                dupes=quality["exact_duplicate_rows_removed_from_primary"],
                represented=quality["witness_rows_represented_by_canonical_texts"],
                extra=quality["duplicate_witness_rows_beyond_canonical"],
                quarantine=quality["quarantined_rows"],
                quarantine_witness=quality["quarantined_rows_with_clean_exact_text_witness"],
                effective=quality["effective_source_group_count"],
                total=quality["source_groups_total_including_quarantine"],
            )
        )

    lines.extend(
        [
            "",
            "## Statistical resolution and uncertainty",
            "",
            "| Case | Shuffle exceedances/draws | Null resolution | Exceedance-rate upper 95% | "
            "Observed-rate binomial SE | Maximum binomial SE | Comparator point effect | "
            "Bootstrap 2.5-97.5% percentiles | Bootstrap SE/draws |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for case in card["cases"]:
        structural = case["structural_predictability"]
        bootstrap = case["comparative_evidence"]["cluster_bootstrap"]
        bootstrap_interval = (
            "na"
            if bootstrap is None
            else (
                f"{bootstrap['percentile_2_5_bits']:.6f} to "
                f"{bootstrap['percentile_97_5_bits']:.6f}"
            )
        )
        bootstrap_precision = (
            "na"
            if bootstrap is None
            else f"{bootstrap['standard_error_bits']:.6f}/{bootstrap['draws']}"
        )
        shuffle_exceedances = structural["shuffle_null_exceedances"]
        exceedance_text = (
            "na"
            if shuffle_exceedances is None
            else f"{shuffle_exceedances}/{structural['shuffle_draws']}"
        )
        lines.append(
            "| {case_id} | {exceedances} | {resolution} | {upper95} | "
            "{observed_se} | {maximum_se} | {point} | {interval} | {precision} |".format(
                case_id=_markdown_text(case["case_id"]),
                exceedances=exceedance_text,
                resolution=_optional_number(structural["null_resolution"]),
                upper95=_optional_number(structural["shuffle_exceedance_rate_one_sided_upper_95"]),
                observed_se=_optional_number(
                    structural["shuffle_binomial_standard_error_at_observed_rate"]
                ),
                maximum_se=_optional_number(
                    structural["shuffle_maximum_binomial_standard_error"]
                ),
                point=_optional_number(case["comparative_evidence"]["nll_advantage_bits"]),
                interval=bootstrap_interval,
                precision=bootstrap_precision,
            )
        )

    lines.extend(
        [
            "",
            "## Descriptive site-stratified axis",
            "",
            "- Descriptive only: not a mould fallback and not a verdict gate.",
            "",
            "| Case | Site | Effective groups | Canonical rows | Coverage mapped/total | "
            "Comparator advantage (mean row bits/token) |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for case in card["cases"]:
        axis = case["site_holdout_axis"]
        for site in sorted(axis["sites"]):
            site_metrics = axis["sites"][site]
            lines.append(
                "| {case_id} | {site} | {groups} | {canonical} | {mapped}/{total} | "
                "{advantage} |".format(
                    case_id=_markdown_text(case["case_id"]),
                    site=_markdown_text(site),
                    groups=site_metrics["effective_source_group_count"],
                    canonical=site_metrics["canonical_rows"],
                    mapped=site_metrics["coverage_numerator"],
                    total=site_metrics["coverage_denominator"],
                    advantage=_optional_number(site_metrics["comparator_nll_advantage_bits"]),
                )
            )
        lines.append(
            "- `{case_id}` site-axis exclusions: mixed-site source groups "
            "{mixed}; missing-site rows {missing}.".format(
                case_id=_markdown_text(case["case_id"]),
                mixed=axis["mixed_site_source_groups_excluded"],
                missing=axis["missing_site_rows_excluded"],
            )
        )

    receipt = card["zero_overlap_receipt"]
    lines.extend(
        [
            "",
            "## Zero-overlap receipt",
            "",
            f"- Normalization: `{receipt['normalization']}`",
            f"- Pass: `{str(receipt['pass']).lower()}`",
            "",
            f"- Independence interpretation: `{receipt['independence_interpretation']}`",
            "",
            "| Partition pair | Exact overlap count | Pass | Minimum edit distance | "
            "Edit-distance ≤1 pairs | Maximum shared prefix | Shared bigram types |",
            "|---|---:|---|---:|---:|---:|---:|",
        ]
    )
    for pair_name in sorted(receipt["pairs"]):
        pair = receipt["pairs"][pair_name]
        diagnostics = pair["near_neighbor_diagnostics"]
        lines.append(
            f"| `{pair_name}` | {pair['overlap_count']} | {str(pair['pass']).lower()} | "
            f"{diagnostics['minimum_edit_distance']} | "
            f"{diagnostics['edit_distance_at_most_one_pair_count']} | "
            f"{diagnostics['maximum_shared_prefix_length']} | "
            f"{diagnostics['shared_bigram_type_count']} |"
        )

    mutation = card["mutation_receipt"]
    lines.extend(
        [
            "",
            "## Mutation receipt",
            "",
            f"- Mutation: `{mutation['mutation']}`",
            f"- Same artifact rows: `{str(mutation['same_artifact_rows']).lower()}`",
            f"- Same comparator identity: `{str(mutation['same_comparator_identity']).lower()}`",
            f"- Same coverage: `{str(mutation['same_coverage']).lower()}`",
            (
                "- Same sign inventory/token vocabulary: "
                f"`{str(mutation['same_candidate_sign_inventory']).lower()}`/"
                f"`{str(mutation['same_candidate_token_vocabulary']).lower()}`; "
                "no fixed point: "
                f"`{str(mutation['no_fixed_point_mutation']).lower()}`"
            ),
            f"- Correct verdict: `{mutation['correct_verdict']}`",
            f"- Mutated verdict: `{mutation['mutated_verdict']}`",
            (
                "- Mutated metrics: gold recovery "
                f"{_optional_number(mutation['mutated_metrics']['gold_key_recovery'])}; "
                "order advantage "
                f"{_optional_number(mutation['mutated_metrics']['order_advantage_bits'])}; "
                "comparative effect "
                f"{_optional_number(mutation['mutated_metrics']['comparative_effect_size_bits_per_token'])}"
            ),
            (
                "- Equality fields are construction checks, not pipeline evidence: "
                f"`{str(mutation['equality_fields_are_construction_checks_not_pipeline_evidence']).lower()}`"
            ),
            (
                "- Paired comparator-reversed case verdict: "
                f"`{mutation['paired_comparator_reversed_case_verdict']}`"
            ),
            f"- Breaks result: `{str(mutation['breaks_result']).lower()}`",
            f"- Interpretation: {_markdown_text(mutation['interpretation'])}",
            "",
            "## Scope limits",
            "",
            *[f"- {item}" for item in card["scope_limits"]],
            "",
        ]
    )
    return "\n".join(lines)


def render_calibration_html(card: dict[str, Any]) -> str:
    """Render the protocol-v2 calibration ladder as deterministic standalone HTML."""

    rows = []
    for case in card["cases"]:
        metrics = case["metrics"]
        quality = case["data_quality"]
        rows.append(
            "<tr>"
            f"<td>{html.escape(case['case_id'])}</td>"
            f"<td>{html.escape(case['case_role'])}</td>"
            f"<td>{html.escape(case['verdict'])}</td>"
            f"<td>{html.escape(_optional_number(metrics['token_coverage']))}</td>"
            f"<td>{html.escape(_optional_number(metrics['order_advantage_bits']))}</td>"
            f"<td>{html.escape(_optional_number(metrics['shuffle_pvalue']))}</td>"
            f"<td>{html.escape(_optional_number(metrics['gold_key_recovery']))}</td>"
            f"<td>{metrics['gold_key_recovery_denominator']}</td>"
            f"<td>{html.escape(case['comparative_evidence']['comparator_key_id'] or 'na')}</td>"
            "<td>"
            f"{html.escape(_optional_number(case['comparative_evidence']['nll_advantage_bits']))}"
            "</td>"
            f"<td>{quality['effective_source_group_count']}</td>"
            f"<td>{quality['canonical_evaluation_rows']}</td>"
            "</tr>"
        )
    quality_rows: list[str] = []
    for case in card["cases"]:
        quality = case["data_quality"]
        quality_rows.append(
            "<tr>"
            f"<td>{html.escape(case['case_id'])}</td>"
            f"<td>{quality['clean_primary_input_rows']}</td>"
            f"<td>{quality['witness_rows_total_including_quarantine']}</td>"
            f"<td>{quality['canonical_evaluation_rows']}</td>"
            f"<td>{quality['exact_duplicate_rows_removed_from_primary']}</td>"
            f"<td>{quality['witness_rows_represented_by_canonical_texts']}</td>"
            f"<td>{quality['duplicate_witness_rows_beyond_canonical']}</td>"
            f"<td>{quality['quarantined_rows']}</td>"
            f"<td>{quality['quarantined_rows_with_clean_exact_text_witness']}</td>"
            f"<td>{quality['effective_source_group_count']}/"
            f"{quality['source_groups_total_including_quarantine']}</td>"
            "</tr>"
        )
    receipt_rows = []
    for pair_name in sorted(card["zero_overlap_receipt"]["pairs"]):
        pair = card["zero_overlap_receipt"]["pairs"][pair_name]
        diagnostics = pair["near_neighbor_diagnostics"]
        receipt_rows.append(
            "<tr>"
            f"<td>{html.escape(pair_name)}</td>"
            f"<td>{pair['overlap_count']}</td>"
            f"<td>{str(pair['pass']).lower()}</td>"
            f"<td>{diagnostics['minimum_edit_distance']}</td>"
            f"<td>{diagnostics['edit_distance_at_most_one_pair_count']}</td>"
            f"<td>{diagnostics['maximum_shared_prefix_length']}</td>"
            f"<td>{diagnostics['shared_bigram_type_count']}</td>"
            "</tr>"
        )
    explanation_items = "".join(
        "<li>"
        f"<code>{html.escape(case['case_id'])}</code> — "
        f"{html.escape(case['verdict'])}: {html.escape(case['decision_explanation'])}"
        "</li>"
        for case in card["cases"]
    )
    emitted_notes: set[str] = set()
    note_items: list[str] = []
    for case in card["cases"]:
        for note in case["matching_notes"]:
            if note not in emitted_notes:
                emitted_notes.add(note)
                note_items.append(f"<li>{html.escape(note)}</li>")
    site_rows: list[str] = []
    for case in card["cases"]:
        axis = case["site_holdout_axis"]
        for site in sorted(axis["sites"]):
            site_metrics = axis["sites"][site]
            site_rows.append(
                "<tr>"
                f"<td>{html.escape(case['case_id'])}</td>"
                f"<td>{html.escape(site)}</td>"
                f"<td>{site_metrics['effective_source_group_count']}</td>"
                f"<td>{site_metrics['canonical_rows']}</td>"
                f"<td>{site_metrics['coverage_numerator']}/"
                f"{site_metrics['coverage_denominator']}</td>"
                f"<td>{html.escape(_optional_number(site_metrics['comparator_nll_advantage_bits']))}</td>"
                "</tr>"
            )
    uncertainty_rows: list[str] = []
    for case in card["cases"]:
        structural = case["structural_predictability"]
        shuffle_exceedances = structural["shuffle_null_exceedances"]
        shuffle_exceedance_text = (
            "na"
            if shuffle_exceedances is None
            else f"{shuffle_exceedances}/{structural['shuffle_draws']}"
        )
        bootstrap = case["comparative_evidence"]["cluster_bootstrap"]
        interval = "na"
        precision = "na"
        if bootstrap is not None:
            interval = (
                f"{bootstrap['percentile_2_5_bits']:.6f} to "
                f"{bootstrap['percentile_97_5_bits']:.6f}"
            )
            precision = f"{bootstrap['standard_error_bits']:.6f}/{bootstrap['draws']}"
        uncertainty_rows.append(
            "<tr>"
            f"<td>{html.escape(case['case_id'])}</td>"
            f"<td>{html.escape(shuffle_exceedance_text)}</td>"
            f"<td>{html.escape(_optional_number(structural['null_resolution']))}</td>"
            "<td>"
            f"{html.escape(_optional_number(structural['shuffle_exceedance_rate_one_sided_upper_95']))}"
            "</td>"
            "<td>"
            f"{html.escape(_optional_number(structural['shuffle_binomial_standard_error_at_observed_rate']))}"
            "</td>"
            "<td>"
            f"{html.escape(_optional_number(structural['shuffle_maximum_binomial_standard_error']))}"
            "</td>"
            "<td>"
            f"{html.escape(_optional_number(case['comparative_evidence']['nll_advantage_bits']))}"
            "</td>"
            f"<td>{html.escape(interval)}</td>"
            f"<td>{html.escape(precision)}</td>"
            "</tr>"
        )
    mapping_items: list[str] = []
    for case in card["cases"]:
        metrics = case["metrics"]
        stability = case["key_stability_diagnostic"]
        initial_agreement = _optional_number(
            stability.get("initialization_mean_pairwise_exact_key_agreement")
        )
        optimized_agreement = _optional_number(stability.get("mean_pairwise_exact_key_agreement"))
        optimizer_delta = _optional_number(
            stability.get("optimizer_agreement_delta_over_initialization")
        )
        mapping_items.append(
            "<li>"
            f"<code>{html.escape(case['case_id'])}</code>: oracle self-comparison "
            f"<code>{str(metrics['gold_recovery_vacuous_by_construction']).lower()}</code>; "
            "induced fold-key mean gold recovery "
            f"{html.escape(_optional_number(stability.get('induced_key_mean_gold_recovery')))} "
            f"({stability.get('induced_key_gold_matching_sign_assignments', 'na')}/"
            f"{stability.get('induced_key_gold_compared_sign_assignments', 'na')}); "
            "initialization agreement "
            f"{html.escape(initial_agreement)}; "
            "optimized agreement "
            f"{html.escape(optimized_agreement)}; "
            "optimizer delta "
            f"{html.escape(optimizer_delta)}."
            "</li>"
        )
    decomposition = card["comparator_effect_decomposition"]
    decomposition_html = (
        "<p>Diagnostic only, not a gate. The within-shuffle reference estimates the "
        "non-sequential frequency/positional-fit component of this fixed comparator contrast; "
        "subtraction is a heuristic scale check, not an exact causal decomposition.</p>"
        "<ul>"
        "<li>Positive-case raw comparative effect: "
        f"{html.escape(_optional_number(decomposition['positive_case_comparative_effect_bits']))}</li>"
        "<li>Within-shuffle non-sequential reference effect: "
        f"{html.escape(_optional_number(decomposition['within_shuffle_nonsequential_reference_effect_bits']))}</li>"
        "<li>Positive minus reference (heuristic): "
        f"{html.escape(_optional_number(decomposition['positive_minus_within_shuffle_reference_heuristic_bits']))}</li>"
        f"<li>Interpretation: {html.escape(decomposition['interpretation'])}</li>"
        "</ul>"
    )
    uncertainty = card["positive_control_uncertainty_diagnostic"]
    uncertainty_html = (
        "<p>Diagnostic only, not a gate. The frozen verdict uses the point effect; "
        "bootstrap interval crossing means the pass is not uncertainty-robust at the "
        "frozen comparator threshold.</p>"
        "<ul>"
        "<li>Comparator gate threshold: "
        f"{uncertainty['comparator_gate_threshold_bits']:.6f}</li>"
        "<li>Positive point effect / margin over gate: "
        f"{html.escape(_optional_number(uncertainty['positive_point_effect_bits']))} / "
        f"{html.escape(_optional_number(uncertainty['point_effect_margin_over_gate_bits']))}</li>"
        "<li>Bootstrap 2.5-97.5% percentiles: "
        f"{html.escape(_optional_number(uncertainty['bootstrap_percentile_2_5_bits']))} to "
        f"{html.escape(_optional_number(uncertainty['bootstrap_percentile_97_5_bits']))}</li>"
        "<li>Bootstrap interval crosses gate threshold: "
        f"<code>{str(uncertainty['bootstrap_interval_crosses_gate_threshold']).lower()}</code></li>"
        f"<li>Interpretation: {html.escape(uncertainty['interpretation'])}</li>"
        "</ul>"
    )
    mutation = card["mutation_receipt"]
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Synthetic Calibration Audit Card</title></head>
<body>
<h1>Synthetic Calibration Audit Card</h1>
<p>Scope: <code>{html.escape(card["milestone_scope"])}</code>; seed: <code>{card["seed"]}</code></p>
<p>Registry SHA-256: <code>{card["registry_sha256"]}</code></p>
<p>Protocol manifest SHA-256: <code>{card["protocol_manifest_sha256"]}</code>;
run type: <code>{html.escape(card["run_type"])}</code></p>
<table>
<thead><tr><th>Case</th><th>Role</th><th>Verdict</th><th>Coverage</th><th>Order advantage</th>
<th>Shuffle p</th><th>Gold recovery</th><th>Gold denominator</th><th>Comparator identity</th>
<th>Comparator advantage</th><th>Effective groups</th><th>Canonical rows</th></tr></thead>
<tbody>{"".join(rows)}</tbody>
</table>
<h2>Data quality and provenance accounting</h2>
<p>Coverage gates use canonical exact-text rows without duplicate-witness weighting;
witness-input coverage diagnostics are retained in the JSON card. Duplicate witnesses count
as provenance evidence, not additional scoring weight.</p>
<table><thead><tr><th>Case</th><th>Clean input rows</th><th>Witness rows incl. quarantine</th>
<th>Canonical rows</th><th>Exact duplicates removed</th><th>Witness rows represented</th>
<th>Extra witness rows</th><th>Quarantined</th><th>Quarantine with clean witness</th>
<th>Effective/total groups</th></tr></thead>
<tbody>{"".join(quality_rows)}</tbody></table>
<h2>Zero-overlap receipt</h2>
<table><thead><tr><th>Partition pair</th><th>Overlap count</th><th>Pass</th>
<th>Minimum edit distance</th><th>Edit-distance ≤1 pairs</th><th>Maximum shared prefix</th>
<th>Shared bigram types</th></tr></thead>
<tbody>{"".join(receipt_rows)}</tbody></table>
<h2>Decision explanations</h2>
<ul>{explanation_items}</ul>
<h2>Mapping recovery and key-induction diagnostics</h2>
<p>Oracle-fixed gold recovery is marked vacuous when candidate and gold keys are identical.
Induced-key recovery and cross-fold agreement are diagnostics only, not acceptance gates.</p>
<ul>{"".join(mapping_items)}</ul>
<h2>Comparator effect decomposition diagnostic</h2>
{decomposition_html}
<h2>Positive-control uncertainty diagnostic</h2>
{uncertainty_html}
<h2>Comparator and matching limits</h2>
<ul>{"".join(note_items)}</ul>
<h2>Statistical resolution and uncertainty</h2>
<table><thead><tr><th>Case</th><th>Shuffle exceedances/draws</th><th>Null resolution</th>
<th>Exceedance-rate upper 95%</th><th>Observed-rate binomial SE</th><th>Maximum binomial SE</th>
<th>Comparator point effect</th>
<th>Bootstrap 2.5-97.5% percentiles</th><th>Bootstrap SE/draws</th></tr></thead>
<tbody>{"".join(uncertainty_rows)}</tbody></table>
<h2>Descriptive site-stratified axis</h2>
<p>Descriptive only: not a mould fallback and not a verdict gate.</p>
<table><thead><tr><th>Case</th><th>Site</th><th>Effective groups</th><th>Canonical rows</th>
<th>Coverage mapped/total</th><th>Comparator advantage</th></tr></thead>
<tbody>{"".join(site_rows)}</tbody></table>
<h2>Mutation receipt</h2>
<ul>
<li>Mutation: <code>{html.escape(mutation["mutation"])}</code></li>
<li>Same artifact rows: <code>{str(mutation["same_artifact_rows"]).lower()}</code>;
same comparator identity: <code>{str(mutation["same_comparator_identity"]).lower()}</code></li>
<li>Same sign inventory/token vocabulary:
<code>{str(mutation["same_candidate_sign_inventory"]).lower()}</code>/<code>{str(mutation["same_candidate_token_vocabulary"]).lower()}</code>;
no fixed point: <code>{str(mutation["no_fixed_point_mutation"]).lower()}</code></li>
<li>Correct verdict: <code>{html.escape(mutation["correct_verdict"])}</code></li>
<li>Mutated verdict: <code>{html.escape(mutation["mutated_verdict"])}</code></li>
<li>Mutated metrics: gold recovery
<code>{html.escape(_optional_number(mutation["mutated_metrics"]["gold_key_recovery"]))}</code>;
order advantage
<code>{html.escape(_optional_number(mutation["mutated_metrics"]["order_advantage_bits"]))}</code>;
comparative effect
<code>{html.escape(_optional_number(mutation["mutated_metrics"]["comparative_effect_size_bits_per_token"]))}</code></li>
<li>Equality fields are construction checks, not pipeline evidence:
<code>{str(mutation["equality_fields_are_construction_checks_not_pipeline_evidence"]).lower()}</code></li>
<li>Paired comparator-reversed case verdict:
<code>{html.escape(mutation["paired_comparator_reversed_case_verdict"])}</code></li>
<li>Breaks result: <code>{str(mutation["breaks_result"]).lower()}</code></li>
<li>Interpretation: {html.escape(mutation["interpretation"])}</li>
</ul>
<h2>Scope limits</h2>
<ul>{"".join(f"<li>{html.escape(item)}</li>" for item in card["scope_limits"])}</ul>
<p>This closed-world synthetic calibration card is harness-validation evidence only.</p>
</body>
</html>
"""


def write_calibration_audit_bundle(out_dir: Path | str, *, seed: int) -> dict[str, Any]:
    """Write deterministic protocol-v2 calibration cards and return their manifest."""

    out = Path(out_dir)
    _ensure_output_target_is_clean(out)
    card = run_calibration_audit(seed=seed)
    out.mkdir(parents=True, exist_ok=True)
    payloads = {
        "audit_card.md": render_calibration_markdown(card),
        "audit_card.html": render_calibration_html(card),
        "audit_card.json": canonical_json(card),
    }
    file_hashes = _write_card_files(out, payloads)
    manifest: dict[str, Any] = {
        "schema_version": "calibration-audit-manifest/v2",
        "seed": seed,
        "registry_sha256": card["registry_sha256"],
        "case_count": card["case_count"],
        "protocol_manifest_sha256": card["protocol_manifest_sha256"],
        "run_type": card["run_type"],
        "zero_overlap_pass": card["zero_overlap_receipt"]["pass"],
        "mutation_breaks_result": card["mutation_receipt"]["breaks_result"],
        "file_sha256": file_hashes,
        "bundle_sha256": _bundle_sha256(file_hashes),
    }
    (out / "manifest.json").write_text(canonical_json(manifest), encoding="utf-8")
    return manifest
