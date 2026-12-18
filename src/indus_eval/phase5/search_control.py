"""Tuning swap-search controls across budgets B in {100, 1000, 10000}.

Notes:
- `run_matched_capacity_search` preserves the Phase 5D receipt contract: one-sided
  tuning swap-search on `tune_x` evaluated against fixed `WRONG_KEY`, reporting both
  weighted online e-BH singleton thresholds `(1/alpha) * t * (t + 1)` and offline
  batch e-BH reference thresholds `m / (k * alpha)`.
- `run_symmetric_search_control` implements true equal-capacity two-sided swap-search
  where both the candidate key and comparator key receive identical tuning budgets on
  `tune_x` before held-out evaluation on `eval_x`.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterator
from itertools import combinations
from typing import Any

import numpy as np

from ..v3_data import IDENTITY, WRONG_KEY, losses, sample
from ..v3_power import evaluate
from ..v3_stats import online


def _swap_search_snapshots(
    ref: Any,
    tune_x: Any,
    *,
    start_key: np.ndarray[Any, np.dtype[np.int64]],
    budgets: tuple[int, ...],
    seed: int,
) -> dict[int, tuple[np.ndarray[Any, np.dtype[np.int64]], float]]:
    rng = np.random.default_rng(seed)
    best = start_key.copy()
    base_tune_loss = float(losses(ref, tune_x, best).mean())
    best_tune_loss = base_tune_loss
    seen = {hashlib.sha256(best.tobytes()).digest()}

    max_budget = budgets[-1]
    budget_set = set(budgets)
    snapshots: dict[int, tuple[np.ndarray[Any, np.dtype[np.int64]], float]] = {}

    for step in range(1, max_budget + 1):
        proposal = best.copy()
        i, j = rng.choice(len(proposal), 2, replace=False)
        proposal[i], proposal[j] = proposal[j], proposal[i]
        digest = hashlib.sha256(proposal.tobytes()).digest()
        if digest not in seen:
            seen.add(digest)
            cand_loss = float(losses(ref, tune_x, proposal).mean())
            if cand_loss < best_tune_loss:
                best_tune_loss = cand_loss
                best = proposal
        if step in budget_set:
            snapshots[step] = (best.copy(), base_tune_loss - best_tune_loss)
    return snapshots


def run_matched_capacity_search(
    *,
    budgets: tuple[int, ...] = (100, 1000, 10000),
    groups: int = 64,
    seed: int = 42,
    case: str = "shuffle",
    alpha_ebh: float = 0.05,
) -> dict[str, Any]:
    """One-sided tuning swap-search against fixed WRONG_KEY (Phase 5D receipt contract)."""
    if not budgets or tuple(sorted(budgets)) != tuple(budgets) or budgets[0] <= 0:
        raise ValueError("budgets must be strictly positive and ascending")
    ref, tune_x, eval_x, _ = sample(seed, groups, 0, 0, case=case)
    snapshots = _swap_search_snapshots(
        ref, tune_x, start_key=IDENTITY, budgets=budgets, seed=seed
    )

    m = len(budgets)
    e_values: list[float] = []
    prelim_rows: list[dict[str, Any]] = []
    for k_idx, budget in enumerate(budgets, start=1):
        key, tune_gain = snapshots[budget]
        held = evaluate(ref, eval_x, key, WRONG_KEY, seed=seed)
        e_val = float(held["e"]) if held.get("e") is not None else 0.0
        e_values.append(e_val)
        prelim_rows.append(
            {
                "budget": budget,
                "submission_k": k_idx,
                "tuning_inflation_bits": round(float(tune_gain), 6),
                "sqrt_2_ln_b": round(math.sqrt(2.0 * math.log(budget)), 6),
                "held_out_effect_bits": round(float(held["effect"]), 6)
                if held.get("effect") is not None
                else None,
                "held_out_order_advantage": round(float(held["order_advantage"]), 6)
                if held.get("order_advantage") is not None
                else None,
                "held_out_e": round(e_val, 6),
                "per_claim_e_floor": 40.0,
                "online_ebh_threshold": round((1.0 / alpha_ebh) * k_idx * (k_idx + 1), 6),
                "batch_ebh_m_over_k_alpha": round(m / (k_idx * alpha_ebh), 6),
                "status": held["status"],
            }
        )

    rejected = online(e_values)
    for idx, row in enumerate(prelim_rows):
        row["online_ebh_rejected"] = idx in rejected

    return {
        "case": case,
        "seed": seed,
        "groups": groups,
        "alpha": alpha_ebh,
        "budgets": list(budgets),
        "rows": prelim_rows,
        "any_online_ebh_rejected": bool(rejected),
        "passed": not bool(rejected)
        and all(r["status"] != "supported" for r in prelim_rows),
    }


def _shared_swap_proposals(seed: int) -> Iterator[tuple[tuple[int, ...], tuple[int, ...]]]:
    """Unique one-swap, then disjoint two-swap perturbations in a fixed random order."""
    rng = np.random.default_rng(seed)
    singles = list(combinations(range(len(IDENTITY)), 2))
    for index in rng.permutation(len(singles)):
        a, b = singles[int(index)]
        yield (a, b), (b, a)

    quartets = list(combinations(range(len(IDENTITY)), 4))
    for index in rng.permutation(3 * len(quartets)):
        group, pattern = divmod(int(index), 3)
        a, b, c, d = quartets[group]
        if pattern == 0:
            yield (a, b, c, d), (b, a, d, c)
        elif pattern == 1:
            yield (a, b, c, d), (c, d, a, b)
        else:
            yield (a, b, c, d), (d, c, b, a)


def _key_sha256(key: np.ndarray[Any, np.dtype[np.int64]]) -> str:
    return hashlib.sha256(key.astype("<i8").tobytes()).hexdigest()


def run_symmetric_search_control(
    *,
    budgets: tuple[int, ...] = (100, 1000, 10000),
    groups: int = 64,
    seed: int = 42,
    case: str = "shuffle",
    alpha_ebh: float = 0.05,
) -> dict[str, Any]:
    """Score the same number of distinct tuning proposals per arm before held-out evaluation."""
    if (
        not budgets or tuple(sorted(set(budgets))) != budgets
        or budgets[0] <= 0 or budgets[-1] > 10_000
    ):
        raise ValueError("budgets must be distinct, ascending, and within 1 to 10,000")
    if alpha_ebh != 0.05:
        raise ValueError("the frozen online e-BH evaluator requires alpha=0.05")
    ref, tune_x, eval_x, lineage = sample(seed, groups, 0, 0, case=case)
    cand_key, comp_key = IDENTITY.copy(), WRONG_KEY.copy()
    cand_base = cand_loss = float(losses(ref, tune_x, cand_key).mean())
    comp_base = comp_loss = float(losses(ref, tune_x, comp_key).mean())
    budget_set = set(budgets)
    proposals = _shared_swap_proposals(seed)
    proposal_digest = hashlib.sha256()
    e_values: list[float] = []
    rows: list[dict[str, Any]] = []
    # The shared mutation of each different starting permutation is injective, so
    # each arm sees exactly budget distinct new keys plus its own starting key.
    for budget in range(1, budgets[-1] + 1):
        before, after = next(proposals)
        indices = list(before)
        replacements = list(after)
        cand_trial, comp_trial = IDENTITY.copy(), WRONG_KEY.copy()
        cand_trial[indices] = IDENTITY[replacements]
        comp_trial[indices] = WRONG_KEY[replacements]
        proposal_digest.update(bytes((*before, 255, *after, 255)))
        cand_score = float(losses(ref, tune_x, cand_trial).mean())
        comp_score = float(losses(ref, tune_x, comp_trial).mean())
        if cand_score < cand_loss:
            cand_key, cand_loss = cand_trial, cand_score
        if comp_score < comp_loss:
            comp_key, comp_loss = comp_trial, comp_score
        if budget not in budget_set:
            continue

        t_idx = len(rows) + 1
        held = evaluate(ref, eval_x, cand_key, comp_key, seed=seed)
        e_val = float(held["e"]) if held.get("e") is not None else 0.0
        e_values.append(e_val)
        rows.append(
            {
                "budget": budget,
                "position_t": t_idx,
                "candidate_unique_proposals": budget,
                "comparator_unique_proposals": budget,
                "proposal_prefix_sha256": proposal_digest.hexdigest(),
                "candidate_key_sha256": _key_sha256(cand_key),
                "comparator_key_sha256": _key_sha256(comp_key),
                "candidate_tuning_gain_bits": round(cand_base - cand_loss, 6),
                "comparator_tuning_gain_bits": round(comp_base - comp_loss, 6),
                "held_out_groups": held["groups"],
                "held_out_bca": held["bca"],
                "held_out_effect_bits": round(float(held["effect"]), 6)
                if held.get("effect") is not None
                else None,
                "held_out_order_advantage": round(float(held["order_advantage"]), 6)
                if held.get("order_advantage") is not None
                else None,
                "held_out_e": round(e_val, 6),
                "online_ebh_singleton_threshold": round(
                    (1.0 / alpha_ebh) * t_idx * (t_idx + 1), 6
                ),
                "status": held["status"],
            }
        )

    rejected = online(e_values)
    for idx, row in enumerate(rows):
        row["online_ebh_rejected"] = idx in rejected

    return {
        "mode": "symmetric_two_sided_swap_search",
        "proposal_scheme": "shared_unique_transpositions_then_disjoint_double_transpositions",
        "case": case,
        "seed": seed,
        "groups": groups,
        "split_lineage_sha256": lineage["lineage_sha256"],
        "alpha": alpha_ebh,
        "budgets": list(budgets),
        "rows": rows,
        "any_online_ebh_rejected": bool(rejected),
        "passed": not bool(rejected)
        and all(r["status"] != "supported" for r in rows),
    }
