import numpy as np
import pytest

from indus_eval.v3_data import IDENTITY, WRONG_KEY, losses, sample
from indus_eval.v3_metrics import blind, kl, metrics, nsb


def test_entropy_limits() -> None:
    assert nsb(np.array([1, 0])) == pytest.approx(0.5, abs=1e-5)
    assert nsb(np.array([0, 0])) is None
    assert nsb(np.array([500, 500])) == pytest.approx(1, abs=0.003)
    assert nsb(np.array([100])) == 0
    with pytest.raises(ValueError):
        nsb(np.array([-1, 2]))
    assert kl(np.array([0.5, 0.5]), np.array([0.75, 0.25])) == pytest.approx(0.20751875)


def test_evidence_is_grouped_and_key_free() -> None:
    ref, t, x, _ = sample(42, 256, 0, 0)
    good = metrics(ref, t, x, IDENTITY)
    bad = metrics(ref, t, x, WRONG_KEY)
    for field in ("agreement", "non_circular_structural_score", "nsb_gain"):
        assert good[field] == bad[field]
    assert good["non_circular_structural_score"] == pytest.approx(blind(t, x).mean())
    assert good["reading_induced_delta"] - bad["reading_induced_delta"] == pytest.approx(
        (losses(ref, x, WRONG_KEY) - losses(ref, x, IDENTITY)).mean()
    )
    assert metrics(ref, t[::-1][:30], x, IDENTITY)["reading_induced_delta"] == pytest.approx(
        good["reading_induced_delta"]
    )
    assert good["nsb_gain"] > 0
    assert good["kl_forward"] < bad["kl_forward"]
    for sign, evidence in enumerate(good["signs"]):
        assert evidence["groups"] == int(np.any(x == sign, axis=1).sum())
        assert len(evidence["fold_tokens"]) == 3


def test_no_bigrams() -> None:
    rows = np.full((12, 8), -1, dtype=np.int64)
    rows[:, 0] = np.arange(12)
    result = metrics(rows, rows, rows, IDENTITY)
    assert result["nsb_gain"] is None
    assert result["kl_forward"] is None
    assert result["agreement"] is None


def test_reverse_direction_and_duplicate_witnesses() -> None:
    rows = np.full((12, 8), -1, dtype=np.int64)
    rows[:, :2] = [1, 2]
    result = metrics(rows, rows, rows, IDENTITY)
    assert result["kl_forward"] == 0
    assert result["kl_backward"] > 0
    seen = result["signs"][1]
    assert seen["witness_folds"] == 1
    assert seen["agreement"] is None
    assert seen["abstention_reason"] == "insufficient_fold_overlap"
    varied = rows.copy()
    varied[:6, 0] = 3
    signs = metrics(rows, varied, rows, IDENTITY)["signs"]
    assert signs[1]["non_circular_structural_score"] != signs[2]["non_circular_structural_score"]
    assert result["signs"][0]["abstention_reason"] == "no_evaluation_groups"
