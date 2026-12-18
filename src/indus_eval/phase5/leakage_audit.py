"""Post-transformation leakage audit for sign-mapping, normalization, and truncation."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..empirical.engine import (
    PartitionedCorpus,
    apply_target_truncation,
    evaluate_empirical_corpus,
    fit_reference_vocabulary,
    transitive_split,
)
from ..empirical.parsers import EmpiricalRecord
from ..phase4.parsers import load_phase4_corpus
from ..phase4.preflight import PHASE4_DATA_DIR, run_phase4_preflight


def audit_post_transformation_overlap(
    records: Sequence[EmpiricalRecord],
    transform: Callable[[tuple[str, ...]], tuple[str, ...]],
    *,
    seed: int = 42,
    label: str = "custom",
) -> dict[str, Any]:
    """Detect duplicate-group contamination emerging after sign-mapping or normalization."""
    part = transitive_split(tuple(records), seed=seed)
    pre_ref = {r.tokens for r in part.reference}
    pre_overlaps = sum(1 for r in part.evaluation if r.tokens in pre_ref)

    post_ref = {transform(r.tokens) for r in part.reference}
    leaked_docs = [
        r.doc_id for r in part.evaluation if transform(r.tokens) in post_ref
    ]
    n_eval = len(part.evaluation)
    return {
        "label": label,
        "eval_groups": n_eval,
        "pre_transform_overlaps": pre_overlaps,
        "post_transform_overlaps": len(leaked_docs),
        "post_transform_overlap_rate": round(len(leaked_docs) / n_eval, 6) if n_eval else 0.0,
        "leaked_doc_sample": leaked_docs[:5],
        "leakage_detected": len(leaked_docs) > 0,
    }


def _filtered_truncated_partition(
    part: PartitionedCorpus, *, seed: int,
) -> tuple[PartitionedCorpus, dict[str, Any]]:
    """Keep source groups and fitted inputs fixed while filtering scored representations."""
    truncated, _ = apply_target_truncation(part.evaluation, seed=seed)
    vocab = fit_reference_vocabulary(part.reference)

    def encoded(record: EmpiricalRecord) -> tuple[int, ...]:
        return tuple(vocab.get(token, len(vocab)) for token in record.tokens)

    ref_tokens = {row.tokens for row in part.reference}
    ref_keys = {encoded(row) for row in part.reference}
    tune_keys = {encoded(row) for row in part.tuning}
    blocked_keys = ref_keys | tune_keys
    colliding = [row for row in truncated if encoded(row) in blocked_keys]
    retained = tuple(row for row in truncated if row.tokens and encoded(row) not in blocked_keys)
    scored_keys = [encoded(row) for row in retained]
    scored_lineage = json.dumps(
        [(row.doc_id, row.line_id, key) for row, key in zip(retained, scored_keys, strict=True)],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    fitted_docs = {row.doc_id for row in (*part.reference, *part.tuning)}
    return replace(part, evaluation=retained), {
        "post_truncation_exact_overlaps": sum(row.tokens in ref_tokens for row in truncated),
        "post_truncation_encoded_reference_overlaps": sum(
            encoded(row) in ref_keys for row in truncated
        ),
        "post_truncation_encoded_tuning_overlaps": sum(
            encoded(row) in tune_keys for row in truncated
        ),
        "dropped_groups": len(truncated) - len(retained),
        "colliding_doc_sample": [row.doc_id for row in colliding[:5]],
        "post_filter_eval_groups": len(retained),
        "post_filter_overlaps": sum(key in blocked_keys for key in scored_keys),
        "post_filter_source_overlap": any(row.doc_id in fitted_docs for row in retained),
        "post_filter_unique_doc_ids": len({row.doc_id for row in retained}) == len(retained),
        "evaluation_sha256": hashlib.sha256(scored_lineage).hexdigest(),
    }


def _filter_clean(row: dict[str, Any]) -> bool:
    return bool(
        row["post_filter_overlaps"] == 0
        and not row["post_filter_source_overlap"]
        and row["post_filter_unique_doc_ids"]
        and row["post_filter_eval_groups"] >= 32
    )


def run_post_transformation_leakage_audit(
    *,
    seed: int = 42,
    data_dir: Path = PHASE4_DATA_DIR,
) -> dict[str, Any]:
    """Run synthetic leakage checks and rescore the pinned Latin control only."""
    preflight = run_phase4_preflight(data_dir=data_dir)
    eligible = {
        row["corpus_id"] for row in preflight["corpora"]
        if row["status"] == "ingested" and not row["structural_only"]
        and row["gates_passed"] == row["gates_total"]
    }
    corpora = ("ud_sanskrit_vedic", "list_v1_2_latin")
    if not set(corpora) <= eligible:
        raise ValueError("Phase 5E requires both pinned Tier-2 controls to pass preflight")
    # 1. Synthetic collapsed-mapping canary: distinct surface forms map to identical canonical key.
    canary_records = [
        EmpiricalRecord("canary", f"doc_{i}", "1", (f"s{i}", f"t{i % 2}", "end"))
        for i in range(40)
    ]
    def collapsed_map(tokens: tuple[str, ...]) -> tuple[str, ...]:
        return tuple("CANON" if token.startswith("s") else token for token in tokens)

    canary_res = audit_post_transformation_overlap(
        canary_records, collapsed_map, seed=seed, label="collapsed_mapping_canary"
    )

    # 2. Tier-2 corpora: identity normalization + post-truncation exact-overlap resolution.
    tier2_rows: list[dict[str, Any]] = []
    latin_rescore_verified = False
    for cid in corpora:
        recs = load_phase4_corpus(cid, data_dir)
        norm_res = audit_post_transformation_overlap(
            recs, lambda toks: tuple(t.lower() for t in toks), seed=seed, label=f"{cid}_lowercase"
        )
        part = transitive_split(recs, seed=seed)
        filtered, prevention = _filtered_truncated_partition(part, seed=seed)
        row = {
            "corpus_id": cid,
            "eval_groups": len(part.evaluation),
            "post_lowercase_overlaps": norm_res["post_transform_overlaps"],
            **prevention,
        }
        if cid == "list_v1_2_latin" and _filter_clean(row):
            # Its exact truncated rows are already materialized; do not truncate again.
            decision, _ = evaluate_empirical_corpus(
                filtered, noise_pct=0, truncate_target=False, seed=seed,
            )
            fit_preserved = (
                filtered.reference is part.reference and filtered.tuning is part.tuning
            )
            latin_rescore_verified = (
                decision["groups"] == row["post_filter_eval_groups"]
                and decision["status"] in {"supported", "unsupported", "inconclusive"}
                and fit_preserved
            )
            row["filtered_rescore"] = {
                "scope": "exploratory_same_split_known_language_oracle",
                "pretruncated_input": True,
                "groups": decision["groups"],
                "status": decision["status"],
                "effect": decision["effect"],
                "order_advantage": decision["order_advantage"],
                "e": decision["e"],
                "bca": decision["bca"],
                "reference_and_tuning_preserved": fit_preserved,
            }
        tier2_rows.append(row)

    tier2_lowercase_clean = all(r["post_lowercase_overlaps"] == 0 for r in tier2_rows)
    tier2_truncation_resolved = all(_filter_clean(row) for row in tier2_rows)

    return {
        "seed": seed,
        "canary": canary_res,
        "tier2": tier2_rows,
        "tier2_lowercase_clean": tier2_lowercase_clean,
        "tier2_truncation_resolved": tier2_truncation_resolved,
        "latin_rescore_verified": latin_rescore_verified,
        "passed": bool(
            canary_res["leakage_detected"]
            and tier2_lowercase_clean
            and tier2_truncation_resolved
            and latin_rescore_verified
        ),
    }
