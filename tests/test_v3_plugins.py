import json

import numpy as np
import pytest

from indus_eval.v3_data import sample
from indus_eval.v3_plugins import IPA, conditional_bits, diagnostics


def test_known_conditional_information():
    bit = np.array([0, 1, 0, 1])
    assert conditional_bits(bit, bit, np.zeros_like(bit)) == pytest.approx(1.0)
    assert conditional_bits(bit, bit, bit) == pytest.approx(0.0)


def test_diagnostics_are_reproducible_across_duplicate_witnesses():
    _, _, x, _ = sample(42, 256, 0, 0)
    original = x.copy()
    report = diagnostics(x)
    assert json.dumps(report, allow_nan=False)
    assert np.array_equal(x, original)
    assert report == diagnostics(np.vstack((x[::-1], x[:5])))
    assert len(set(IPA)) == 32
    assert report["ipa"]["feature_set"] == "spe+"
    assert report["ipa"]["tokens"] == 32
    assert report["ipa"]["mean_adjacent_distance"] > 0
    assert report["allograph"]["perturbed_groups"] > 0
    assert report["allograph"]["graph_nodes"] == 32
    assert report["allograph"]["graph_edges"] == 80
    assert all("graph_nodes" in row for row in report["allograph"]["split_merge_sweep"])
    assert report["cmi"]["groups"] == len(x)
    assert 0 < report["cmi"]["permutation_p"] <= 1


def test_no_support_abstains():
    for x in (np.empty((0, 8), dtype=np.int64), np.zeros((40, 8), dtype=np.int64)):
        assert all(item["status"] == "abstain" for item in diagnostics(x).values())


def test_abstention_is_specific_to_the_missing_evidence(monkeypatch):
    x = np.full((32, 8), -1, dtype=np.int64)
    x[:, 0] = np.arange(32)
    assert diagnostics(x)["ipa"]["status"] == "abstain"
    x[:, 1] = x[:, 0]
    x[:, 0] = 0
    monkeypatch.setattr("indus_eval.v3_plugins._features", lambda: None)
    report = diagnostics(x)
    assert report["ipa"]["status"] == "abstain"
    assert report["cmi"]["status"] == "abstain"
    assert report["allograph"]["perturbed_groups"] == 32


def test_allograph_abstains_when_networkx_missing(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "networkx":
            raise ImportError("no networkx")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    x = np.full((32, 8), -1, dtype=np.int64)
    x[:, :2] = np.column_stack((np.arange(32), (np.arange(32) + 1) % 32))
    assert diagnostics(x)["allograph"] == {"status": "abstain", "reason": "networkx unavailable"}


@pytest.mark.parametrize("token", [-2, 32])
def test_invalid_token_rejected(token):
    with pytest.raises(ValueError):
        diagnostics(np.full((32, 8), token, dtype=np.int64))
