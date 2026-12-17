"""Variable-alphabet structural-only diagnostics for undeciphered scripts.

Strictly key-free and reference-language-free: computes held-out within-script
bigram gain (blind structural predictability) and finite-alphabet NSB bigram
entropy vs. within-record shuffled baselines for arbitrary finite sign
inventories (no 32-symbol cap). Never emits decipherment verdicts.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from itertools import pairwise
from typing import Any

import numpy as np

from ..empirical.engine import transitive_split
from ..empirical.parsers import EmpiricalRecord
from ..v3_metrics import nsb

_MAX_DENSE_VOCAB = 1024


def _pair_counts_vector(
    sequences: Sequence[tuple[int, ...]],
    vocab_size: int,
) -> np.ndarray[Any, np.dtype[np.int64]]:
    """Build exact V*V bigram count vector (retaining zero-count bins)."""
    k = vocab_size * vocab_size
    if vocab_size > _MAX_DENSE_VOCAB:
        raise ValueError(
            f"vocab_size={vocab_size} exceeds dense NSB alphabet cap {_MAX_DENSE_VOCAB}"
        )
    counts = np.zeros(k, dtype=np.int64)
    for seq in sequences:
        for a, b in pairwise(seq):
            counts[a * vocab_size + b] += 1
    return counts


def _blind_bigram_gain(
    train_seqs: Sequence[tuple[int, ...]],
    eval_seqs: Sequence[tuple[int, ...]],
    vocab_size: int,
    alpha: float = 0.1,
) -> float | None:
    """Key-free within-script bigram gain over held-out unigram (bits/token)."""
    if not train_seqs or not eval_seqs or vocab_size <= 0:
        return None
    uni: Counter[int] = Counter()
    start: Counter[int] = Counter()
    bi: Counter[tuple[int, int]] = Counter()
    row_totals: Counter[int] = Counter()
    for seq in train_seqs:
        if not seq:
            continue
        start[seq[0]] += 1
        for tok in seq:
            uni[tok] += 1
        for a, b in pairwise(seq):
            bi[(a, b)] += 1
            row_totals[a] += 1

    total_uni = sum(uni.values()) + alpha * vocab_size
    total_start = sum(start.values()) + alpha * vocab_size
    gains: list[float] = []
    for seq in eval_seqs:
        if not seq:
            continue
        uni_loss = 0.0
        bi_loss = 0.0
        for idx, tok in enumerate(seq):
            p_uni = (uni[tok] + alpha) / total_uni
            uni_loss += float(-np.log2(max(p_uni, 1e-12)))
            if idx == 0:
                p_bi = (start[tok] + alpha) / total_start
            else:
                prev = seq[idx - 1]
                p_bi = (bi[(prev, tok)] + alpha) / (row_totals[prev] + alpha * vocab_size)
            bi_loss += float(-np.log2(max(p_bi, 1e-12)))
        gains.append((uni_loss - bi_loss) / len(seq))
    return float(np.mean(gains)) if gains else None


def evaluate_structural_only(
    records: Sequence[EmpiricalRecord],
    *,
    corpus_id: str,
    seed: int = 42,
) -> dict[str, Any]:
    """Run variable-alphabet key-free structural diagnostics on an undeciphered corpus."""
    non_empty = tuple(r for r in records if r.tokens)
    if not non_empty:
        raise ValueError(f"no non-empty records for structural-only corpus {corpus_id}")

    vocab = sorted({tok for r in non_empty for tok in r.tokens})
    tok_to_id = {tok: idx for idx, tok in enumerate(vocab)}
    vocab_size = len(vocab)

    part = transitive_split(non_empty, seed=seed)
    ref_seqs = [tuple(tok_to_id[t] for t in r.tokens) for r in part.reference if r.tokens]
    eval_seqs = [tuple(tok_to_id[t] for t in r.tokens) for r in part.evaluation if r.tokens]

    blind_gain = _blind_bigram_gain(ref_seqs, eval_seqs, vocab_size=vocab_size)

    rng = np.random.default_rng(seed)
    shuffled_eval: list[tuple[int, ...]] = []
    for seq in eval_seqs:
        arr = np.array(seq, dtype=np.int64)
        if len(arr) > 1:
            rng.shuffle(arr)
        shuffled_eval.append(tuple(int(v) for v in arr))

    nsb_obs: float | None = None
    nsb_shuf: float | None = None
    nsb_gain: float | None = None
    nsb_note: str | None = None
    if vocab_size <= _MAX_DENSE_VOCAB:
        obs_pairs = _pair_counts_vector(eval_seqs, vocab_size)
        shuf_pairs = _pair_counts_vector(shuffled_eval, vocab_size)
        nsb_obs = nsb(obs_pairs)
        nsb_shuf = nsb(shuf_pairs)
        if nsb_obs is not None and nsb_shuf is not None:
            nsb_gain = float(nsb_shuf - nsb_obs)
    else:
        nsb_note = f"vocab_size={vocab_size} exceeds dense NSB cap {_MAX_DENSE_VOCAB}"

    return {
        "corpus_id": corpus_id,
        "confirmatory_verdict": "not_applicable_structural_only",
        "seed": seed,
        "vocab_size": vocab_size,
        "record_count": len(non_empty),
        "doc_groups": len({r.doc_id for r in non_empty}),
        "components": part.component_count,
        "eval_groups": len({r.doc_id for r in part.evaluation}),
        "mean_length": round(float(np.mean([len(r.tokens) for r in non_empty])), 4),
        "blind_gain_bits_per_token": blind_gain,
        "nsb_observed_bits_per_pair": nsb_obs,
        "nsb_shuffled_bits_per_pair": nsb_shuf,
        "nsb_gain_bits_per_pair": nsb_gain,
        "nsb_note": nsb_note,
    }
