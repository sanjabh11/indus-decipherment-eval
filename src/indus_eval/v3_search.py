"""Nested, bounded, tuning-only swap attack."""

from typing import Any

import numpy as np

from .v3_data import IDENTITY, WRONG_KEY, Rows, losses
from .v3_power import evaluate
from .v3_stats import online


def attack(ref: Rows, t: Rows, x: Rows) -> dict[str, Any]:
    rng = np.random.default_rng(42)
    best = IDENTITY.copy()
    base = score = float(losses(ref, t, best).mean())
    seen = {best.tobytes()}
    winners = []
    current = best.copy()
    for b in range(1, 1001):
        for _ in range(10000):
            proposal = current.copy()
            i, j = rng.choice(32, 2, replace=False)
            proposal[i], proposal[j] = proposal[j], proposal[i]
            if proposal.tobytes() not in seen:
                break
            current = proposal
        else:
            raise ValueError("swap budget exhausted")
        seen.add(proposal.tobytes())
        value = float(losses(ref, t, proposal).mean())
        if value < score:
            score, best = value, proposal
        current = best.copy()
        if b in (10, 100, 1000):
            winners.append((b, best.tolist(), base - score))
    # All winners are sealed before evaluation.
    baseline = float(losses(ref, x, IDENTITY).mean())
    curve = []
    for budget, values, gain in winners:
        key = np.array(values)
        held = baseline - float(losses(ref, x, key).mean())
        curve.append(
            dict(
                budget=budget,
                tuning=gain,
                held=held,
                inflation=gain - held,
                **evaluate(ref, x, key, WRONG_KEY),
            )
        )
    # Fixed nested winners from tuning only. The three claims share test data,
    # so no evaluation feedback is allowed. Dependence is permitted by online e-BH.
    evidence = []
    for i, row in enumerate(curve, 1):
        row["submission"] = i
        row["standalone"] = row["status"]
        evidence.append(
            row["e"]
            if row["bca"]
            and row["bca"][0] > 0.25
            and row["order_advantage"] is not None
            and row["order_advantage"] >= 0.35
            else 0.0
        )
        row["prefix_rejections"] = sorted(online(evidence))
    rejected = online(evidence)
    for j, row in enumerate(curve):
        if j in rejected:
            row["status"] = "supported"
        elif row["standalone"] == "supported":
            row["status"] = "inconclusive"
    return dict(
        curve=curve,
        winners=winners,
        slope=(curve[-1]["inflation"] - curve[0]["inflation"]) / 2,
        false_positives=sum(c["status"] == "supported" for c in curve),
    )
