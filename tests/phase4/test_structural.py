"""Unit tests for variable-alphabet structural-only Phase 4 diagnostics."""

from __future__ import annotations

import numpy as np
import pytest

from indus_eval.empirical.parsers import EmpiricalRecord
from indus_eval.phase4.structural import evaluate_structural_only


def test_structural_only_variable_alphabet_exceeding_32_signs() -> None:
    """Verify alphabets > 32 signs compute blind gain and NSB without 32-sign cap."""
    vocab_size = 64
    records: list[EmpiricalRecord] = []
    # Deterministic cyclic Markov chain: sign i is followed by (i + 1) % 64
    for doc_idx in range(60):
        start = doc_idx % vocab_size
        toks = tuple(f"M{(start + step) % vocab_size:03d}" for step in range(8))
        records.append(
            EmpiricalRecord(
                corpus_id="synthetic_pe",
                doc_id=f"P{doc_idx:06d}",
                line_id=f"P{doc_idx:06d}.1",
                tokens=toks,
            )
        )
    res = evaluate_structural_only(records, corpus_id="synthetic_pe", seed=42)
    assert res["confirmatory_verdict"] == "not_applicable_structural_only"
    assert res["vocab_size"] == 64
    assert res["blind_gain_bits_per_token"] is not None
    assert res["blind_gain_bits_per_token"] > 1.0
    assert res["nsb_observed_bits_per_pair"] is not None
    assert res["nsb_shuffled_bits_per_pair"] is not None
    assert res["nsb_gain_bits_per_pair"] is not None
    assert res["nsb_gain_bits_per_pair"] > 0.0


def test_structural_only_iid_uniform_near_zero_gain() -> None:
    """Verify i.i.d. uniform sign sequences yield near-zero or negative blind gain."""
    rng = np.random.default_rng(7)
    records = [
        EmpiricalRecord(
            corpus_id="iid_50",
            doc_id=f"D{i:04d}",
            line_id=f"D{i:04d}.1",
            tokens=tuple(f"S{int(x):02d}" for x in rng.integers(0, 50, size=6)),
        )
        for i in range(80)
    ]
    res = evaluate_structural_only(records, corpus_id="iid_50", seed=42)
    assert res["confirmatory_verdict"] == "not_applicable_structural_only"
    assert res["vocab_size"] == 50
    assert res["blind_gain_bits_per_token"] is not None
    assert res["blind_gain_bits_per_token"] < 0.25


def test_structural_only_rejects_empty_records() -> None:
    with pytest.raises(ValueError, match="no non-empty records"):
        evaluate_structural_only([], corpus_id="empty", seed=42)
