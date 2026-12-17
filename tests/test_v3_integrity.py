"""Negative tests against the frozen preflight and blind selection boundary."""

import numpy as np
import pytest

from indus_eval import v3_cli, v3_data, v3_search


@pytest.mark.parametrize("col", [0, 1])
def test_collision(col):
    groups = [np.array([[1, 2]]), np.array([[3, 4]]), np.array([[5, 6]])]
    groups[-1][0, col] = groups[0][0, col]
    with pytest.raises(ValueError, match="overlap"):
        v3_data.preflight(groups)
    dup_eval = [np.array([[1, 2]]), np.array([[3, 4]]), np.array([[5, 6], [7, 8]])]
    dup_eval[-1][1, col] = dup_eval[-1][0, col]
    with pytest.raises(ValueError, match="overlap"):
        v3_data.preflight(dup_eval)


def test_drift(tmp_path, monkeypatch):
    monkeypatch.setattr(v3_cli, "inputs", lambda: {})
    out = tmp_path / "bad"
    assert v3_cli.main(["audit-calibration-v3", "--out", str(out)]) == 2
    assert not out.exists()


def test_seal_before_evaluation(monkeypatch):
    ref, t, x, _ = v3_data.sample(42, 256, 0, 0)
    seen = set()
    real = v3_search.losses

    def spy(r, rows, key):
        if rows is x:
            assert len(seen) == 1001
        else:
            assert rows is t
            seen.add(key.tobytes())
        return real(r, rows, key)

    monkeypatch.setattr(v3_search, "losses", spy)
    v3_search.attack(ref, t, x)
