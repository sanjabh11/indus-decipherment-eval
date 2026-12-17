import numpy as np
import pytest

from indus_eval.v3_data import sample
from indus_eval.v3_metrics import blind, kl, nsb
from indus_eval.v3_search import attack


def test_nsb():
    assert nsb(np.array([100])) == 0
    assert nsb(np.array([1, 0])) == pytest.approx(0.5, abs=1e-5)
    assert nsb(np.array([500, 500])) == pytest.approx(1, abs=0.003)
    assert nsb(np.array([0, 0])) is None
    with pytest.raises(ValueError):
        nsb(np.array([-1, 2]))
    p = np.array([0.5, 0.5])
    q = np.array([0.75, 0.25])
    assert kl(p, p) == 0
    assert kl(p, q) == pytest.approx(0.2075187496)
    assert kl(q, p) != kl(p, q)


@pytest.mark.parametrize("case", ["sigil", "shuffle"])
def test_attack(case):
    r, t, x, _ = sample(42, 256, 0, 0, case)
    a = attack(r, t, x)
    assert [v["budget"] for v in a["curve"]] == [10, 100, 1000]
    assert not a["false_positives"]
    assert [r["submission"] for r in a["curve"]] == [1, 2, 3]
    if case == "sigil":
        assert a["curve"][1]["standalone"] == "supported"
        assert a["curve"][1]["status"] == "inconclusive"
    assert attack(r, t, x[::-1])["winners"] == a["winners"]
    assert len(blind(t, x)) == len(x)
