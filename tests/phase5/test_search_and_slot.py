"""Tests for Phase 5D matched-capacity search control and slot-grammar control."""

from __future__ import annotations

import pytest

from indus_eval.phase5.search_control import run_matched_capacity_search
from indus_eval.phase5.slot_grammar import evaluate_slot_grammar, generate_slot_grammar_corpus


def test_matched_capacity_search_logs_thresholds_and_blocks_overfit() -> None:
    res = run_matched_capacity_search(budgets=(100, 1000), groups=48, seed=42, case="shuffle")
    assert res["passed"] is True
    assert res["any_online_ebh_rejected"] is False
    assert len(res["rows"]) == 2
    r1, r2 = res["rows"]
    assert r1["budget"] == 100
    assert r2["budget"] == 1000
    assert r2["tuning_inflation_bits"] >= r1["tuning_inflation_bits"]
    assert r1["per_claim_e_floor"] == 40.0
    assert r1["online_ebh_threshold"] == 40.0
    assert r2["online_ebh_threshold"] == 120.0
    assert r1["batch_ebh_m_over_k_alpha"] == 40.0
    assert r2["batch_ebh_m_over_k_alpha"] == 20.0
    assert r1["status"] != "supported"
    assert r2["status"] != "supported"
    with pytest.raises(ValueError):
        run_matched_capacity_search(budgets=(1000, 100))


def test_slot_grammar_indus_length_and_fails_closed() -> None:
    ref, eval_x, stats = generate_slot_grammar_corpus(n_ref=256, n_eval=48, seed=42)
    assert len(ref) == 256
    assert len(eval_x) == 48
    assert 3.5 <= stats["mean_eval_length"] <= 4.6

    res = evaluate_slot_grammar(n_ref=512, n_eval=64, seed=42)
    assert res["control"] == "slot_grammar_sigil"
    assert res["groups"] == 64
    assert res["status"] != "supported"
    assert res["passed"] is True
    with pytest.raises(ValueError):
        generate_slot_grammar_corpus(n_ref=0, n_eval=10)
