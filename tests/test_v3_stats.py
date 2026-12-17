import itertools
import math

import numpy as np
import pytest

from indus_eval.v3_power import decision
from indus_eval.v3_stats import batch, evalue, interval, interval_with_reason, online, validation


def test_interval() -> None:
    assert interval([0.0, 1.0] * 15) is None
    assert interval([0.1] * 32) is None
    assert interval_with_reason([0.0, 1.0] * 15) == (None, "insufficient_groups")
    assert interval_with_reason([0.1] * 32) == (None, "zero_variance")
    assert decision(np.full(32, 0.1))["bca_reason"] == "zero_variance"
    sample = [0.0, 1.0] * 16
    bounds = interval(sample)
    assert bounds is not None and bounds[0] < 0.5 < bounds[1]
    assert bounds == interval(sample)
    # Symmetric Bernoulli data have zero jackknife acceleration. Reconstruct
    # the two adjusted quantiles independently with half weight at equality.
    from statistics import NormalDist

    boot = (np.random.default_rng(42).integers(32, size=(4096, 32)) % 2).mean(1)
    normal = NormalDist()
    z = normal.inv_cdf(float((boot < 0.5).mean() + 0.5 * (boot == 0.5).mean()))
    limits = [normal.cdf(2 * z + normal.inv_cdf(p)) for p in (0.025, 0.975)]
    assert bounds == pytest.approx(np.quantile(boot, limits))


def test_betting() -> None:
    bound = math.log2(1e6)
    assert evalue([]) == pytest.approx(1)
    assert evalue([0.25] * 100) == pytest.approx(1)
    assert evalue([-bound]) == pytest.approx(1 - 2.625 / 5)
    for invalid in [math.nan, math.inf, bound + 0.1]:
        with pytest.raises(ValueError):
            evalue([invalid])
    for center in [0, 0.25]:
        stopped = []
        for path in itertools.product([center - 18, center + 18], repeat=7):
            for length in range(1, 8):
                value = evalue(path[:length])
                if value >= 2:
                    break
            stopped.append(value)
        assert sum(stopped) / len(stopped) <= 1 + 1e-12


def test_step_up() -> None:
    assert online([40, 0]) == {0}
    assert online([20, 60]) == {0, 1}
    assert batch([20, 20, 0]) == set()
    assert batch([30, 30, 0]) == {0, 1}
    with pytest.raises(ValueError):
        online([-1])


def test_validation() -> None:
    report = validation()
    assert report["passed"] is True
    scenarios = report["scenarios"]
    assert isinstance(scenarios, dict)
    for method in ("online", "batch"):
        null = scenarios[f"cluster_null_{method}"]
        assert 0 < null["upper_95"] <= 0.05
        assert 0 < null["early_stops"] < 500_000
        assert 0 < scenarios[f"cluster_mixed_{method}"]["power"] <= 1
