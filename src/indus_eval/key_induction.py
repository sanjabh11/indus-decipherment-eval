"""Deterministic toy key induction used to measure cross-fold identifiability."""

import math
from collections import Counter
from collections.abc import Sequence

import numpy as np

from indus_eval.language_model import SyntheticNgramModel


def _decode(sequences: Sequence[Sequence[str]], assignment: dict[str, str]) -> list[list[str]]:
    return [[assignment.get(sign, "<unk>") for sign in sequence] for sequence in sequences]


def _objective(
    sequences: Sequence[Sequence[str]],
    assignment: dict[str, str],
    model: SyntheticNgramModel,
    nll_cache: dict[tuple[str, ...], float] | None = None,
) -> float:
    """Return negative mean sequence NLL; higher values are better."""

    if not sequences:
        return -100.0
    total_nll = 0.0
    for signs in sequences:
        tokens = tuple(assignment.get(sign, "<unk>") for sign in signs)
        if nll_cache is None:
            total_nll += model.sequence_nll_bits(tokens)
        elif tokens not in nll_cache:
            nll_cache[tokens] = model.sequence_nll_bits(tokens)
            total_nll += nll_cache[tokens]
        else:
            total_nll += nll_cache[tokens]
    return -total_nll / len(sequences)


def frequency_seeded_initial_key(
    sequences: Sequence[Sequence[str]],
    model: SyntheticNgramModel,
) -> dict[str, str]:
    """Return the deterministic frequency-seeded starting key used in every fold."""

    signs = sorted({sign for sequence in sequences for sign in sequence})
    if not signs:
        return {}
    sign_counts = Counter(sign for sequence in sequences for sign in sequence)
    token_frequency = sorted(
        model.vocabulary,
        key=lambda token: (-model.unigram_prob.get(token, 0.0), token),
    )
    ranked_signs = sorted(signs, key=lambda sign: (-sign_counts[sign], sign))
    return {
        sign: token_frequency[index % len(token_frequency)]
        for index, sign in enumerate(ranked_signs)
    }


def induce_key_simulated_annealing(
    sequences: Sequence[Sequence[str]],
    model: SyntheticNgramModel,
    *,
    seed: int,
    iterations: int,
    initial_temperature: float,
    final_temperature: float,
) -> dict[str, str]:
    """Induce a deterministic many-at-most-one-token-per-sign key for a fold.

    This deliberately small optimizer is not a claim of practical decipherment.
    It is a stress probe: strong, repeatable sequence structure should converge
    to similar keys across independent grouped folds; flat or incompatible
    structure should not.
    """

    signs = sorted({sign for sequence in sequences for sign in sequence})
    if not signs:
        return {}
    rng = np.random.default_rng(seed)
    assignment = frequency_seeded_initial_key(sequences, model)
    nll_cache: dict[tuple[str, ...], float] = {}
    current = _objective(sequences, assignment, model, nll_cache)
    best_assignment = dict(assignment)
    best_score = current

    for iteration in range(iterations):
        fraction = iteration / max(iterations - 1, 1)
        temperature = initial_temperature * ((final_temperature / initial_temperature) ** fraction)
        candidate = dict(assignment)
        if len(signs) == 1:
            sign = signs[0]
            candidate[sign] = str(rng.choice(model.vocabulary))
        else:
            first, second = (str(value) for value in rng.choice(signs, size=2, replace=False))
            candidate[first], candidate[second] = candidate[second], candidate[first]
        candidate_score = _objective(sequences, candidate, model, nll_cache)
        delta = candidate_score - current
        if delta >= 0.0 or rng.random() < math.exp(delta / max(temperature, 1e-9)):
            assignment = candidate
            current = candidate_score
        if current > best_score:
            best_score = current
            best_assignment = dict(assignment)
    return best_assignment


def pairwise_exact_key_agreement(fold_keys: Sequence[dict[str, str]]) -> float:
    """Return mean exact sign-to-token agreement across fold-specific keys.

    The synthetic vocabulary labels are externally meaningful canonical readings,
    so this statistic deliberately does not use Hungarian/permutation alignment.
    For the injective substitution keys in this milestone, partition-level ARI or
    NMI would be degenerate: every sign is its own singleton cluster, making those
    partition scores insensitive to whether the same reading was recovered.
    """

    agreements: list[float] = []
    for left in range(len(fold_keys)):
        for right in range(left + 1, len(fold_keys)):
            common_signs = sorted(set(fold_keys[left]) & set(fold_keys[right]))
            if len(common_signs) < 2:
                continue
            matching = sum(
                1 for sign in common_signs if fold_keys[left][sign] == fold_keys[right][sign]
            )
            agreements.append(matching / len(common_signs))
    if not agreements:
        return 0.0
    return sum(agreements) / len(agreements)
