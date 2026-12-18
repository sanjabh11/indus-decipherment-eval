"""Matched-capacity swap-search control across budgets B in {100, 1000, 10000}."""

from __future__ import annotations

import hashlib
import math
from typing import Any

import numpy as np

from ..v3_data import IDENTITY, WRONG_KEY, losses, sample
from ..v3_power import evaluate
from ..v3_stats import online


def run_matched_capacity_search(
    *,
    budgets: tuple[int, ...] = (100, 1000, 10000),
    groups: int = 64,
    seed: int = 42,
    case: str = "shuffle",
    alpha_ebh: float = 0.05,
) -> dict[str, Any]:
    """Contrast tuning-set swap-search inflation against held-out e-process behavior."""
    if not budgets or tuple(sorted(budgets)) != tuple(budgets) or budgets[0] <= 0:
        raise ValueError("budgets must be strictly positive and ascending")
    ref, tune_x, eval_x, _ = sample(seed, groups, 0, 0, case=case)
    rng = np.random.default_rng(seed)
    best = IDENTITY.copy()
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
