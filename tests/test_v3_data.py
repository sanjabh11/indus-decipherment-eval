import json

import numpy as np
import pytest

from indus_eval.v3_data import IDENTITY, WRONG_KEY, losses, sample


@pytest.mark.parametrize("case", ["positive", "sigil", "heraldic", "shuffle", "decoy"])
def test_partitions(case: str) -> None:
    ref, tune, test, info = sample(72, 400, 0, 25, case)
    assert (ref.shape, tune.shape, test.shape) == ((2048, 8), (256, 8), (400, 8))
    sets = [set(map(tuple, rows)) for rows in (ref, tune, test)]
    assert not (sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])
    assert len(sets[2]) == 400
    assert info["decoys"] == 512
    assert json.loads(json.dumps(info)) == info
    again = sample(72, 400, 0, 25, case)
    assert info == again[3]
    for rows, other in zip((ref, tune, test), again[:3], strict=True):
        np.testing.assert_array_equal(rows, other)
        assert np.all((rows >= -1) & (rows < 32))
        assert np.all(np.diff((rows >= 0).astype(int), axis=1) <= 0)


def test_short_support_and_score() -> None:
    ref, _, test, info = sample(8, 200, 1, 0)
    assert 0 < len(test) < 32
    assert info["shortfall"] == 200 - len(test)
    assert np.all(test[:, 1:] == -1)
    assert np.all(np.isfinite(losses(ref, test, IDENTITY)))
    ref, _, test, _ = sample(92, 500, 8, 0)
    assert losses(ref, test, IDENTITY).mean() < losses(ref, test, WRONG_KEY).mean()


def test_noise_preserves_heldout_and_lengths() -> None:
    ref, tune, test, _ = sample(37, 500, 0, 0)
    for noise in (25, 50, 75):
        noisy, tuning, evaluation, _ = sample(37, 500, 0, noise)
        np.testing.assert_array_equal(noisy >= 0, ref >= 0)
        np.testing.assert_array_equal(tune, tuning)
        np.testing.assert_array_equal(test, evaluation)


def test_mixed_lengths_match_design() -> None:
    _, _, test, _ = sample(41, 200, 0, 0)
    counts = np.bincount((test >= 0).sum(axis=1), minlength=9)[1:]
    np.testing.assert_array_equal(counts, [12, 34, 54, 40, 30, 18, 8, 4])


def test_hand_score() -> None:
    rows = np.array([[1, 2, -1, -1, -1, -1, -1, -1]])
    assert losses(rows, rows, IDENTITY, 1)[0] == pytest.approx(np.log2(33 / 2))
    with pytest.raises(ValueError):
        losses(rows, rows, IDENTITY, 0)
