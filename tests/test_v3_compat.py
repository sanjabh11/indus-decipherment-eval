"""Compatibility and failure boundaries for the frozen synthetic protocols."""

import json
import socket
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256

import pytest

from indus_eval import calibration, calibration_fixtures, protocol_manifest, registry
from indus_eval.cli import main
from indus_eval.cv import LeakageError


def test_v2_golden_bundle(tmp_path, capsys):
    out = tmp_path / "calibration"
    assert main(["audit-calibration", "--out", str(out), "--seed", "42"]) == 0
    manifest = json.loads((out / "manifest.json").read_bytes())
    golden = "000757d0c589db4232813c7ea41632e09d4f45862373ddf88e03500a4309b94c"
    assert manifest["bundle_sha256"] == golden
    assert f"bundle_sha256={golden}" in capsys.readouterr().out
    for name, digest in manifest["file_sha256"].items():
        assert sha256((out / name).read_bytes()).hexdigest() == digest


def test_wrong_key_cannot_expand_inventory_or_reuse_tokens(cases, monkeypatch):
    wrong = calibration.matched_wrong_key()
    wrong["extra"] = next(iter(wrong.values()))
    monkeypatch.setattr(calibration, "matched_wrong_key", lambda: wrong)
    with pytest.raises(LeakageError, match="sign inventories differ") as failure:
        calibration.validate_registry_fixture_conformance(registry.load_registry_v2(), cases)
    assert "matched-wrong key is not injective" in str(failure.value)


def test_comparator_cannot_reuse_the_correct_key(cases, monkeypatch):
    monkeypatch.setattr(calibration, "matched_wrong_key", calibration.correct_key)
    with pytest.raises(LeakageError, match="fixed point"):
        calibration.validate_registry_fixture_conformance(registry.load_registry_v2(), cases)


def test_comparator_cannot_swap_positional_classes(cases, monkeypatch):
    wrong = calibration.matched_wrong_key()
    signs = {token: sign for sign, token in wrong.items()}
    first = signs[calibration.OPENERS[0]]
    last = signs[calibration.CLOSERS[0]]
    wrong[first], wrong[last] = wrong[last], wrong[first]
    monkeypatch.setattr(calibration, "matched_wrong_key", lambda: wrong)
    with pytest.raises(LeakageError, match="preserve the opener positional class"):
        calibration.validate_registry_fixture_conformance(registry.load_registry_v2(), cases)


def test_insufficient_evaluation_forms(monkeypatch):
    monkeypatch.setattr(calibration_fixtures, "plaintext_partitions", lambda: {"evaluation": ()})
    with pytest.raises(ValueError, match="exactly 64 distinct forms"):
        calibration_fixtures._positive_evaluation_artifacts()


def test_impossible_derangement_stops_after_draw_limit(monkeypatch):
    row = calibration_fixtures._artifact(
        case="repeated", index=0, signs=("S001",) * 3, mould_index=0
    )
    monkeypatch.setattr(calibration_fixtures, "_positive_evaluation_artifacts", lambda: (row,))
    with pytest.raises(ValueError, match=r"could not derange.*after 64 draws"):
        calibration_fixtures._shuffled_positive_artifacts()


def test_control_inventory_cannot_exceed_vocabulary():
    signs = tuple(f"S{i:03d}" for i in range(1, len(calibration.TOKENS) + 2))
    row = calibration_fixtures._artifact(case="extra", index=0, signs=signs, mould_index=0)
    with pytest.raises(ValueError, match="more signs than tokens"):
        calibration_fixtures.control_rank_key((row,))


def test_offline_guard():
    with pytest.raises(AssertionError, match="network access forbidden"):
        socket.getaddrinfo("localhost", 80)
    with socket.socket() as client, pytest.raises(AssertionError, match="network access forbidden"):
        client.connect(("127.0.0.1", 80))


@pytest.mark.parametrize("sidecar,reason", [(None, "missing"), (" ", "empty"), ("bad", "match")])
def test_invalid_integrity_receipts(tmp_path, monkeypatch, sidecar, reason):
    document = tmp_path / "fixture.yaml"
    document.write_bytes(b"{}")
    if sidecar is not None:
        document.with_suffix(".sha256").write_text(sidecar)
    with pytest.raises(ValueError, match=reason):
        registry.verify_registry_sidecar(document, "fixture")
    monkeypatch.setattr(protocol_manifest, "PROTOCOL_MANIFEST_PATH", document)
    with pytest.raises(ValueError, match=reason):
        protocol_manifest.verify_protocol_manifest()


def test_valid_digest_cannot_authorize_non_mapping(tmp_path):
    path = tmp_path / "fixture.yaml"
    path.write_bytes(b"[]")
    path.with_suffix(".sha256").write_text(sha256(path.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="YAML mapping"):
        registry._load_yaml_mapping(path, "fixture")


def test_missing_manifest_aborts_cli_before_output(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(protocol_manifest, "PROTOCOL_MANIFEST_PATH", tmp_path / "missing.json")
    out = tmp_path / "cards"
    assert main(["audit-calibration", "--out", str(out), "--seed", "42"]) == 2
    assert "protocol manifest is missing" in capsys.readouterr().err
    assert not out.exists()


def test_missing_source_cannot_be_certified(monkeypatch):
    monkeypatch.setattr(protocol_manifest, "_SOURCE_FILES", ("missing-source.py",))
    with pytest.raises(ValueError, match="source files are missing"):
        protocol_manifest.build_protocol_manifest()


@pytest.fixture(scope="module")
def cases():
    return calibration_fixtures.calibration_cases()


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("partition_names", [], "partition names"),
        ("round_robin_pattern", [], "round_robin_pattern"),
        ("template_constraints.opener_core_compatibility", {}, "opener/core"),
        ("template_constraints.core_closer_compatibility", {}, "core/closer"),
    ],
)
def test_partition_drift(cases, field, value, reason):
    spec = deepcopy(registry.load_registry_v2())
    target = spec["fixture_generation"]["plaintext_partitions"]
    *parents, key = field.split(".")
    for parent in parents:
        target = target[parent]
    target[key] = value
    with pytest.raises(LeakageError, match=reason):
        calibration.validate_registry_fixture_conformance(spec, cases)


@pytest.mark.parametrize(
    "field,reason",
    [
        ("clean_rows", "clean row count"),
        ("damaged_rows", "damaged row count"),
        ("distinct_evaluation_forms_expected", "unique evaluation form count"),
        ("minimum_exact_unique_evaluation_texts", "below the frozen minimum"),
    ],
)
def test_planted_count_drift(cases, field, reason):
    spec = deepcopy(registry.load_registry_v2())
    spec["fixture_generation"]["planted_evaluation"][field] += 1000
    with pytest.raises(LeakageError, match=reason):
        calibration.validate_registry_fixture_conformance(spec, cases)


def test_missing_cases_report_all_required_controls():
    with pytest.raises(LeakageError, match="case_order") as failure:
        calibration.validate_registry_fixture_conformance(registry.load_registry_v2(), ())
    assert "positive or matched-wrong case is missing" in str(failure.value)
    assert "synthetic_sigil_structured_negative row count" in str(failure.value)


def test_key_identity_and_comparator_drift(cases):
    changed = [
        replace(case, key_id="unknown", comparator_key_id="unknown", key={})
        if case.case_id.startswith("planted_cipher_")
        else case
        for case in cases
    ]
    with pytest.raises(LeakageError, match="correct key id") as failure:
        calibration.validate_registry_fixture_conformance(registry.load_registry_v2(), changed)
    for reason in (
        "matched wrong key id",
        "positive comparator identity",
        "wrong-key comparator identity",
        "correct case key",
        "wrong case key",
    ):
        assert reason in str(failure.value)


def test_mould_collision_and_undisturbed_shuffle(cases):
    positive = next(case for case in cases if case.case_id == "planted_cipher_correct_key")
    rows = list(positive.artifacts)
    rows[0] = rows[0].model_copy(update={"mould_family_id": rows[3].mould_family_id})
    changed = [
        replace(case, artifacts=tuple(rows))
        if case is positive
        else replace(case, artifacts=positive.artifacts[: len(case.artifacts)])
        if case.case_id == "within_shuffle_structured_negative"
        else case
        for case in cases
    ]
    with pytest.raises(LeakageError, match="multiple distinct forms") as failure:
        calibration.validate_registry_fixture_conformance(registry.load_registry_v2(), changed)
    assert "not triplicated" in str(failure.value)
    assert "not position-by-position deranged" in str(failure.value)


def test_control_key_coverage_and_injectivity(cases):
    changed = [
        replace(case, key={"unknown": "a", "other": "a"})
        if case.case_id == "heraldic_structured_negative"
        else case
        for case in cases
    ]
    with pytest.raises(LeakageError, match="cover observed signs") as failure:
        calibration.validate_registry_fixture_conformance(registry.load_registry_v2(), changed)
    assert "not injective" in str(failure.value)
    assert "full frozen token vocabulary" in str(failure.value)


def test_null_resolution_requires_plus_one(cases):
    spec = deepcopy(registry.load_registry_v2())
    spec["statistics"]["null_resolution"] = 0
    with pytest.raises(LeakageError, match="plus-one"):
        calibration.validate_registry_fixture_conformance(spec, cases)


def test_invalid_seed_aborts_before_scoring(monkeypatch):
    monkeypatch.setattr(calibration, "load_registry_v2", lambda: {"seed": -1})
    with pytest.raises(LeakageError, match="registry seed"):
        calibration.run_calibration_audit(seed=42)


def test_incomplete_plaintext_alphabet(monkeypatch):
    monkeypatch.setattr(calibration_fixtures, "OPENERS", ())
    with pytest.raises(ValueError, match="alphabet mismatch"):
        calibration_fixtures.plaintext_alphabet_check()


@pytest.mark.parametrize(
    "factory", [calibration_fixtures._sigil_artifacts, calibration_fixtures._heraldic_artifacts]
)
def test_invalid_control_lengths(factory):
    with pytest.raises(ValueError, match="unsupported matched control row length"):
        factory((100,))


def test_missing_required_metric_is_not_zero():
    with pytest.raises(TypeError, match="not numeric"):
        calibration._required_metric_float(None, "score")
