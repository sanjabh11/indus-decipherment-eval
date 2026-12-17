import json

import pytest

from indus_eval import v3_cli, v3_power


def test_extended(tmp_path):
    out = tmp_path / "extended"
    assert (
        v3_cli.main(
            [
                "audit-calibration-v3",
                "--out",
                str(out),
                "--full-grid",
                "--diagnostics",
                "--search-sweep",
            ]
        )
        == 0
    )
    card = json.loads((out / "audit_card.json").read_text())
    assert len(card["common_seed_sensitivity_not_variance"]) == 27
    assert len(card["horizon"]) == 36
    assert card["horizon"][7]["status"] == "inconclusive"
    assert card["mutation_receipt"]["breaks_result"]
    assert len(card["attacks"]) == 2
    assert len((out / "sign_evidence.jsonl").read_text().splitlines()) == 192


@pytest.mark.parametrize("ok", [True, False])
def test_statistics_gate(monkeypatch, tmp_path, ok):
    monkeypatch.setattr(v3_power, "power", lambda n: {"qualified": ok})
    monkeypatch.setattr(v3_cli, "validation", lambda: {"passed": True})
    assert v3_cli.main(["validate-statistics", "--out", str(tmp_path)]) == (0 if ok else 1)


def test_primary_stop(monkeypatch, tmp_path):
    monkeypatch.setattr(v3_cli, "joint", lambda *args: {"pass": False})
    assert v3_cli.main(["audit-calibration-v3", "--out", str(tmp_path / "bad")]) == 2
    assert not (tmp_path / "bad").exists()


def test_sidecar(monkeypatch, tmp_path):
    monkeypatch.setattr(v3_cli, "REG", tmp_path)
    (tmp_path / "registry_v3.yaml").write_text("changed")
    (tmp_path / "registry_v3.sha256").write_text("stale")
    with pytest.raises(ValueError, match="sidecar"):
        v3_cli.verify()


def test_diagnostics_do_not_alter_confirmatory_decisions(tmp_path):
    base_out = tmp_path / "base"
    diag_out = tmp_path / "diag"
    assert v3_cli.main(["audit-calibration-v3", "--out", str(base_out)]) == 0
    assert v3_cli.main(["audit-calibration-v3", "--diagnostics", "--out", str(diag_out)]) == 0
    base = json.loads((base_out / "audit_card.json").read_text())
    diag = json.loads((diag_out / "audit_card.json").read_text())
    assert base["primary"] == diag["primary"]
    assert base["passed"] == diag["passed"]
    assert base["mutation_receipt"] == diag["mutation_receipt"]
    assert base["false_positives"] == diag["false_positives"]
    for label in base["cases"]:
        assert "diagnostics" not in base["cases"][label]
        assert set(diag["cases"][label]["diagnostics"]) == {"ipa", "allograph", "cmi"}
        for field in ("status", "effect", "bca", "bca_reason", "e", "order_advantage"):
            assert base["cases"][label][field] == diag["cases"][label][field]
