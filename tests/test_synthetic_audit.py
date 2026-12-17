import pytest

from indus_eval.audit import run_synthetic_audit
from indus_eval.cli import main
from indus_eval.cv import LeakageError
from indus_eval.registry import load_registry, registry_sha256


def test_registry_hash_sidecar_matches() -> None:
    from pathlib import Path

    assert load_registry()["seed"] == 42
    sidecar = Path("registry/registry_v1.sha256").read_text().split()[0]
    assert sidecar == registry_sha256()


def test_four_synthetic_cases_and_expected_verdicts() -> None:
    card = run_synthetic_audit(seed=42)
    assert [case["case_id"] for case in card["cases"]] == [
        "planted_cipher_positive",
        "synthetic_sigil_negative",
        "heraldic_negative",
        "within_shuffle_negative",
    ]
    verdicts = {case["case_id"]: case["verdict"] for case in card["cases"]}
    assert verdicts["planted_cipher_positive"] == "pass_positive_power"
    assert verdicts["synthetic_sigil_negative"] == "fail_specificity"
    assert verdicts["heraldic_negative"] == "fail_specificity"
    assert verdicts["within_shuffle_negative"] == "fail_specificity"

    positive = card["cases"][0]
    assert positive["metrics"]["token_coverage"] >= 0.90
    assert positive["metrics"]["order_advantage_bits"] >= 0.35
    assert positive["metrics"]["shuffle_pvalue"] <= 0.05
    assert positive["metrics"]["cross_fold_key_agreement"] >= 0.70

    for negative in card["cases"][1:]:
        assert negative["passed_positive_gate"] is False
        assert negative["metrics"]["cross_fold_key_agreement"] < 0.55


def test_injective_keys_do_not_report_degenerate_partition_ari_as_stability() -> None:
    card = run_synthetic_audit(seed=42)
    for case in card["cases"]:
        assert "cross_fold_key_ari" not in case["metrics"]
        assert "cross_fold_key_nmi" not in case["metrics"]
        assert "cross_fold_key_agreement" in case["metrics"]


def test_v1_cli_prints_fixed_case_count_when_manifest_is_v1_shape(
    tmp_path, capsys, monkeypatch
) -> None:
    out = tmp_path / "v1-cli-out"

    def fake_write_audit_bundle(*args, **kwargs) -> dict[str, str]:
        return {"bundle_sha256": "0" * 64}

    monkeypatch.setattr("indus_eval.cli.write_audit_bundle", fake_write_audit_bundle)

    code = main(["audit-synthetic", "--out", str(out), "--seed", "42"])
    captured = capsys.readouterr()

    assert code == 0
    assert "audit_card_cases=4" in captured.out


def test_leakage_probe_raises_before_scoring() -> None:
    with pytest.raises(LeakageError):
        run_synthetic_audit(seed=42, leakage_probe=True)


def test_cli_leakage_probe_exits_nonzero_and_writes_no_artifacts(tmp_path, capsys) -> None:
    out = tmp_path / "leakage-out"
    code = main(["audit-synthetic", "--out", str(out), "--seed", "42", "--leakage-probe"])
    captured = capsys.readouterr()
    assert code == 2
    assert "LeakageError" in captured.err
    assert not out.exists() or list(out.iterdir()) == []


def test_positive_fixture_retains_enough_exact_unique_texts_for_fold_induction() -> None:
    from indus_eval.cv import dedupe_exact_text
    from indus_eval.fixtures import synthetic_cases
    from indus_eval.schema import flatten_artifacts

    case = synthetic_cases()[0]
    rows, _ = flatten_artifacts(case.artifacts, case_id=case.case_id)
    unique, _ = dedupe_exact_text(rows)
    assert len(unique) >= 30
