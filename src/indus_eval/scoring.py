"""Synthetic case scoring for the isolated milestone."""

from collections.abc import Sequence
from typing import Any

import numpy as np

from indus_eval.cv import assign_grouped_folds, dedupe_exact_text, validate_no_explicit_fold_leakage
from indus_eval.fixtures import SyntheticCase, language_model
from indus_eval.key_induction import induce_key_simulated_annealing, pairwise_exact_key_agreement
from indus_eval.language_model import UNKNOWN_TOKEN, SyntheticNgramModel
from indus_eval.schema import FlattenedInscription, flatten_artifacts


def decode_row(row: FlattenedInscription, key: dict[str, str]) -> list[str]:
    return [key.get(sign, UNKNOWN_TOKEN) for sign in row.signs]


def corpus_mean_nll(
    rows: Sequence[FlattenedInscription],
    key: dict[str, str],
    model: SyntheticNgramModel,
    *,
    shuffle_rng: np.random.Generator | None = None,
) -> float:
    if not rows:
        return float("nan")
    total = 0.0
    for row in rows:
        signs = list(row.signs)
        if shuffle_rng is not None:
            permutation = shuffle_rng.permutation(len(signs))
            signs = [signs[int(position)] for position in permutation]
        tokens = [key.get(sign, UNKNOWN_TOKEN) for sign in signs]
        total += model.sequence_nll_bits(tokens)
    return total / len(rows)


def order_null(
    rows: Sequence[FlattenedInscription],
    key: dict[str, str],
    model: SyntheticNgramModel,
    *,
    seed: int,
    draws: int,
) -> tuple[float, float, float, float]:
    """Return observed NLL, order advantage, plus-one p-value, and z-like separation."""

    rng = np.random.default_rng(seed)
    observed = corpus_mean_nll(rows, key, model)
    null_values = np.array(
        [corpus_mean_nll(rows, key, model, shuffle_rng=rng) for _ in range(draws)],
        dtype=float,
    )
    null_mean = float(np.mean(null_values))
    null_std = float(np.std(null_values))
    advantage = null_mean - observed
    pvalue = (1.0 + float(np.sum(null_values <= observed))) / (draws + 1.0)
    separation = advantage / null_std if null_std > 1e-12 else 0.0
    return observed, advantage, pvalue, separation


def _stable_seed(seed: int, text: str) -> int:
    import hashlib

    digest = hashlib.sha256(f"{seed}|{text}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % (2**32 - 1)


def cross_fold_key_stability(
    rows: Sequence[FlattenedInscription],
    model: SyntheticNgramModel,
    *,
    seed: int,
    n_folds: int,
    iterations: int,
    initial_temperature: float,
    final_temperature: float,
) -> float:
    assignments = assign_grouped_folds(rows, n_folds=n_folds)
    fold_keys: list[dict[str, str]] = []
    for fold in range(n_folds):
        fold_rows = [row for row in rows if assignments[row.record_id] == fold]
        sequences = [row.signs for row in fold_rows]
        fold_keys.append(
            induce_key_simulated_annealing(
                sequences,
                model,
                seed=_stable_seed(seed, f"fold-{fold}"),
                iterations=iterations,
                initial_temperature=initial_temperature,
                final_temperature=final_temperature,
            )
        )
    return pairwise_exact_key_agreement(fold_keys)


def score_case(
    case: SyntheticCase,
    *,
    registry: dict[str, Any],
    seed: int,
) -> dict[str, Any]:
    """Score one closed synthetic case."""

    validate_rows, quarantine = flatten_artifacts(case.artifacts, case_id=case.case_id)
    validate_no_explicit_fold_leakage(validate_rows)
    primary, duplicate_count = dedupe_exact_text(validate_rows)
    model = language_model()

    token_total = sum(len(row.signs) for row in primary)
    mapped_tokens = sum(sum(1 for sign in row.signs if sign in case.key) for row in primary)
    coverage = mapped_tokens / token_total if token_total else 0.0

    stats_config = registry["statistics"]
    observed, advantage, pvalue, separation = order_null(
        primary,
        case.key,
        model,
        seed=_stable_seed(seed, case.case_id),
        draws=int(stats_config["shuffle_draws"]),
    )
    key_config = stats_config["key_induction"]
    key_agreement = cross_fold_key_stability(
        primary,
        model,
        seed=_stable_seed(seed, f"stability-{case.case_id}"),
        n_folds=int(registry["splits"]["folds"]),
        iterations=int(key_config["iterations"]),
        initial_temperature=float(key_config["initial_temperature"]),
        final_temperature=float(key_config["final_temperature"]),
    )

    thresholds = registry["thresholds"]["positive_power"]
    gates = {
        "token_coverage": coverage >= float(thresholds["min_token_coverage"]),
        "order_advantage": advantage >= float(thresholds["min_order_advantage_bits"]),
        "shuffle_pvalue": pvalue <= float(thresholds["max_shuffle_pvalue"]),
        "cross_fold_key_agreement": key_agreement
        >= float(thresholds["min_cross_fold_key_agreement"]),
    }
    passed_positive_gate = all(gates.values())
    if case.case_role == "positive":
        verdict = "pass_positive_power" if passed_positive_gate else "fail_power"
    else:
        verdict = (
            "negative_control_passed_unexpectedly" if passed_positive_gate else "fail_specificity"
        )

    metrics = {
        "token_coverage": round(coverage, 6),
        "observed_order_nll_bits": round(observed, 6),
        "order_advantage_bits": round(advantage, 6),
        "shuffle_pvalue": round(pvalue, 6),
        "order_separation": round(separation, 6),
        "cross_fold_key_agreement": round(key_agreement, 6),
    }
    return {
        "case_id": case.case_id,
        "case_role": case.case_role,
        "verdict": verdict,
        "passed_positive_gate": passed_positive_gate,
        "gates": gates,
        "metrics": metrics,
        "data_quality": {
            "input_rows": len(validate_rows),
            "primary_exact_unique_rows": len(primary),
            "exact_duplicate_rows_removed": duplicate_count,
            "quarantined_rows": len(quarantine),
        },
    }
