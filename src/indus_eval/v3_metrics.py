"""Synthetic diagnostics. Group losses use bits per token, entropy uses bits per pair."""

from itertools import combinations
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.special import (  # type: ignore[import-untyped]
    betaln,
    digamma,
    gammaln,
    polygamma,
)

from .v3_data import IDENTITY, Rows, losses

Vector = NDArray[np.float64]


def nsb(counts: Rows) -> float | None:
    """Finite-alphabet NSB posterior mean in bits, retaining zero-count bins."""
    if counts.ndim != 1 or counts.dtype.kind not in "iu" or np.any(counts < 0):
        raise ValueError("expected a vector of nonnegative integer counts")
    n, k = int(counts.sum()), len(counts)
    if not n:
        return None
    if k == 1:
        return 0.0
    # Group bins by multiplicity. The beta-function identity avoids subtracting
    # nearly equal log-gamma values in the large-concentration tail.
    sizes, multiplicities = np.unique(counts, return_counts=True)
    positive = sizes > 0
    observed = sizes[positive]
    previous = None
    for nodes in (512, 1024, 2048, 4096, 8192, 16384):
        grid = np.linspace(-1, 1, nodes + 1)
        weights = np.ones_like(grid)
        weights[[0, -1]] = 0.5
        b = np.exp(28 * grid)[:, None]
        total = k * b
        log_likelihood = (gammaln(observed) - betaln(b, observed)) @ multiplicities[positive] + (
            betaln(total, n) - gammaln(n)
        ).ravel()
        # d E[H | beta] / d log(beta), including the change of variables.
        prior = total * polygamma(1, total + 1) - b * polygamma(1, b + 1)
        posterior = weights * prior.ravel() * np.exp(log_likelihood - log_likelihood.max())
        params = b + sizes
        entropy = digamma(total + n + 1).ravel() - (
            (params / (total + n) * digamma(params + 1)) @ multiplicities
        )
        estimate = float(posterior @ entropy / posterior.sum() / np.log(2))
        if previous is not None and abs(estimate - previous) < 1e-7:
            return estimate
        previous = estimate
    raise ArithmeticError("NSB log-concentration quadrature did not converge")


def kl(p: Vector, q: Vector) -> float:
    """KL(p || q) in bits for strictly positive normalized distributions."""
    for v in (p, q):
        if v.ndim != 1 or np.any(v <= 0) or not np.isclose(v.sum(), 1.0):
            raise ValueError("expected positive probabilities summing to one")
    if p.shape != q.shape:
        raise ValueError("incompatible alphabets")
    return float(p @ np.log2(p / q))


def _counts(rows: Rows) -> Rows:
    return np.bincount(rows[rows >= 0], minlength=32)


def _pairs(rows: Rows) -> Rows:
    edges = 32 * rows[:, :-1] + rows[:, 1:]
    return np.bincount(edges[rows[:, 1:] >= 0], minlength=1024)


def _unigram(t: Rows, x: Rows) -> Vector:
    counts = _counts(t) + 0.1
    costs = -np.log2(counts / counts.sum())
    mask = x >= 0
    result: Vector = (costs[x] * mask).sum(axis=1) / mask.sum(axis=1)
    return result


def blind(t: Rows, x: Rows) -> Vector:
    """Key-free within-script bigram gain over the tuning unigram."""
    return _unigram(t, x) - losses(t, x, IDENTITY)


def _induce(ref: Rows, t: Rows) -> Rows:
    source, target = _counts(t), _counts(ref)
    order = np.argsort(-source, kind="stable")
    tokens = np.argsort(-target, kind="stable")
    mapping = np.full(32, -1, dtype=np.int64)
    valid = (source[order] > 0) & (target[tokens] > 0)
    mapping[order[valid]] = tokens[valid]
    return mapping


def metrics(ref: Rows, t: Rows, x: Rows, key: Rows) -> dict[str, Any]:
    """Report descriptive evidence separately from confirmatory decisions."""
    if not len(x):
        raise ValueError("empty evaluation partition")
    structural = blind(t, x)

    def contributions(train: Rows, mapping: Rows, neutral: bool) -> Vector:
        first = np.bincount(train[:, 0], minlength=32) + 0.1
        start = -np.log2(np.maximum(first / first.sum(), 1e-6))
        counts = _pairs(train).reshape(32, 32) + 0.1
        cost = -np.log2(np.maximum(counts / counts.sum(axis=1, keepdims=True), 1e-6))
        if neutral:
            # Exact expectation under a uniform random bijection on the same model.
            initial = start.mean()
            edge = np.where(
                x[:, :-1] == x[:, 1:], cost.diagonal().mean(), cost[~np.eye(32, dtype=bool)].mean()
            )
        else:
            y = mapping[np.maximum(x, 0)]
            initial = start[y[:, 0]]
            edge = cost[y[:, :-1], y[:, 1:]]
        values = np.zeros(x.shape)
        values[:, 0] = initial
        values[:, 1:] = edge
        return values

    uni = _counts(t) + 0.1
    local = -np.log2(uni[x] / uni.sum()) - contributions(t, IDENTITY, False)
    local_delta = contributions(ref, IDENTITY, True) - contributions(ref, key, False)
    delta = (local_delta * (x >= 0)).sum(1) / (x >= 0).sum(1)
    reading = structural + delta
    # Disjoint training subsets. No evaluation groups or proposed key enter induction.
    _, inverse = np.unique(np.vstack((ref, t)), axis=0, return_inverse=True)
    ref_fold, tune_fold = np.split(inverse.ravel() % 3, [len(ref)])
    folds = np.stack([_induce(ref[ref_fold == i], t[tune_fold == i]) for i in range(3)])
    signs = []
    matches = []
    for sign in range(32):
        groups = np.flatnonzero(np.any(x == sign, axis=1))
        tokens = [int(v) if v >= 0 else None for v in folds[:, sign]]
        comparisons = [
            a == b for a, b in combinations(tokens, 2) if a is not None and b is not None
        ]
        matches.extend(comparisons)
        reason = None
        if not len(groups):
            reason = "no_evaluation_groups"
        elif not comparisons:
            reason = "insufficient_fold_overlap"
        signs.append(
            {
                "sign": sign,
                "token": int(key[sign]),
                "groups": len(groups),
                "group_indices": groups.tolist(),
                "fold_tokens": tokens,
                "witness_folds": sum(v is not None for v in tokens),
                "witness_pairs": len(comparisons),
                "abstention_reason": reason,
                "non_circular_structural_score": (
                    float(local[x == sign].mean()) if len(groups) else None
                ),
                "agreement": float(np.mean(comparisons)) if comparisons else None,
                "reading_induced_delta": float(local_delta[x == sign].mean())
                if len(groups)
                else None,
                "occurrences": int((x == sign).sum()),
            }
        )
    observed = _pairs(x)
    rng = np.random.default_rng(42)
    order = np.argsort(rng.random(x.shape) + (x < 0), axis=1)
    shuffled = _pairs(np.take_along_axis(x, order, axis=1))
    h, shuffled_h = nsb(observed), nsb(shuffled)
    ref_counts = _pairs(ref)
    forward = backward = None
    if observed.sum() and ref_counts.sum():
        mapped = _pairs(np.where(x >= 0, key[x], -1)) + 0.1
        target = ref_counts + 0.1
        p, q = mapped / mapped.sum(), target / target.sum()
        forward, backward = kl(p, q), kl(p.reshape(32, 32).T.ravel(), q)
    return {
        "signs": signs,
        "agreement": float(np.mean(matches)) if matches else None,
        "non_circular_structural_score": float(structural.mean()),
        "reading_score": float(reading.mean()),
        "reading_induced_delta": float(delta.mean()),
        "nsb_observed": h,
        "nsb_shuffled": shuffled_h,
        "nsb_gain": shuffled_h - h if h is not None and shuffled_h is not None else None,
        "kl_definition": "D(mapped forward or reversed pairs || forward reference), bits",
        "kl_forward": forward,
        "kl_backward": backward,
    }
