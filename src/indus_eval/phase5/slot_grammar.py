"""Structured non-linguistic slot-grammar control (SIGIL-style positional emblems)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ..v3_data import IDENTITY, WRONG_KEY, Rows
from ..v3_power import evaluate

_SLOT_WEIGHTS = np.array([0.0, 0.20, 0.30, 0.25, 0.15, 0.07, 0.03, 0.0])


def _draw_slot_emblems(rng: np.random.Generator, count: int) -> Rows:
    """Generate Indus-length (mean ~3.7-4.5) sequences with rigid 4-slot emblem structure."""
    # Four positional slots of 8 signs each: [0..7], [8..15], [16..23], [24..31].
    # Signs are drawn independently within each slot modulo 8, with no phonological coupling.
    lengths = rng.choice(np.arange(1, 9), size=count, p=_SLOT_WEIGHTS)
    rows = np.full((count, 8), -1, dtype=np.int64)
    for idx, length in enumerate(lengths):
        for pos in range(int(length)):
            slot_block = (pos % 4) * 8
            rows[idx, pos] = slot_block + int(rng.integers(8))
    return rows


def generate_slot_grammar_corpus(
    *,
    n_ref: int = 512,
    n_eval: int = 64,
    seed: int = 42,
) -> tuple[Rows, Rows, dict[str, Any]]:
    """Generate disjoint reference and evaluation slot-grammar emblem matrices."""
    if n_ref <= 0 or n_eval <= 0:
        raise ValueError("n_ref and n_eval must be positive")
    rng = np.random.default_rng(seed)
    ref_raw = _draw_slot_emblems(rng, n_ref * 2)
    ref_seen: set[tuple[int, ...]] = set()
    ref_rows: list[Rows] = []
    for row in ref_raw:
        key = tuple(int(v) for v in row)
        if key not in ref_seen:
            ref_seen.add(key)
            ref_rows.append(row)
            if len(ref_rows) == n_ref:
                break

    eval_raw = _draw_slot_emblems(rng, n_eval * 4)
    eval_seen: set[tuple[int, ...]] = set()
    eval_rows: list[Rows] = []
    for row in eval_raw:
        key = tuple(int(v) for v in row)
        if key not in ref_seen and key not in eval_seen:
            eval_seen.add(key)
            eval_rows.append(row)
            if len(eval_rows) == n_eval:
                break

    ref_arr = np.vstack(ref_rows)
    eval_arr = np.vstack(eval_rows)
    mean_len = float((eval_arr >= 0).sum(axis=1).mean())
    return ref_arr, eval_arr, {
        "n_ref": len(ref_arr),
        "n_eval": len(eval_arr),
        "mean_eval_length": round(mean_len, 4),
    }


def evaluate_slot_grammar(
    *,
    n_ref: int = 512,
    n_eval: int = 64,
    seed: int = 42,
) -> dict[str, Any]:
    """Verify structured non-linguistic slot emblems fail closed under frozen v3 rules."""
    ref_arr, eval_arr, stats = generate_slot_grammar_corpus(
        n_ref=n_ref, n_eval=n_eval, seed=seed
    )
    res = evaluate(ref_arr, eval_arr, IDENTITY, WRONG_KEY, seed=seed)
    return {
        "control": "slot_grammar_sigil",
        "seed": seed,
        **stats,
        "groups": res["groups"],
        "effect_bits": round(float(res["effect"]), 6) if res.get("effect") is not None else None,
        "bca": [round(float(x), 6) for x in res["bca"]] if res.get("bca") is not None else None,
        "order_advantage": round(float(res["order_advantage"]), 6)
        if res.get("order_advantage") is not None
        else None,
        "e": round(float(res["e"]), 6) if res.get("e") is not None else None,
        "status": res["status"],
        "passed": res["status"] != "supported",
    }
