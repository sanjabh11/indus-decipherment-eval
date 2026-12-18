"""Tests for Phase 5D Monte Carlo null FPR bounds and power curves."""

from __future__ import annotations

import pytest

from indus_eval.phase5.null_power import (
    clopper_pearson_lower,
    clopper_pearson_upper,
    run_null_suite,
    run_power_curve,
)


def test_clopper_pearson_bounds_and_validation() -> None:
    ub_0_200 = clopper_pearson_upper(0, 200, confidence=0.95)
    assert 0.014 < ub_0_200 < 0.016
    ub_0_300 = clopper_pearson_upper(0, 300, confidence=0.95)
    assert ub_0_300 < 0.0100
    assert clopper_pearson_upper(10, 10) == 1.0
    assert clopper_pearson_lower(0, 10) == 0.0
    assert clopper_pearson_lower(10, 10) > 0.7
    with pytest.raises(ValueError):
        clopper_pearson_upper(5, 0)
    with pytest.raises(ValueError):
        clopper_pearson_lower(-1, 10)


def test_null_suite_fast_smoke_and_invalid() -> None:
    res = run_null_suite(trials=10, groups=48, seed=42, case="decoy")
    assert res["trials"] == 10
    assert res["false_positives"] == 0
    assert res["fpr"] == 0.0
    assert res["clopper_pearson_95_ub"] < 0.30
    with pytest.raises(ValueError):
        run_null_suite(trials=0)


def test_power_curve_floor_abstention_and_monotonicity() -> None:
    rows = run_power_curve(
        group_grid=(16, 24, 32, 64),
        noise_grid=(0, 75),
        trials_per_cell=3,
        seed=42,
    )
    assert len(rows) == 8
    by_key = {(r["groups"], r["noise_pct"]): r for r in rows}
    # Below 32 groups must fail closed to inconclusive (0 power).
    assert by_key[(16, 0)]["power"] == 0.0
    assert by_key[(16, 0)]["inconclusive"] == 3
    assert by_key[(24, 0)]["power"] == 0.0
    assert by_key[(24, 0)]["inconclusive"] == 3
    # At G=64, 0% noise passes cleanly and beats 75% noise.
    assert by_key[(64, 0)]["power"] >= by_key[(64, 75)]["power"]
    assert by_key[(64, 0)]["power"] > 0.5
    with pytest.raises(ValueError):
        run_power_curve(trials_per_cell=0)
