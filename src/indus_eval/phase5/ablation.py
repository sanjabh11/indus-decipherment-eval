"""Paired exploratory comparison of full v3 and BCa-only grouped holdout."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from ..v3_data import IDENTITY, WRONG_KEY, Rows, sample
from ..v3_power import evaluate
from ..v3_stats import interval_with_reason
from .search_control import run_symmetric_search_control
from .slot_grammar import generate_slot_grammar_corpus

_VERDICTS = ("supported", "unsupported", "inconclusive")


def _plain_bca_decision(ci: Sequence[float] | None) -> str:
    if ci is not None and ci[0] > 0.25:
        return "supported"
    if ci is not None and ci[1] <= 0.25:
        return "unsupported"
    return "inconclusive"


def plain_grouped_holdout_decision(d: ArrayLike, *, seed: int = 42) -> str:
    """Plain grouped-holdout evaluator: BCa > 0.25 only (no order or e-BH gates)."""
    arr = np.asarray(d, dtype=np.float64)
    ci, _ = interval_with_reason(arr, seed=seed)
    return _plain_bca_decision(ci)


def _fixed_pair(
    ref: Rows,
    evaluation: Rows,
    *,
    case: str,
    role: str,
    seed: int,
    lineage: Any,
) -> dict[str, Any]:
    full = evaluate(ref, evaluation, IDENTITY, WRONG_KEY, seed=seed)
    return {
        "seed": seed,
        "case": case,
        "role": role,
        "groups": full["groups"],
        "split_lineage": lineage,
        "selection": "fixed_keys",
        "candidate_unique_proposals": 0,
        "comparator_unique_proposals": 0,
        "plain_status": _plain_bca_decision(full["bca"]),
        "full_status": full["status"],
        "effect_bits": full["effect"],
        "bca": full["bca"],
        "order_advantage": full["order_advantage"],
        "e_value": full["e"],
    }


def _seed_pairs(seed: int, search_budget: int) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for label, family, groups, noise, role in (
        ("shuffle", "shuffle", 64, 0, "false_key"),
        ("decoy", "decoy", 64, 0, "false_key"),
        ("positive_g64_n0", "positive", 64, 0, "true_key"),
        ("positive_g96_n25", "positive", 96, 25, "true_key"),
    ):
        ref, _, evaluation, meta = sample(seed, groups, 0, noise, case=family)
        cases.append(
            _fixed_pair(
                ref, evaluation, case=label, role=role, seed=seed,
                lineage=meta["lineage_sha256"],
            )
        )

    ref, evaluation, meta = generate_slot_grammar_corpus(n_ref=512, n_eval=64, seed=seed)
    cases.append(
        _fixed_pair(
            ref, evaluation, case="slot_grammar_sigil", role="false_key", seed=seed,
            lineage=meta,
        )
    )

    search = run_symmetric_search_control(budgets=(search_budget,), groups=64, seed=seed)
    selected = search["rows"][0]
    cases.append(
        {
            "seed": seed,
            "case": "shuffle_symmetric_search",
            "role": "false_key",
            "groups": selected["held_out_groups"],
            "split_lineage": search["split_lineage_sha256"],
            "selection": search["proposal_scheme"],
            "candidate_unique_proposals": selected["candidate_unique_proposals"],
            "comparator_unique_proposals": selected["comparator_unique_proposals"],
            "proposal_prefix_sha256": selected["proposal_prefix_sha256"],
            "candidate_key_sha256": selected["candidate_key_sha256"],
            "comparator_key_sha256": selected["comparator_key_sha256"],
            "plain_status": _plain_bca_decision(selected["held_out_bca"]),
            "full_status": selected["status"],
            "effect_bits": selected["held_out_effect_bits"],
            "bca": selected["held_out_bca"],
            "order_advantage": selected["held_out_order_advantage"],
            "e_value": selected["held_out_e"],
        }
    )
    return cases


def _count_verdicts(cases: list[dict[str, Any]], method: str) -> dict[str, int]:
    counts: Counter[str] = Counter(row[f"{method}_status"] for row in cases)
    if counts.keys() - set(_VERDICTS):
        raise ValueError(f"unknown {method} verdict")
    return {verdict: counts[verdict] for verdict in _VERDICTS}


def run_ablation_benchmark(
    *, seed: int = 42, seed_count: int = 10, search_budget: int = 1000,
) -> dict[str, Any]:
    """Compare both rules on identical held-out groups and the same selected keys."""
    if seed_count < 1:
        raise ValueError("seed_count must be positive")
    seeds = list(range(seed, seed + seed_count))
    cases = [row for trial_seed in seeds for row in _seed_pairs(trial_seed, search_budget)]
    false_cases = [row for row in cases if row["role"] == "false_key"]
    true_cases = [row for row in cases if row["role"] == "true_key"]
    methods: dict[str, Any] = {}
    for method in ("plain", "full"):
        negative = _count_verdicts(false_cases, method)
        positive = _count_verdicts(true_cases, method)
        methods[method] = {
            "false_key_counts": negative,
            "false_support_rate": negative["supported"] / len(false_cases),
            "explicit_rejection_rate": negative["unsupported"] / len(false_cases),
            "abstention_rate": negative["inconclusive"] / len(false_cases),
            "true_key_counts": positive,
            "true_key_power": positive["supported"] / len(true_cases),
        }

    return {
        "seed": seed,
        "seeds": seeds,
        "searched_null_budget_per_side": search_budget,
        "scope": (
            "Exploratory synthetic realizations of fixed scenarios, not an empirical "
            "validation or a general comparative power estimate."
        ),
        "cases": cases,
        "n_false_key_pairs": len(false_cases),
        "n_true_key_pairs": len(true_cases),
        "methods": methods,
        "paired_transitions": {
            role: dict(Counter(f"{r['plain_status']}->{r['full_status']}" for r in rows))
            for role, rows in (("false_key", false_cases), ("true_key", true_cases))
        },
        "passed": all(
            row["groups"] >= 32
            and row["candidate_unique_proposals"] == row["comparator_unique_proposals"]
            for row in cases
        ),
    }
