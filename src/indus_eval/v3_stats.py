"""Synthetic group-level inference. Each observation is one independent group."""

import math
from sys import float_info

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.stats import beta, bootstrap  # type: ignore[import-untyped]

_M = math.log2(1e6)
_BETS = np.array([0.125, 0.25, 0.5, 0.75, 1.0])


def _vector(d: ArrayLike, lower: float, upper: float) -> NDArray[np.float64]:
    x = np.asarray(d, dtype=np.float64)
    if x.ndim != 1 or not np.all(np.isfinite(x) & (x >= lower) & (x <= upper)):
        raise ValueError("expected a finite vector within the declared bounds")
    return x


def interval_with_reason(
    d: ArrayLike, seed: int = 42
) -> tuple[tuple[float, float] | None, str | None]:
    """Two-sided 95% BCa interval for the equally weighted group mean, with reason code."""
    x = _vector(d, -_M, _M)
    if x.size < 32:
        return None, "insufficient_groups"
    if np.ptp(x) == 0:
        return None, "zero_variance"
    ci = bootstrap(
        (x,),
        np.mean,
        vectorized=True,
        method="BCa",
        n_resamples=4096,
        batch=256,
        rng=np.random.default_rng(seed),
        confidence_level=0.95,
    ).confidence_interval
    if not (math.isfinite(ci.low) and math.isfinite(ci.high) and ci.low < ci.high):
        return None, "degenerate_interval"
    return (float(ci.low), float(ci.high)), None


def interval(d: ArrayLike, seed: int = 42) -> tuple[float, float] | None:
    """Two-sided 95% BCa interval for the equally weighted group mean."""
    return interval_with_reason(d, seed=seed)[0]


def evalue(d: ArrayLike) -> float:
    """Fixed mixture of nonnegative bets under E[D_t | past] <= 0.25 bits."""
    x = (_vector(d, -_M, _M) - 0.25) / (_M + 0.25)
    with np.errstate(divide="ignore"):
        logs = np.log1p(x[:, None] * _BETS).sum(axis=0)
    log_e = float(np.logaddexp.reduce(logs)) - math.log(len(_BETS))
    return math.exp(min(log_e, math.log(float_info.max)))


def _reject(values: NDArray[np.float64], sequential: bool) -> NDArray[np.bool_]:
    ranks = np.arange(1, values.shape[-1] + 1, dtype=float)
    scale = ranks * (ranks + 1) if sequential else values.shape[-1]
    weighted = values / scale
    ordered = np.sort(weighted, axis=-1)[..., ::-1]
    k = np.max(np.where(ordered >= 20 / ranks, ranks, 0), axis=-1, keepdims=True)
    return np.asarray((k > 0) & (weighted >= 20 / np.maximum(k, 1)), dtype=np.bool_)


def online(values: ArrayLike) -> set[int]:
    """Online e-BH at the supplied prefix, including newly eligible earlier tests."""
    x = _vector(values, 0, float_info.max)
    return set(map(int, np.flatnonzero(_reject(x, True)))) if x.size else set()


def batch(values: ArrayLike) -> set[int]:
    """Equal-weight batch e-BH at level 0.05."""
    x = _vector(values, 0, float_info.max)
    return set(map(int, np.flatnonzero(_reject(x, False)))) if x.size else set()


def _stopped_claims(
    rng: np.random.Generator, trials: int, null: NDArray[np.bool_]
) -> tuple[NDArray[np.float64], int]:
    """Stop a claim on crossing its online singleton threshold or after 32 groups."""
    index = np.arange(1, len(null) + 1)
    thresholds = 20 * index * (index + 1)
    probability = np.where(null, 0.5, 0.9)
    wins = np.zeros((trials, len(null)), dtype=np.int64)
    stopped = np.zeros_like(wins, dtype=bool)
    values = np.ones_like(wins, dtype=float)
    for size in range(1, 33):
        # For fixed bets multiplication commutes, so each sufficient statistic
        # needs only one evaluation. Under the null E[D | past] = 0.25.
        table = np.array([evalue([18.25] * j + [-17.75] * (size - j)) for j in range(size + 1)])
        wins += rng.random(wins.shape) < probability
        np.copyto(values, table[wins], where=~stopped)
        if size < 32:
            stopped |= values >= thresholds
    return values, int(stopped.sum())


def validation() -> dict[str, object]:
    """Stress-test e-BH with mean-one null lotteries, independent across trials."""
    trials, horizon, seed = 10_000, 50, 42
    rng = np.random.default_rng(seed)
    i = np.arange(1, horizon + 1, dtype=float)
    reports: dict[str, object] = {}
    passed = True
    for scenario in (
        "independent",
        "dependent",
        "sparse",
        "mixed",
        "cluster_null",
        "cluster_mixed",
    ):
        null = np.ones(horizon, dtype=bool)
        if scenario.endswith("mixed"):
            null[::5] = False
        early_stops = None
        if scenario.startswith("cluster_"):
            values, early_stops = _stopped_claims(rng, trials, null)
        else:
            shared = scenario == "dependent"
            u = rng.random((trials, 1 if shared else horizon))
            payout = 40 * i * (i + 1) if scenario == "sparse" else 2000.0
            values = np.broadcast_to(np.where(u < 1 / payout, payout, 0), (trials, horizon)).copy()
            values[:, ~null] = 1e5
        for sequential in (True, False):
            rejected = _reject(values, sequential)
            counts = rejected.sum(axis=1)
            false = rejected[:, null].sum(axis=1)
            fdr = float(np.mean(false / np.maximum(counts, 1)))
            if null.all():
                # Under the global null FDP is a Bernoulli indicator.
                hits = int(np.count_nonzero(false))
                upper = 1.0 if hits == trials else float(beta.ppf(0.95, hits + 1, trials - hits))
                method = "one-sided Clopper-Pearson"
            else:
                upper = min(1.0, fdr + math.sqrt(math.log(20) / (2 * trials)))
                method = "one-sided Hoeffding"
            passed &= upper <= 0.05
            name = "online" if sequential else "batch"
            prefix_fdr = []
            if sequential:
                for end in range(1, horizon + 1):
                    prefix = _reject(values[:, :end], True)
                    fdp = prefix[:, null[:end]].sum(1) / np.maximum(1, prefix.sum(1))
                    prefix_fdr.append(float(fdp.mean()))
                passed &= max(prefix_fdr) <= 0.05
            reports[f"{scenario}_{name}"] = {
                "prefix_fdr": prefix_fdr,
                "fdr": fdr,
                "upper_95": upper,
                "method": method,
                "mean_rejections": float(np.mean(counts)),
                "power": float(rejected[:, ~null].mean()) if not null.all() else None,
                "early_stops": early_stops,
            }
    return {
        "trials": trials,
        "horizon": horizon,
        "seed": seed,
        "scenarios": reports,
        "passed": passed,
    }
