"""Small deterministic n-gram language model used only by synthetic fixtures."""

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

UNKNOWN_TOKEN = "<unk>"


@dataclass(frozen=True)
class SyntheticNgramModel:
    vocabulary: tuple[str, ...]
    unigram_prob: Mapping[str, float]
    bigram_prob: Mapping[tuple[str, str], float]
    positional_prob: tuple[Mapping[str, float], ...]
    floor_probability: float = 1e-6

    def token_probability(self, token: str, previous: str | None, position: int) -> float:
        if token not in self.vocabulary:
            return self.floor_probability
        unigram = self.unigram_prob.get(token, 0.0)
        bigram = unigram if previous is None else self.bigram_prob.get((previous, token), 0.0)
        if position < len(self.positional_prob):
            positional = self.positional_prob[position].get(token, 0.0)
        else:
            positional = unigram
        mixture = 0.65 * bigram + 0.25 * positional + 0.10 * unigram
        return max(mixture, self.floor_probability)

    def sequence_nll_bits(self, tokens: Sequence[str]) -> float:
        if not tokens:
            return 0.0
        total = 0.0
        previous: str | None = None
        for position, token in enumerate(tokens):
            total += -math.log2(self.token_probability(token, previous, position))
            previous = token
        return total / len(tokens)


def train_synthetic_ngram_model(
    reference_sequences: Iterable[Sequence[str]],
    *,
    vocabulary: Sequence[str],
    alpha: float = 0.1,
) -> SyntheticNgramModel:
    """Train a smoothed unigram/bigram/positional model from closed synthetic data."""

    vocab = tuple(vocabulary)
    sequences = [tuple(sequence) for sequence in reference_sequences]
    unigram_counts: Counter[str] = Counter()
    bigram_counts: Counter[tuple[str, str]] = Counter()
    previous_counts: Counter[str] = Counter()
    positional_counts: list[Counter[str]] = [Counter() for _ in range(6)]
    positional_totals = [0 for _ in range(6)]

    for sequence in sequences:
        previous: str | None = None
        for position, token in enumerate(sequence):
            unigram_counts[token] += 1
            if position < len(positional_counts):
                positional_counts[position][token] += 1
                positional_totals[position] += 1
            if previous is not None:
                bigram_counts[(previous, token)] += 1
                previous_counts[previous] += 1
            previous = token

    token_total = sum(unigram_counts.values())
    vocab_size = len(vocab)
    unigram_prob = {
        token: (unigram_counts[token] + alpha) / (token_total + alpha * vocab_size)
        for token in vocab
    }
    bigram_prob: dict[tuple[str, str], float] = {}
    for previous in vocab:
        denominator = previous_counts[previous] + alpha * vocab_size
        for token in vocab:
            bigram_prob[(previous, token)] = (
                bigram_counts[(previous, token)] + alpha
            ) / denominator

    positional_prob: list[dict[str, float]] = []
    for position in range(len(positional_counts)):
        denominator = positional_totals[position] + alpha * vocab_size
        positional_prob.append(
            {token: (positional_counts[position][token] + alpha) / denominator for token in vocab}
        )

    return SyntheticNgramModel(
        vocabulary=vocab,
        unigram_prob=unigram_prob,
        bigram_prob=bigram_prob,
        positional_prob=tuple(positional_prob),
    )
