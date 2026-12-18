"""Monte Carlo null FPR bounds and power-curve evaluation for frozen v3 rules."""

from __future__ import annotations

from typing import Any

from scipy.stats import beta  # type: ignore[import-untyped]

from ..v3_data import IDENTITY, WRONG_KEY, sample
from ..v3_power import evaluate


def clopper_pearson_upper(hits: int, trials: int, confidence: float = 0.95) -> float:
    """One-sided exact Clopper-Pearson upper bound on a binomial proportion."""
    if trials <= 0 or hits < 0 or hits > trials:
        raise ValueError("invalid hits/trials for Clopper-Pearson bound")
    if hits == trials:
        return 1.0
    return float(beta.ppf(confidence, hits + 1, trials - hits))


def clopper_pearson_lower(hits: int, trials: int, confidence: float = 0.95) -> float:
    """One-sided exact Clopper-Pearson lower bound on a binomial proportion."""
    if trials <= 0 or hits < 0 or hits > trials:
        raise ValueError("invalid hits/trials for Clopper-Pearson bound")
    if hits == 0:
        return 0.0
    return float(beta.ppf(1.0 - confidence, hits, trials - hits + 1))


def run_null_suite(
    *,
    trials: int = 200,
    groups: int = 64,
    seed: int = 42,
    case: str = "decoy",
) -> dict[str, Any]:
    """Execute N independent null trials and report exact Clopper-Pearson FPR upper bounds."""
    if trials <= 0:
        raise ValueError("trials must be positive")
    false_positives = 0
    verdict_counts = {"supported": 0, "unsupported": 0, "inconclusive": 0}
    max_e = 0.0
    for idx in range(trials):
        trial_seed = seed + idx
        ref, _, eval_x, _ = sample(trial_seed, groups, 0, 0, case=case)
        res = evaluate(ref, eval_x, IDENTITY, WRONG_KEY, seed=trial_seed)
        status = str(res["status"])
        verdict_counts[status] = verdict_counts.get(status, 0) + 1
        if status == "supported":
            false_positives += 1
        e_val = res.get("e")
        if isinstance(e_val, (int, float)) and e_val > max_e:
            max_e = float(e_val)

    fpr = false_positives / trials
    ub_95 = clopper_pearson_upper(false_positives, trials, confidence=0.95)
    ub_99 = clopper_pearson_upper(false_positives, trials, confidence=0.99)
    return {
        "case": case,
        "seed": seed,
        "groups": groups,
        "trials": trials,
        "false_positives": false_positives,
        "fpr": fpr,
        "clopper_pearson_95_ub": round(ub_95, 6),
        "clopper_pearson_99_ub": round(ub_99, 6),
        "max_e": round(max_e, 6),
        "verdict_counts": verdict_counts,
        "passed": false_positives == 0 and ub_95 <= 0.05,
    }


def run_power_curve(
    *,
    group_grid: tuple[int, ...] = (16, 24, 32, 48, 64, 96),
    noise_grid: tuple[int, ...] = (0, 25, 50, 75),
    trials_per_cell: int = 10,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Compute empirical power and abstention rates over group count G and corruption rate."""
    if trials_per_cell <= 0:
        raise ValueError("trials_per_cell must be positive")
    rows: list[dict[str, Any]] = []
    for g_idx, groups in enumerate(group_grid):
        for n_idx, noise in enumerate(noise_grid):
            supported = 0
            inconclusive = 0
            unsupported = 0
            for t in range(trials_per_cell):
                cell_seed = seed + 10_000 + g_idx * 1_000 + n_idx * 100 + t
                ref, _, eval_x, _ = sample(cell_seed, groups, 0, noise, case="positive")
                res = evaluate(ref, eval_x, IDENTITY, WRONG_KEY, seed=cell_seed)
                status = str(res["status"])
                if status == "supported":
                    supported += 1
                elif status == "inconclusive":
                    inconclusive += 1
                else:
                    unsupported += 1
            rows.append(
                {
                    "groups": groups,
                    "noise_pct": noise,
                    "trials": trials_per_cell,
                    "supported": supported,
                    "inconclusive": inconclusive,
                    "unsupported": unsupported,
                    "power": round(supported / trials_per_cell, 4),
                    "clopper_pearson_95_lb": round(
                        clopper_pearson_lower(supported, trials_per_cell, confidence=0.95),
                        6,
                    ),
                }
            )
    return rows
