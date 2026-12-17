"""Paired source-group calibration. Each canonical row represents one distinct group."""

from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.stats import beta  # type: ignore[import-untyped]

from .v3_data import IDENTITY, WRONG_KEY, losses, sample
from .v3_stats import evalue, interval_with_reason, online

Array = NDArray[Any]


def decision(d: ArrayLike, seed: int = 42) -> dict[str, Any]:
    arr = np.asarray(d, dtype=np.float64)
    ci, reason = interval_with_reason(arr, seed=seed)
    e = evalue(arr) if ci is not None else None
    status = "inconclusive"
    if ci is not None and e is not None:
        if ci[0] > 0.25 and 0 in online([e]):
            status = "supported"
        elif ci[1] <= 0.25:
            status = "unsupported"
    return dict(
        groups=len(arr),
        effect=float(arr.mean()) if len(arr) else None,
        bca=ci,
        bca_reason=reason,
        e=e,
        status=status,
    )


def evaluate(
    ref: Array, x: Array, key: Array, other: Array, alpha: float = 0.1, seed: int = 42
) -> dict[str, Any]:
    observed = losses(ref, x, key, alpha)
    result = decision(losses(ref, x, other, alpha) - observed, seed)
    # Under uniform shuffling each labelled ordered pair is adjacent with probability 1/L.
    first = np.bincount(ref[:, 0], minlength=32) + alpha
    starts = -np.log2(np.maximum(first / first.sum(), 1e-6))
    pairs = ref[:, :-1] * 32 + ref[:, 1:]
    counts = np.bincount(pairs[ref[:, 1:] >= 0], minlength=1024).reshape(32, 32) + alpha
    costs = -np.log2(np.maximum(counts / counts.sum(1, keepdims=True), 1e-6))
    valid = x >= 0
    ids = key[x]
    size = valid.sum(1)
    mask = valid[:, :, None] & valid[:, None, :] & ~np.eye(8, dtype=bool)
    shuffled = (
        (starts[ids] * valid).sum(1) + (costs[ids[:, :, None], ids[:, None, :]] * mask).sum((1, 2))
    ) / size**2
    order = float((shuffled - observed).mean()) if len(x) else None
    result["order_advantage"] = order
    if result["status"] == "supported" and (order is None or order < 0.35):
        result["status"] = "unsupported"
    return result


def joint(n: int, seed: int) -> dict[str, Any]:
    results = []
    for length in (8, 0):
        ref, _, x, _ = sample(seed, n, length, 0)
        results.append(evaluate(ref, x, IDENTITY, WRONG_KEY, seed=seed))
    # Intersection-union claim: under either null the minimum is bounded
    # by a valid e-value. First online submission needs 40.
    return {
        "conditions": results,
        "joint_e": min(r["e"] for r in results)
        if all(r["e"] is not None for r in results)
        else None,
        "first_submission_threshold": 40,
        "pass": all(r["groups"] == n and r["status"] == "supported" for r in results),
    }


def power(n: int, trials: int = 1000) -> dict[str, Any]:
    wins = sum(joint(n, 100000 + i)["pass"] for i in range(trials))
    lower = float(beta.ppf(0.05, wins, trials - wins + 1)) if wins else 0.0
    return dict(n=n, trials=trials, wins=wins, lower=lower, qualified=lower >= 0.9)


def select() -> dict[str, Any]:
    runs = []
    for n in (256, 512, 1024, 2048, 4096):
        result = power(n)
        runs.append(result)
        if result["qualified"]:
            check = joint(n, 42)
            return {"development": runs, "acceptance": check, "n": n, "pass": check["pass"]}
    return {"development": runs, "pass": False}
