import json
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from indus_eval.audit import (
    render_calibration_html,
    render_calibration_markdown,
    run_calibration_audit,
)
from indus_eval.calibration import score_calibration_case
from indus_eval.calibration_fixtures import (
    BRIDGES,
    CLOSERS,
    CORES,
    OPENERS,
    CalibrationCase,
    calibration_cases,
    correct_key,
    matched_wrong_key,
    plaintext_partitions,
)
from indus_eval.fixtures import TOKENS
from indus_eval.protocol_manifest import ProtocolManifestDriftError, verify_protocol_manifest
from indus_eval.registry import load_registry_v2, registry_v2_sha256
from indus_eval.schema import Artifact, Face, Line, SignSequence


@pytest.fixture(scope="module")
def calibration_card() -> dict:
    return run_calibration_audit(seed=42)


def test_registry_v2_sidecar_matches_content_hash() -> None:
    sidecar = Path("registry/registry_v2.sha256").read_text(encoding="utf-8").split()[0]

    assert sidecar == registry_v2_sha256()


def test_protocol_manifest_sidecar_and_live_implementation_conformance() -> None:
    raw = Path("registry/protocol_manifest_v2.json").read_bytes()
    sidecar = Path("registry/protocol_manifest_v2.sha256").read_text(encoding="utf-8").split()[0]

    assert sidecar == sha256(raw).hexdigest()
    assert verify_protocol_manifest() == sidecar


def test_protocol_manifest_fails_closed_on_implementation_drift(monkeypatch) -> None:
    import indus_eval.protocol_manifest as protocol_manifest

    original_file_sha256 = protocol_manifest._file_sha256

    def drifting_file_sha256(path: Path) -> str:
        if path.name == "calibration.py":
            return "0" * 64
        return original_file_sha256(path)

    monkeypatch.setattr(protocol_manifest, "_file_sha256", drifting_file_sha256)
    with pytest.raises(ProtocolManifestDriftError, match="drift"):
        protocol_manifest.verify_protocol_manifest()


def test_protocol_manifest_binds_the_frozen_registry_file_hash() -> None:
    manifest = json.loads(Path("registry/protocol_manifest_v2.json").read_text(encoding="utf-8"))

    assert manifest["registry_file"] == "registry/registry_v2.yaml"
    assert manifest["registry_sha256"] == registry_v2_sha256()
    assert set(manifest["runtime_config_sha256"]) == {".python-version", "pyproject.toml"}
    assert all(len(value) == 64 for value in manifest["runtime_config_sha256"].values())
    assert len(manifest["implementation_source_sha256"]) == 21
    assert "src/indus_eval/__init__.py" in manifest["implementation_source_sha256"]
    registry = load_registry_v2()
    insufficiency = registry["thresholds"]["insufficiency"]
    assert insufficiency["min_fold_pairs_with_sufficient_overlap"] == 1
    assert insufficiency["sufficient_fold_pair_overlap_definition"] == (
        "at_least_two_shared_observed_signs"
    )
    assert insufficiency["missing_fold_overlap_is_null_not_zero"] is True


def test_registry_fixture_conformance_rejects_structured_control_key_drift() -> None:
    from indus_eval.calibration import validate_registry_fixture_conformance
    from indus_eval.cv import LeakageError

    cases = list(calibration_cases())
    sigil_index = next(
        index
        for index, case in enumerate(cases)
        if case.case_id == "synthetic_sigil_structured_negative"
    )
    drifted_key = dict(cases[sigil_index].key)
    first_sign = sorted(drifted_key)[0]
    drifted_key[first_sign] = "ni" if drifted_key[first_sign] != "ni" else "ra"
    cases[sigil_index] = replace(cases[sigil_index], key=drifted_key)

    with pytest.raises(LeakageError, match="control key"):
        validate_registry_fixture_conformance(load_registry_v2(), cases)


def test_reference_tuning_evaluation_partitions_have_zero_exact_normalized_overlap() -> None:
    partitions = plaintext_partitions()

    assert set(partitions) == {"reference", "tuning", "evaluation"}
    assert all(len(partition) > 0 for partition in partitions.values())
    reference = set(partitions["reference"])
    tuning = set(partitions["tuning"])
    evaluation = set(partitions["evaluation"])
    assert reference.isdisjoint(tuning)
    assert reference.isdisjoint(evaluation)
    assert tuning.isdisjoint(evaluation)
    assert len(evaluation) >= 30


def test_matched_wrong_key_preserves_positional_classes_with_no_fixed_points() -> None:
    correct = correct_key()
    wrong = matched_wrong_key()
    token_to_sign = {token: sign for sign, token in correct.items()}

    assert set(wrong) == set(correct)
    assert set(wrong.values()) == set(correct.values())
    assert all(wrong[sign] != correct[sign] for sign in correct)
    for positional_class in (OPENERS, CORES, BRIDGES, CLOSERS):
        assert {wrong[token_to_sign[token]] for token in positional_class} == set(positional_class)


def test_structured_negative_length_distribution_exactly_matches_positive() -> None:
    cases = {case.case_id: case for case in calibration_cases()}

    def lengths(case_id: str) -> Counter[int]:
        return Counter(
            len(artifact.faces[0].lines[0].sequence.signs)
            for artifact in cases[case_id].artifacts[:192]
        )

    expected = lengths("planted_cipher_correct_key")
    assert lengths("synthetic_sigil_structured_negative") == expected
    assert lengths("heraldic_structured_negative") == expected
    assert lengths("within_shuffle_structured_negative") == expected


def test_positive_evaluation_uses_every_form_once_per_independent_mould() -> None:
    correct = correct_key()
    token_to_sign = {token: sign for sign, token in correct.items()}
    expected = {
        tuple(token_to_sign[token] for token in plaintext)
        for plaintext in plaintext_partitions()["evaluation"]
    }
    correct_case = calibration_cases()[0]
    clean = [
        artifact
        for artifact in correct_case.artifacts
        if artifact.faces[0].is_complete
        and not any(artifact.faces[0].lines[0].lacuna_mask)
    ]
    actual = {artifact.faces[0].lines[0].sequence.signs for artifact in clean}

    assert len(clean) == 192
    assert actual == expected
    by_mould: dict[str, set[tuple[str, ...]]] = {}
    for artifact in clean:
        by_mould.setdefault(artifact.mould_family_id, set()).add(
            artifact.faces[0].lines[0].sequence.signs
        )
    assert len(by_mould) == 64
    assert all(len(signs) == 1 for signs in by_mould.values())


def test_within_shuffle_control_preserves_multiset_but_deranges_every_position() -> None:
    cases = {case.case_id: case for case in calibration_cases()}
    positive = cases["planted_cipher_correct_key"].artifacts[:192]
    shuffled = cases["within_shuffle_structured_negative"].artifacts

    assert len(shuffled) == len(positive)
    for source, shuffled_artifact in zip(positive, shuffled, strict=True):
        source_signs = source.faces[0].lines[0].sequence.signs
        shuffled_signs = shuffled_artifact.faces[0].lines[0].sequence.signs
        assert Counter(shuffled_signs) == Counter(source_signs)
        assert all(
            shuffled != original
            for shuffled, original in zip(shuffled_signs, source_signs, strict=True)
        )


def test_positive_data_quality_accounts_for_quarantined_duplicate_witnesses(
    calibration_card,
) -> None:
    cases = {case["case_id"]: case for case in calibration_card["cases"]}
    quality = cases["planted_cipher_correct_key"]["data_quality"]

    assert quality["clean_primary_input_rows"] == 192
    assert quality["witness_rows_total_including_quarantine"] == 194
    assert quality["canonical_evaluation_rows"] == 64
    assert quality["exact_duplicate_rows_removed_from_primary"] == 128
    assert quality["witness_rows_represented_by_canonical_texts"] == 194
    assert quality["duplicate_witness_rows_beyond_canonical"] == 130
    assert quality["quarantined_rows"] == 2
    assert quality["quarantined_rows_with_clean_exact_text_witness"] == 2
    assert quality["quarantined_rows_without_clean_exact_text_witness"] == 0
    assert quality["coverage_gate_row_weighting"] == "canonical_exact_text_rows_unweighted"
    correct_metrics = cases["planted_cipher_correct_key"]["metrics"]
    assert correct_metrics["witness_input_coverage_denominator"] > correct_metrics[
        "coverage_denominator"
    ]
    assert correct_metrics["witness_input_token_coverage"] == pytest.approx(1.0)


def test_correct_and_matched_wrong_keys_separate_on_held_out_evidence(calibration_card) -> None:
    card = calibration_card
    registry = load_registry_v2()
    cases = {case["case_id"]: case for case in card["cases"]}

    correct = cases["planted_cipher_correct_key"]
    wrong = cases["planted_cipher_matched_wrong_key"]

    assert correct["verdict"] == "fixed_key_positive_control_passed"
    assert wrong["verdict"] == "fixed_key_positive_control_not_supported"
    assert correct["metrics"]["gold_key_recovery"] == pytest.approx(1.0)
    assert correct["metrics"]["gold_key_recovery_denominator"] >= 8
    assert wrong["metrics"]["gold_key_recovery"] < 0.2
    assert correct["comparative_evidence"]["nll_advantage_bits"] >= float(
        registry["thresholds"]["positive_control"]["min_comparative_nll_advantage_bits"]
    )
    assert wrong["comparative_evidence"]["nll_advantage_bits"] < 0.0
    assert correct["data_quality"]["effective_source_group_count"] >= int(
        registry["thresholds"]["insufficiency"]["min_effective_source_groups"]
    )


def test_comparator_uncertainty_and_frozen_run_type_are_reported(calibration_card) -> None:
    cases = {case["case_id"]: case for case in calibration_card["cases"]}
    correct = cases["planted_cipher_correct_key"]
    bootstrap = correct["comparative_evidence"]["cluster_bootstrap"]

    assert calibration_card["run_type"] == "frozen_acceptance_seed"
    assert len(calibration_card["protocol_manifest_sha256"]) == 64
    assert bootstrap["draws"] == 512
    assert bootstrap["resampled_unit"] == "connected_source_group"
    assert bootstrap["percentile_2_5_bits"] > 0.0
    assert bootstrap["percentile_2_5_bits"] < bootstrap["percentile_97_5_bits"]
    assert correct["structural_predictability"]["shuffle_draws"] == 1000
    assert correct["structural_predictability"]["shuffle_maximum_binomial_standard_error"] > 0.0


def test_audit_mutation_is_single_variable_with_comparator_held_fixed(calibration_card) -> None:
    mutation = calibration_card["mutation_receipt"]

    assert mutation["mutation"] == (
        "replace_positive_key_with_matched_wrong_key_comparator_held_fixed"
    )
    assert mutation["same_artifact_rows"] is True
    assert mutation["same_comparator_identity"] is True
    assert mutation["same_coverage"] is True
    assert mutation["same_candidate_sign_inventory"] is True
    assert mutation["same_candidate_token_vocabulary"] is True
    assert mutation["no_fixed_point_mutation"] is True
    assert mutation["correct_verdict"] == "fixed_key_positive_control_passed"
    assert mutation["mutated_verdict"] == "fixed_key_positive_control_not_supported"
    assert mutation["paired_comparator_reversed_case_verdict"] == (
        "fixed_key_positive_control_not_supported"
    )
    assert mutation["breaks_result"] is True
    assert "candidate and comparator identical" in mutation["interpretation"]
    assert mutation["mutated_metrics"]["gold_key_recovery"] < 0.2
    assert "order_advantage_bits" in mutation["mutated_metrics"]


def test_structured_negatives_fail_without_using_case_labels_as_gates(calibration_card) -> None:
    card = calibration_card
    cases = {case["case_id"]: case for case in card["cases"]}

    for case_id in (
        "synthetic_sigil_structured_negative",
        "heraldic_structured_negative",
        "within_shuffle_structured_negative",
    ):
        assert cases[case_id]["verdict"] == "fixed_key_positive_control_not_supported"
        assert cases[case_id]["decision"]["reasons"]

    assert cases["within_shuffle_structured_negative"]["metrics"][
        "gold_key_recovery"
    ] == pytest.approx(1.0)
    assert cases["within_shuffle_structured_negative"]["gates"]["order_advantage"] is False


@pytest.mark.parametrize(
    ("comparator_nll", "expected_verdict", "expected_insufficient"),
    (
        (1.95, "fixed_key_positive_control_not_supported", False),
        (2.00, "inconclusive", True),
        (2.05, "inconclusive", True),
    ),
)
def test_comparator_floor_rule_is_signed_and_decisive(
    monkeypatch, comparator_nll, expected_verdict, expected_insufficient
) -> None:
    import indus_eval.calibration as calibration

    registry = load_registry_v2()
    correct = calibration_cases()[0]

    def fixed_null_stats(*args, **kwargs) -> dict:
        return {
            "observed_nll_bits": 2.0,
            "baseline_shuffle_mean_nll_bits": 3.0,
            "order_advantage_bits": 1.0,
            "shuffle_mean_nll_bits": 3.0,
            "shuffle_std_nll_bits": 0.1,
            "shuffle_min_nll_bits": 2.8,
            "shuffle_pvalue": 0.001,
            "shuffle_null_exceedances": 0,
            "shuffle_draws": 1000,
            "null_resolution": 1.0 / 1001.0,
            "shuffle_binomial_standard_error_at_observed_rate": 0.0,
            "shuffle_binomial_standard_error_interpretation": "test fixture",
            "shuffle_exceedance_rate": 0.0,
            "shuffle_exceedance_rate_one_sided_upper_95": 0.003,
            "shuffle_maximum_binomial_standard_error": 0.015,
        }

    def controlled_nll(rows, key, model, **kwargs) -> float:
        if key == correct.key:
            return 2.0
        if key == correct.comparator_key:
            return comparator_nll
        return 3.0

    monkeypatch.setattr(calibration, "_order_null_detailed", fixed_null_stats)
    monkeypatch.setattr(calibration, "corpus_mean_nll", controlled_nll)

    result = calibration.score_calibration_case(correct, registry=registry, seed=42)

    assert result["comparative_evidence"]["nll_advantage_bits"] == pytest.approx(
        comparator_nll - 2.0
    )
    assert result["verdict"] == expected_verdict
    assert result["decision"]["insufficient_evidence"] is expected_insufficient


def test_all_quarantined_input_abstains_instead_of_crashing(calibration_card) -> None:
    registry = load_registry_v2()
    correct = calibration_cases()[0]
    first = correct.artifacts[0]
    damaged_first = first.model_copy(
        update={
            "faces": tuple(
                face.model_copy(update={"is_complete": False}) for face in first.faces
            )
        }
    )
    quarantined_case = replace(correct, artifacts=(damaged_first,))

    result = score_calibration_case(quarantined_case, registry=registry, seed=42)

    assert result["verdict"] == "inconclusive"
    assert result["data_quality"]["canonical_evaluation_rows"] == 0
    assert result["data_quality"]["quarantined_rows"] > 0
    assert result["metrics"]["observed_order_nll_bits"] is None
    assert result["metrics"]["token_coverage"] is None
    assert result["metrics"]["witness_input_token_coverage"] is None
    assert result["metrics"]["gold_key_recovery"] is None
    assert result["comparative_evidence"]["nll_advantage_bits"] is None
    assert result["comparative_evidence"]["cluster_bootstrap"] is None
    assert result["key_stability_diagnostic"]["mean_pairwise_exact_key_agreement"] is None
    assert result["structural_predictability"]["status"] == (
        "not_computable_no_clean_primary_rows"
    )
    assert result["structural_predictability"]["shuffle_null_exceedances"] is None
    assert result["structural_predictability"]["shuffle_maximum_binomial_standard_error"] is None
    assert any("canonical_evaluation_rows" in reason for reason in result["decision"]["reasons"])

    renderable_card = deepcopy(calibration_card)
    renderable_card["cases"][0] = result
    markdown = render_calibration_markdown(renderable_card)
    html = render_calibration_html(renderable_card)
    assert "| na | na | na | na | 0 |" in markdown
    assert "<td>na</td>" in html


def test_audit_preflight_constructs_groups_for_later_implicit_case_before_any_scoring(
    monkeypatch,
) -> None:
    import indus_eval.calibration as calibration

    real_flatten = calibration.flatten_artifacts
    cases = calibration_cases()
    later_case_id = cases[-1].case_id

    def flatten_with_duplicate_in_later_case(artifacts, *, case_id):
        primary, quarantine = real_flatten(artifacts, case_id=case_id)
        if case_id == later_case_id:
            primary = [*primary, primary[0]]
        return primary, quarantine

    def forbidden_score(*args, **kwargs):
        raise AssertionError("scoring began before audit-wide preflight rejected a later case")

    monkeypatch.setattr(calibration, "flatten_artifacts", flatten_with_duplicate_in_later_case)
    monkeypatch.setattr(calibration, "score_calibration_case", forbidden_score)

    from indus_eval.cv import LeakageError

    with pytest.raises(LeakageError, match="record_id values must be unique"):
        calibration.run_calibration_audit(seed=42)


def test_sparse_ambiguous_case_abstains_inconclusive_with_explanation(calibration_card) -> None:
    card = calibration_card
    cases = {case["case_id"]: case for case in card["cases"]}
    ambiguous = cases["sparse_ambiguous_positive"]

    assert ambiguous["verdict"] == "inconclusive"
    assert ambiguous["decision"]["insufficient_evidence"] is True
    assert ambiguous["decision"]["reasons"]
    assert any(
        "distinguish" in reason or "insufficient" in reason
        for reason in ambiguous["decision"]["reasons"]
    )


def test_verdict_does_not_depend_on_fixture_name_or_case_role_label() -> None:
    registry = load_registry_v2()
    correct = calibration_cases()[0]
    renamed = replace(correct, case_id="unlabeled_evaluation_case", case_role="unlabeled")

    original = score_calibration_case(correct, registry=registry, seed=42)
    relabeled = score_calibration_case(renamed, registry=registry, seed=42)

    assert original["verdict"] == relabeled["verdict"]
    assert original["metrics"] == relabeled["metrics"]


def test_mutation_replacing_positive_key_with_matched_wrong_key_breaks_result() -> None:
    registry = load_registry_v2()
    correct = calibration_cases()[0]
    mutated = replace(correct, key=matched_wrong_key())

    result = score_calibration_case(mutated, registry=registry, seed=42)

    assert correct.key == correct_key()
    assert result["verdict"] == "fixed_key_positive_control_not_supported"
    assert result["decision"]["insufficient_evidence"] is False
    assert any("gold_key_recovery" in reason for reason in result["decision"]["reasons"])
    assert result["metrics"]["gold_key_recovery"] < 0.2


def test_comparator_floor_abstains_only_when_comparative_evidence_is_decisive() -> None:
    registry = load_registry_v2()
    correct = calibration_cases()[0]
    self_compared = replace(
        correct,
        comparator_key=dict(correct.key),
        comparator_key_id="self_comparator_probe",
    )

    result = score_calibration_case(self_compared, registry=registry, seed=42)

    assert result["comparative_evidence"]["nll_advantage_bits"] == pytest.approx(0.0)
    assert result["verdict"] == "inconclusive"
    assert result["decision"]["insufficient_evidence"] is True
    assert any("comparator_effect" in reason for reason in result["decision"]["reasons"])


def _single_sign_overlap_probe_artifact(index: int) -> Artifact:
    sign = f"S{index:03d}"
    return Artifact(
        artifact_id=f"overlap-probe-A{index:03d}",
        site="site-overlap",
        object_type="seal",
        mould_family_id=f"overlap-probe-MF{index:03d}",
        mould_family_status="known",
        source_provenance="synthetic-test",
        fold_id=index // 4,
        faces=(
            Face(
                face_id="f1",
                orientation="impression",
                is_complete=True,
                field_motif="plain",
                lines=(
                    Line(
                        line_id="l1",
                        sequence=SignSequence(signs=(sign,)),
                        lacuna_mask=(False,),
                    ),
                ),
            ),
        ),
    )


def test_missing_cross_fold_overlap_is_null_and_inconclusive_not_fake_zero() -> None:
    signs = tuple(f"S{index:03d}" for index in range(12))
    key = {sign: TOKENS[index % len(TOKENS)] for index, sign in enumerate(signs)}
    comparator = {
        sign: TOKENS[(index + 1) % len(TOKENS)] for index, sign in enumerate(signs)
    }
    case = CalibrationCase(
        case_id="missing_cross_fold_overlap_probe",
        case_role="ambiguity",
        title="disjoint fold vocabularies probe",
        artifacts=tuple(_single_sign_overlap_probe_artifact(index) for index in range(12)),
        key=key,
        key_id="overlap_probe_key",
        key_source="synthetic_test",
        comparator_key=comparator,
        comparator_key_id="overlap_probe_comparator",
        gold_key=dict(key),
        matching_notes=("fold vocabularies are disjoint by construction",),
    )

    result = score_calibration_case(case, registry=load_registry_v2(), seed=42)
    stability = result["key_stability_diagnostic"]

    assert stability["fold_pairs_used"] == 0
    assert stability["fold_pairs_skipped_insufficient_overlap"] == 3
    assert stability["pairwise_overlap_status"] == (
        "not_computable_no_fold_pair_with_two_shared_signs"
    )
    assert stability["mean_pairwise_exact_key_agreement"] is None
    assert stability["initialization_mean_pairwise_exact_key_agreement"] is None
    assert result["metrics"]["cross_fold_key_agreement"] is None
    assert result["verdict"] == "inconclusive"
    assert any(
        "insufficient_cross_fold_sign_overlap" in reason
        for reason in result["insufficiency_reasons"]
    )

    from indus_eval.calibration import _gold_recovery_stats

    no_gold_overlap = _gold_recovery_stats(({"S000": "va"},), {"X999": "sa"})
    assert no_gold_overlap["mean_fold_key_gold_recovery"] is None
    assert no_gold_overlap["gold_recovery_status"] == "not_computable_no_gold_sign_overlap"


def test_cross_fold_key_agreement_is_diagnostic_not_correctness_gate(calibration_card) -> None:
    cases = {case["case_id"]: case for case in calibration_card["cases"]}
    wrong = cases["planted_cipher_matched_wrong_key"]

    assert "cross_fold_key_agreement" not in wrong["gates"]
    assert wrong["key_stability_diagnostic"]["fold_pairs_used"] > 0
    assert wrong["metrics"]["gold_key_recovery"] == pytest.approx(0.0)
    assert wrong["verdict"] == "fixed_key_positive_control_not_supported"


def test_site_holdout_axis_is_separate_and_site_disjoint(calibration_card) -> None:
    cases = {case["case_id"]: case for case in calibration_card["cases"]}
    correct = cases["planted_cipher_correct_key"]
    axis = correct["site_holdout_axis"]

    assert axis["separate_from_within_site_grouped_evaluation"] is True
    assert axis["mode"] == "descriptive_site_stratified_axis_not_verdict_gate"
    assert axis["mixed_site_source_groups_excluded"] == 1
    assert axis["missing_site_rows_excluded"] == 0
    assert set(axis["sites"]) == {"site-1", "site-2", "site-3"}
    assert sum(site["effective_source_group_count"] for site in axis["sites"].values()) == (
        correct["data_quality"]["effective_source_group_count"] - 1
    )
    for site in axis["sites"].values():
        assert site["coverage_denominator"] > 0
        assert site["comparator_nll_advantage_bits"] > 0.0


def test_mapping_vacuity_induced_key_and_comparator_decomposition_diagnostics(
    calibration_card,
) -> None:
    cases = {case["case_id"]: case for case in calibration_card["cases"]}
    correct = cases["planted_cipher_correct_key"]
    wrong = cases["planted_cipher_matched_wrong_key"]
    within = cases["within_shuffle_structured_negative"]

    assert correct["metrics"]["gold_recovery_vacuous_by_construction"] is True
    assert wrong["metrics"]["gold_recovery_vacuous_by_construction"] is False
    correct_stability = correct["key_stability_diagnostic"]
    assert correct_stability["induced_key_gold_compared_sign_assignments"] > 0
    assert 0.0 <= correct_stability["induced_key_mean_gold_recovery"] <= 1.0
    assert 0.0 <= correct_stability["initialization_mean_pairwise_exact_key_agreement"] <= 1.0
    assert "optimizer_agreement_delta_over_initialization" in correct_stability

    decomposition = calibration_card["comparator_effect_decomposition"]
    assert decomposition["diagnostic_only_not_a_gate"] is True
    assert decomposition["within_shuffle_nonsequential_reference_effect_bits"] == (
        within["comparative_evidence"]["nll_advantage_bits"]
    )
    assert decomposition["positive_case_comparative_effect_bits"] == (
        correct["comparative_evidence"]["nll_advantage_bits"]
    )
    assert decomposition["positive_minus_within_shuffle_reference_heuristic_bits"] == round(
        correct["comparative_evidence"]["nll_advantage_bits"]
        - within["comparative_evidence"]["nll_advantage_bits"],
        6,
    )
    assert "not an exact additive causal decomposition" in decomposition["interpretation"]

    uncertainty = calibration_card["positive_control_uncertainty_diagnostic"]
    assert uncertainty["diagnostic_only_not_a_gate"] is True
    assert uncertainty["comparator_gate_threshold_bits"] == 0.25
    assert uncertainty["positive_point_effect_bits"] == (
        correct["comparative_evidence"]["nll_advantage_bits"]
    )
    assert uncertainty["point_effect_margin_over_gate_bits"] == round(
        correct["comparative_evidence"]["nll_advantage_bits"] - 0.25,
        6,
    )
    assert uncertainty["bootstrap_percentile_2_5_bits"] == (
        correct["comparative_evidence"]["cluster_bootstrap"]["percentile_2_5_bits"]
    )
    assert uncertainty["bootstrap_interval_crosses_gate_threshold"] is True
    assert "not uncertainty-robust" in uncertainty["interpretation"]
    assert any(
        "not independently preregistered" in item for item in calibration_card["scope_limits"]
    )


def test_zero_overlap_receipt_is_machine_readable_and_passes(calibration_card) -> None:
    card = calibration_card
    receipt = card["zero_overlap_receipt"]

    assert receipt["normalization"] == "exact_token_tuple"
    assert receipt["pass"] is True
    for pair in ("reference_vs_tuning", "reference_vs_evaluation", "tuning_vs_evaluation"):
        assert receipt["pairs"][pair]["overlap_count"] == 0
        assert receipt["pairs"][pair]["pass"] is True
        diagnostics = receipt["pairs"][pair]["near_neighbor_diagnostics"]
        assert diagnostics["diagnostic_only_not_an_exact_overlap_gate"] is True
        assert diagnostics["minimum_edit_distance"] >= 1
        assert diagnostics["edit_distance_at_most_one_pair_count"] > 0
        assert diagnostics["maximum_shared_prefix_length"] > 0
    assert "not a template-family" in receipt["independence_interpretation"]


def test_human_readable_cards_include_decision_explanations_and_matching_limits(
    calibration_card,
) -> None:
    markdown = render_calibration_markdown(calibration_card)
    html = render_calibration_html(calibration_card)

    for rendered in (markdown, html):
        assert "Decision explanations" in rendered
        assert "Comparator and matching limits" in rendered
        assert "Data quality and provenance accounting" in rendered
        assert "Statistical resolution and uncertainty" in rendered
        assert "Mapping recovery and key-induction diagnostics" in rendered
        assert "Comparator effect decomposition diagnostic" in rendered
        assert "Positive-control uncertainty diagnostic" in rendered
        assert "Bootstrap interval crosses gate threshold" in rendered
        assert "Exceedance-rate upper 95%" in rendered
        assert "construction checks" in rendered
        assert "oracle-fixed key" in rendered
        assert "Insufficient evidence to distinguish" in rendered
        assert "not a hardest adversarial wrong key" in rendered
        assert "structured negatives are synthetic analogues" in rendered
