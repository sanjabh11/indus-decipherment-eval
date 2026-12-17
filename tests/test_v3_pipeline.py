import numpy as np

from indus_eval.v3_data import IDENTITY, WRONG_KEY, sample
from indus_eval.v3_power import decision, evaluate, power


def test_power_contract():
    assert power(256, 2)["trials"] == 2
    assert decision(np.ones(31))["status"] == "inconclusive"
    assert decision(np.ones(40))["status"] == "inconclusive"
    for length in (0, 8):
        ref, _, rows, _ = sample(42, 256, length, 0)
        assert evaluate(ref, rows, IDENTITY, WRONG_KEY)["status"] == "supported"
        assert evaluate(ref, rows, WRONG_KEY, IDENTITY)["status"] == "unsupported"


def test_evidence():
    from indus_eval.v3_metrics import metrics
    from indus_eval.v3_plugins import diagnostics

    ref, t, x, _ = sample(42, 256, 0, 0)
    a = metrics(ref, t, x, IDENTITY)
    b = metrics(ref, t, x, WRONG_KEY)
    assert a["non_circular_structural_score"] == b["non_circular_structural_score"]
    assert len(a["signs"]) == 32
    assert set(diagnostics(x)) == {"ipa", "allograph", "cmi"}


def test_cli(tmp_path):
    from indus_eval.v3_cli import main

    out = tmp_path / "v3"
    assert main(["audit-calibration-v3", "--out", str(out)]) == 0
    assert (out / "sign_evidence.jsonl").is_file()
    assert main(["audit-calibration-v3", "--out", str(out)]) == 2
