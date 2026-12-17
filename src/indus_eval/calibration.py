"""Protocol-v2 calibration scoring and audit assembly."""

import hashlib
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

import numpy as np
from scipy.stats import beta as beta_distribution  # type: ignore[import-untyped]

from indus_eval.calibration_fixtures import (
    BRIDGES,
    CLOSERS,
    CORE_CLOSER_COMPATIBILITY,
    CORES,
    OPENER_CORE_COMPATIBILITY,
    OPENERS,
    ROUND_ROBIN_PATTERN,
    CalibrationCase,
    calibration_cases,
    control_rank_key,
    correct_key,
    matched_wrong_key,
    plaintext_partitions,
    reference_training_plaintext,
    zero_overlap_receipt,
)
from indus_eval.cv import (
    CanonicalText,
    LeakageError,
    SourceCorpus,
    assign_strict_grouped_folds,
    prepare_source_corpus,
    validate_strict_explicit_folds,
)
from indus_eval.fixtures import TOKENS
from indus_eval.key_induction import frequency_seeded_initial_key, induce_key_simulated_annealing
from indus_eval.language_model import SyntheticNgramModel, train_synthetic_ngram_model
from indus_eval.protocol_manifest import FROZEN_ACCEPTANCE_SEED, verify_protocol_manifest
from indus_eval.registry import load_registry_v2, registry_v2_sha256
from indus_eval.schema import FlattenedInscription, flatten_artifacts
from indus_eval.scoring import corpus_mean_nll

MetricValue = float | int | str | None


def _round_or_none(value: float | None) -> float | None:
    return None if value is None else round(float(value), 6)


def _required_metric_float(value: MetricValue, name: str) -> float:
    if not isinstance(value, int | float):
        raise TypeError(f"required numeric metric {name} is not numeric: {value!r}")
    return float(value)


def _optional_metric_float(value: MetricValue) -> float | None:
    return float(value) if isinstance(value, int | float) else None


def validate_registry_fixture_conformance(
    registry: Mapping[str, Any],
    fixture_cases: Sequence[CalibrationCase],
) -> None:
    """Fail closed if frozen registry descriptions diverge from fixture reality."""

    errors: list[str] = []
    actual_case_order = [case.case_id for case in fixture_cases]
    if list(registry["case_order"]) != actual_case_order:
        errors.append("case_order does not match calibration_cases()")

    fixture_spec = registry["fixture_generation"]
    partition_spec = fixture_spec["plaintext_partitions"]
    if tuple(partition_spec["partition_names"]) != ("reference", "tuning", "evaluation"):
        errors.append("plaintext partition names do not match the frozen order")
    if tuple(partition_spec["round_robin_pattern"]) != ROUND_ROBIN_PATTERN:
        errors.append("round_robin_pattern does not match ROUND_ROBIN_PATTERN")
    template = partition_spec["template_constraints"]
    registry_opener_core = {
        key: tuple(value) for key, value in template["opener_core_compatibility"].items()
    }
    registry_core_closer = {
        key: tuple(value) for key, value in template["core_closer_compatibility"].items()
    }
    if registry_opener_core != OPENER_CORE_COMPATIBILITY:
        errors.append("opener/core compatibility does not match fixture constants")
    if registry_core_closer != CORE_CLOSER_COMPATIBILITY:
        errors.append("core/closer compatibility does not match fixture constants")

    by_id = {case.case_id: case for case in fixture_cases}
    correct_case = by_id.get("planted_cipher_correct_key")
    wrong_case = by_id.get("planted_cipher_matched_wrong_key")
    if correct_case is None or wrong_case is None:
        errors.append("positive or matched-wrong case is missing")
    else:
        correct_spec = fixture_spec["correct_key"]
        wrong_spec = fixture_spec["matched_wrong_key"]
        if correct_case.key_id != correct_spec["key_id"]:
            errors.append("correct key id does not match registry")
        if wrong_case.key_id != wrong_spec["key_id"]:
            errors.append("matched wrong key id does not match registry")
        if correct_case.comparator_key_id != wrong_spec["key_id"]:
            errors.append("positive comparator identity does not match registry")
        if wrong_case.comparator_key_id != correct_spec["key_id"]:
            errors.append("wrong-key comparator identity does not match registry")

        frozen_correct = correct_key()
        frozen_wrong = matched_wrong_key()
        if correct_case.key != frozen_correct:
            errors.append("correct case key does not match the frozen correct mapping")
        if wrong_case.key != frozen_wrong:
            errors.append("wrong case key does not match the frozen matched-wrong mapping")
        if set(frozen_correct) != set(frozen_wrong):
            errors.append("correct and matched-wrong key sign inventories differ")
        if set(frozen_correct.values()) != set(frozen_wrong.values()):
            errors.append("correct and matched-wrong key token vocabularies differ")
        if len(frozen_correct) != len(TOKENS) or set(frozen_correct.values()) != set(TOKENS):
            errors.append("correct key is not a full injective mapping over the frozen vocabulary")
        if len(set(frozen_correct.values())) != len(frozen_correct):
            errors.append("correct key is not injective")
        if len(set(frozen_wrong.values())) != len(frozen_wrong):
            errors.append("matched-wrong key is not injective")
        if any(frozen_correct[sign] == frozen_wrong[sign] for sign in frozen_correct):
            errors.append("matched-wrong key has a fixed point")
        token_to_sign = {token: sign for sign, token in frozen_correct.items()}
        for class_name, positional_class in (
            ("opener", OPENERS),
            ("core", CORES),
            ("bridge", BRIDGES),
            ("closer", CLOSERS),
        ):
            mapped = {frozen_wrong[token_to_sign[token]] for token in positional_class}
            if mapped != set(positional_class):
                errors.append(
                    f"matched-wrong key does not preserve the {class_name} positional class"
                )

        damaged = sum(
            1
            for artifact in correct_case.artifacts
            if (not artifact.faces[0].is_complete)
            or any(artifact.faces[0].lines[0].lacuna_mask)
        )
        clean = len(correct_case.artifacts) - damaged
        unique_clean_texts = len(
            {
                artifact.faces[0].lines[0].sequence.signs
                for artifact in correct_case.artifacts
                if artifact.faces[0].is_complete
                and not any(artifact.faces[0].lines[0].lacuna_mask)
            }
        )
        planted_spec = fixture_spec["planted_evaluation"]
        if clean != int(planted_spec["clean_rows"]):
            errors.append("planted clean row count does not match registry")
        if damaged != int(planted_spec["damaged_rows"]):
            errors.append("planted damaged row count does not match registry")
        if unique_clean_texts != int(planted_spec["distinct_evaluation_forms_expected"]):
            errors.append("planted unique evaluation form count does not match registry")
        if unique_clean_texts < int(planted_spec["minimum_exact_unique_evaluation_texts"]):
            errors.append("planted unique evaluation forms are below the frozen minimum")

        clean_artifacts = [
            artifact
            for artifact in correct_case.artifacts
            if artifact.faces[0].is_complete
            and not any(artifact.faces[0].lines[0].lacuna_mask)
        ]
        texts_by_mould: dict[str, set[tuple[str, ...]]] = defaultdict(set)
        rows_by_mould: dict[str, int] = defaultdict(int)
        for artifact in clean_artifacts:
            mould = artifact.mould_family_id
            texts_by_mould[mould].add(artifact.faces[0].lines[0].sequence.signs)
            rows_by_mould[mould] += 1
        if len(texts_by_mould) != unique_clean_texts:
            errors.append(
                "positive evaluation does not use one independent mould per distinct form"
            )
        if any(len(texts) != 1 for texts in texts_by_mould.values()):
            errors.append("a positive independent mould contains multiple distinct forms")
        if any(count != 3 for count in rows_by_mould.values()):
            errors.append("positive evaluation forms are not triplicated within their mould")

    negative_spec = fixture_spec["structured_negatives"]
    positive_case = by_id.get("planted_cipher_correct_key")
    positive_lengths: list[int] = []
    if positive_case is not None:
        positive_lengths = sorted(
            len(artifact.faces[0].lines[0].sequence.signs)
            for artifact in positive_case.artifacts[: int(negative_spec["rows_per_case"])]
        )
    for case_id in (
        "synthetic_sigil_structured_negative",
        "heraldic_structured_negative",
        "within_shuffle_structured_negative",
    ):
        case = by_id.get(case_id)
        if case is None or len(case.artifacts) != int(negative_spec["rows_per_case"]):
            errors.append(f"{case_id} row count does not match registry")
            continue
        case_lengths = sorted(
            len(artifact.faces[0].lines[0].sequence.signs) for artifact in case.artifacts
        )
        if positive_lengths and case_lengths != positive_lengths:
            errors.append(f"{case_id} length distribution does not exactly match the positive")

    for case_id in ("synthetic_sigil_structured_negative", "heraldic_structured_negative"):
        case = by_id.get(case_id)
        if case is None:
            continue
        if case.key != control_rank_key(case.artifacts):
            errors.append(f"{case_id} control key is not frequency-fitted to canonical rows")
        observed_signs = {
            sign
            for artifact in case.artifacts
            for face in artifact.faces
            for line in face.lines
            for sign in line.sequence.signs
        }
        if set(case.key) != observed_signs:
            errors.append(f"{case_id} control key does not exactly cover observed signs")
        if len(set(case.key.values())) != len(case.key):
            errors.append(f"{case_id} control key is not injective")
        if len(case.key) != len(TOKENS) or set(case.key.values()) != set(TOKENS):
            errors.append(f"{case_id} control key does not use the full frozen token vocabulary")

    positive_for_shuffle = by_id.get("planted_cipher_correct_key")
    shuffled_case = by_id.get("within_shuffle_structured_negative")
    if positive_for_shuffle is not None and shuffled_case is not None:
        for index, shuffled_artifact in enumerate(shuffled_case.artifacts):
            original_signs = positive_for_shuffle.artifacts[index].faces[0].lines[0].sequence.signs
            shuffled_signs = shuffled_artifact.faces[0].lines[0].sequence.signs
            if sorted(original_signs) != sorted(shuffled_signs):
                errors.append(f"within-shuffle row {index} does not preserve the sign multiset")
            if any(
                original == shuffled
                for original, shuffled in zip(original_signs, shuffled_signs, strict=True)
            ):
                errors.append(f"within-shuffle row {index} is not position-by-position deranged")

    statistics = registry["statistics"]
    expected_resolution = 1.0 / (int(statistics["shuffle_draws"]) + 1)
    if abs(float(statistics["null_resolution"]) - expected_resolution) > 1e-9:
        errors.append("null_resolution is inconsistent with shuffle_draws plus-one correction")

    positional_tokens = OPENERS + CORES + BRIDGES + CLOSERS
    if len(positional_tokens) != len(set(positional_tokens)) or set(positional_tokens) != set(
        TOKENS
    ):
        errors.append("positional token classes overlap or do not cover the frozen vocabulary")

    if errors:
        raise LeakageError(
            "registry/fixture conformance failed before scoring: " + "; ".join(errors)
        )


def _content_seed(seed: int, exact_texts: Sequence[tuple[str, ...]], purpose: str) -> int:
    material = "\n".join("\x1f".join(text) for text in exact_texts)
    digest = hashlib.sha256(f"{seed}|{purpose}|{material}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % (2**32 - 1)


def _canonicalize_primary_rows(
    primary_rows: Sequence[FlattenedInscription],
    *,
    all_canonical_by_text: Mapping[tuple[str, ...], CanonicalText],
) -> tuple[CanonicalText, ...]:
    primary_by_text: dict[tuple[str, ...], list[FlattenedInscription]] = defaultdict(list)
    for row in sorted(primary_rows, key=lambda item: item.record_id):
        primary_by_text[row.exact_text_key].append(row)

    canonical: list[CanonicalText] = []
    for exact_text in sorted(primary_by_text):
        clean_witnesses = tuple(primary_by_text[exact_text])
        all_witnesses = all_canonical_by_text[exact_text]
        canonical.append(
            CanonicalText(
                exact_text_key=exact_text,
                exemplar=clean_witnesses[0],
                witness_record_ids=all_witnesses.witness_record_ids,
                witness_count=all_witnesses.witness_count,
                source_group_id=all_witnesses.source_group_id,
            )
        )
    return tuple(canonical)


def _order_null_detailed(
    rows: Sequence[FlattenedInscription],
    key: dict[str, str],
    model: SyntheticNgramModel,
    *,
    seed: int,
    draws: int,
) -> dict[str, MetricValue]:
    rng = np.random.default_rng(seed)
    observed = corpus_mean_nll(rows, key, model)
    null_values = np.array(
        [corpus_mean_nll(rows, key, model, shuffle_rng=rng) for _ in range(draws)],
        dtype=float,
    )
    null_mean = float(np.mean(null_values))
    null_std = float(np.std(null_values))
    exceedances = int(np.sum(null_values <= observed))
    p_numerator = exceedances + 1
    p_denominator = draws + 1
    advantage = null_mean - observed
    observed_exceedance_rate = exceedances / draws if draws else 0.0
    binomial_standard_error = (
        float(np.sqrt(observed_exceedance_rate * (1.0 - observed_exceedance_rate) / draws))
        if draws
        else 0.0
    )
    exceedance_upper_bound = 1.0
    if draws and exceedances < draws:
        exceedance_upper_bound = float(
            beta_distribution.ppf(0.95, exceedances + 1, draws - exceedances)
        )
    return {
        "observed_nll_bits": observed,
        "null_mean_nll_bits": null_mean,
        "null_std_bits": null_std,
        "order_advantage_bits": advantage,
        "shuffle_pvalue": p_numerator / p_denominator,
        "shuffle_pvalue_numerator": p_numerator,
        "shuffle_pvalue_denominator": p_denominator,
        "shuffle_null_exceedances": exceedances,
        "shuffle_draws": draws,
        "null_resolution": 1.0 / p_denominator,
        "shuffle_binomial_standard_error_at_observed_rate": binomial_standard_error,
        "shuffle_binomial_standard_error_interpretation": (
            "plug-in Monte Carlo standard error at the observed exceedance rate; "
            "it is exactly zero when exceedances are zero and is not an upper bound"
        ),
        "shuffle_exceedance_rate": observed_exceedance_rate,
        "shuffle_exceedance_rate_one_sided_upper_95": exceedance_upper_bound,
        "shuffle_maximum_binomial_standard_error": float(np.sqrt(0.25 / draws)) if draws else 0.0,
        "standardized_order_separation": advantage / null_std if null_std > 1e-12 else 0.0,
    }


def _group_cluster_bootstrap_comparative_effect(
    canonical_rows: Sequence[CanonicalText],
    key: Mapping[str, str],
    comparator_key: Mapping[str, str],
    model: SyntheticNgramModel,
    *,
    seed: int,
    draws: int,
) -> dict[str, float | int | str]:
    """Estimate source-group-clustered uncertainty for a row-averaged NLL contrast."""

    rows_by_group: dict[str, list[FlattenedInscription]] = defaultdict(list)
    for canonical in canonical_rows:
        rows_by_group[canonical.source_group_id].append(canonical.exemplar)
    groups = sorted(rows_by_group)
    rng = np.random.default_rng(seed)
    bootstrap_values: list[float] = []
    key_copy = dict(key)
    comparator_copy = dict(comparator_key)
    for _ in range(draws):
        sampled_indices = rng.integers(0, len(groups), size=len(groups))
        sampled_rows = [
            row
            for index_value in sampled_indices
            for row in rows_by_group[groups[int(index_value)]]
        ]
        candidate_nll = corpus_mean_nll(sampled_rows, key_copy, model)
        comparator_nll = corpus_mean_nll(sampled_rows, comparator_copy, model)
        bootstrap_values.append(comparator_nll - candidate_nll)
    values = np.array(bootstrap_values, dtype=float)
    lower, upper = np.percentile(values, [2.5, 97.5])
    return {
        "method": "source_group_cluster_percentile_bootstrap",
        "draws": draws,
        "resampled_unit": "connected_source_group",
        "row_weighting": "each canonical row equally within each sampled group replicate",
        "mean_effect_bits": float(np.mean(values)),
        "standard_error_bits": float(np.std(values, ddof=1)) if len(values) > 1 else 0.0,
        "percentile_2_5_bits": float(lower),
        "percentile_97_5_bits": float(upper),
        "interpretation": (
            "diagnostic uncertainty interval; frozen verdict gates use the point effect, "
            "not this interval"
        ),
    }


def _pairwise_key_agreement_stats(fold_keys: Sequence[dict[str, str]]) -> dict[str, MetricValue]:
    pair_values: list[float] = []
    common_total = 0
    matching_total = 0
    pairs_used = 0
    pairs_skipped = 0
    for left in range(len(fold_keys)):
        for right in range(left + 1, len(fold_keys)):
            common_signs = sorted(set(fold_keys[left]) & set(fold_keys[right]))
            if len(common_signs) < 2:
                pairs_skipped += 1
                continue
            matching = sum(
                1 for sign in common_signs if fold_keys[left][sign] == fold_keys[right][sign]
            )
            pair_values.append(matching / len(common_signs))
            common_total += len(common_signs)
            matching_total += matching
            pairs_used += 1
    return {
        "mean_pairwise_exact_key_agreement": (
            sum(pair_values) / len(pair_values) if pair_values else None
        ),
        "pairwise_overlap_status": (
            "computable" if pair_values else "not_computable_no_fold_pair_with_two_shared_signs"
        ),
        "matching_sign_assignments": matching_total,
        "compared_sign_assignments": common_total,
        "fold_pairs_used": pairs_used,
        "fold_pairs_skipped_insufficient_overlap": pairs_skipped,
    }


def strict_group_fold_assignments(
    rows: Sequence[FlattenedInscription],
    *,
    n_folds: int,
    corpus: SourceCorpus | None = None,
) -> dict[str, int]:
    """Return group-level folds using the same strict path exercised by CLI probes.

    Validation and assignment operate on all pre-quarantine witness rows so a
    damaged witness cannot be the hidden transitive bridge that later splits two
    primary rows. Explicit row assignments, when present, are validated and used
    rather than silently replaced by deterministic implicit folds.
    """

    rows_list = list(rows)
    source_corpus = corpus if corpus is not None else prepare_source_corpus(rows_list)
    row_assignments = assign_strict_grouped_folds(rows_list, n_folds=n_folds)
    group_assignments: dict[str, int] = {}
    for row in rows_list:
        group_id = source_corpus.group_by_record_id[row.record_id]
        fold = row_assignments[row.record_id]
        prior = group_assignments.setdefault(group_id, fold)
        if prior != fold:
            raise LeakageError(f"connected source group {group_id} spans multiple folds")
    return group_assignments


def _gold_recovery_stats(
    fold_keys: Sequence[dict[str, str]],
    gold_key: Mapping[str, str],
) -> dict[str, MetricValue]:
    recoveries: list[float] = []
    matching_total = 0
    compared_total = 0
    for fold_key in fold_keys:
        compared_signs = sorted(set(fold_key) & set(gold_key))
        matching = sum(1 for sign in compared_signs if fold_key[sign] == gold_key[sign])
        matching_total += matching
        compared_total += len(compared_signs)
        if compared_signs:
            recoveries.append(matching / len(compared_signs))
    return {
        "mean_fold_key_gold_recovery": (
            sum(recoveries) / len(recoveries) if recoveries else None
        ),
        "gold_recovery_status": (
            "computable" if recoveries else "not_computable_no_gold_sign_overlap"
        ),
        "matching_gold_sign_assignments": matching_total,
        "compared_gold_sign_assignments": compared_total,
    }


def _cross_fold_key_stability(
    canonical_rows: Sequence[CanonicalText],
    group_assignments: Mapping[str, int],
    model: SyntheticNgramModel,
    *,
    seed: int,
    n_folds: int,
    iterations: int,
    initial_temperature: float,
    final_temperature: float,
    gold_key: Mapping[str, str] | None = None,
) -> dict[str, MetricValue]:
    fold_keys: list[dict[str, str]] = []
    initialization_keys: list[dict[str, str]] = []
    exact_texts = [row.exact_text_key for row in canonical_rows]
    for fold in range(n_folds):
        sequences = [
            row.exemplar.signs
            for row in canonical_rows
            if group_assignments[row.source_group_id] == fold
        ]
        initialization_keys.append(frequency_seeded_initial_key(sequences, model))
        fold_keys.append(
            induce_key_simulated_annealing(
                sequences,
                model,
                seed=_content_seed(seed, exact_texts, f"strict-fold-{fold}"),
                iterations=iterations,
                initial_temperature=initial_temperature,
                final_temperature=final_temperature,
            )
        )
    optimized = _pairwise_key_agreement_stats(fold_keys)
    initialization = _pairwise_key_agreement_stats(initialization_keys)
    optimized_agreement = _optional_metric_float(
        optimized["mean_pairwise_exact_key_agreement"]
    )
    initialization_agreement = _optional_metric_float(
        initialization["mean_pairwise_exact_key_agreement"]
    )
    result: dict[str, MetricValue] = {
        **optimized,
        "initialization_mean_pairwise_exact_key_agreement": initialization_agreement,
        "optimizer_agreement_delta_over_initialization": (
            optimized_agreement - initialization_agreement
            if optimized_agreement is not None and initialization_agreement is not None
            else None
        ),
    }
    if gold_key is not None:
        induced_gold = _gold_recovery_stats(fold_keys, gold_key)
        initialization_gold = _gold_recovery_stats(initialization_keys, gold_key)
        induced_mean = _optional_metric_float(induced_gold["mean_fold_key_gold_recovery"])
        initialization_mean = _optional_metric_float(
            initialization_gold["mean_fold_key_gold_recovery"]
        )
        result.update(
            {
                "induced_key_mean_gold_recovery": induced_mean,
                "induced_key_gold_recovery_status": induced_gold["gold_recovery_status"],
                "initialization_induced_key_gold_recovery_status": initialization_gold[
                    "gold_recovery_status"
                ],
                "induced_key_gold_matching_sign_assignments": induced_gold[
                    "matching_gold_sign_assignments"
                ],
                "induced_key_gold_compared_sign_assignments": induced_gold[
                    "compared_gold_sign_assignments"
                ],
                "initialization_mean_gold_recovery": initialization_mean,
                "optimizer_gold_recovery_delta_over_initialization": (
                    induced_mean - initialization_mean
                    if induced_mean is not None and initialization_mean is not None
                    else None
                ),
            }
        )
    return result


def _site_holdout_axis(
    canonical_rows: Sequence[CanonicalText],
    all_corpus: SourceCorpus,
    key: Mapping[str, str],
    comparator_key: Mapping[str, str] | None,
    model: SyntheticNgramModel,
) -> dict[str, Any]:
    """Report site-stratified evaluation separately from grouped-fold diagnostics."""

    group_sites = {group.group_id: set(group.sites) for group in all_corpus.groups}
    all_sites = sorted({site for sites in group_sites.values() for site in sites if site})
    site_results: dict[str, dict[str, Any]] = {}
    for site in all_sites:
        eligible_groups = {
            group_id for group_id, sites in group_sites.items() if sites == {site}
        }
        canonical_in_site = [
            canonical
            for canonical in canonical_rows
            if canonical.source_group_id in eligible_groups
            and canonical.exemplar.site.strip() == site
        ]
        if not canonical_in_site:
            continue
        rows = [canonical.exemplar for canonical in canonical_in_site]
        token_total = sum(len(row.signs) for row in rows)
        mapped_tokens = sum(sum(1 for sign in row.signs if sign in key) for row in rows)
        candidate_nll = corpus_mean_nll(rows, dict(key), model)
        comparator_nll = (
            corpus_mean_nll(rows, dict(comparator_key), model)
            if comparator_key is not None
            else None
        )
        site_results[site] = {
            "canonical_rows": len(rows),
            "effective_source_group_count": len(
                {canonical.source_group_id for canonical in canonical_in_site}
            ),
            "token_coverage": round(mapped_tokens / token_total, 6) if token_total else 0.0,
            "coverage_numerator": mapped_tokens,
            "coverage_denominator": token_total,
            "candidate_mean_nll_bits": round(candidate_nll, 6),
            "comparator_mean_nll_bits": _round_or_none(comparator_nll),
            "comparator_nll_advantage_bits": (
                _round_or_none(comparator_nll - candidate_nll)
                if comparator_nll is not None
                else None
            ),
        }
    return {
        "mode": "descriptive_site_stratified_axis_not_verdict_gate",
        "separate_from_within_site_grouped_evaluation": True,
        "fixed_reference_model_note": (
            "the fixed reference language model uses no evaluation-row training data; "
            "this axis measures site-composition robustness rather than retraining generalization"
        ),
        "mixed_site_source_groups_excluded": sum(
            1 for sites in group_sites.values() if len(sites) > 1
        ),
        "missing_site_rows_excluded": sum(
            1 for canonical in canonical_rows if not canonical.exemplar.site.strip()
        ),
        "sites": site_results,
    }


def score_calibration_case(
    case: CalibrationCase,
    *,
    registry: dict[str, Any],
    seed: int,
    model: SyntheticNgramModel | None = None,
) -> dict[str, Any]:
    """Score one calibration case without using its label in any gate or seed."""

    if model is None:
        model = train_synthetic_ngram_model(reference_training_plaintext(), vocabulary=TOKENS)
    primary_rows, quarantine_rows = flatten_artifacts(case.artifacts, case_id=case.case_id)
    all_rows = tuple(primary_rows) + tuple(quarantine_rows)
    validate_strict_explicit_folds(all_rows, n_folds=int(registry["splits"]["folds"]))
    all_corpus = prepare_source_corpus(all_rows)
    canonical_rows = _canonicalize_primary_rows(
        primary_rows,
        all_canonical_by_text=all_corpus.canonical_by_text,
    )
    scoring_rows = [canonical.exemplar for canonical in canonical_rows]
    exact_texts = [canonical.exact_text_key for canonical in canonical_rows]
    effective_groups = len({canonical.source_group_id for canonical in canonical_rows})
    group_fold_assignments = strict_group_fold_assignments(
        all_rows,
        n_folds=int(registry["splits"]["folds"]),
        corpus=all_corpus,
    )

    token_total = sum(len(row.signs) for row in scoring_rows)
    mapped_tokens = sum(sum(1 for sign in row.signs if sign in case.key) for row in scoring_rows)
    coverage = mapped_tokens / token_total if token_total else None
    witness_token_total = sum(len(row.signs) for row in primary_rows)
    witness_mapped_tokens = sum(
        sum(1 for sign in row.signs if sign in case.key) for row in primary_rows
    )
    witness_coverage = (
        witness_mapped_tokens / witness_token_total if witness_token_total else None
    )

    stats_config = registry["statistics"]
    null_stats: dict[str, MetricValue]
    stability: dict[str, MetricValue]
    shuffle_seed = _content_seed(seed, exact_texts, "within-row-order-null")
    observed: float | None = None
    advantage: float | None = None
    pvalue: float | None = None
    key_agreement: float | None = None
    if scoring_rows:
        null_stats = _order_null_detailed(
            scoring_rows,
            case.key,
            model,
            seed=shuffle_seed,
            draws=int(stats_config["shuffle_draws"]),
        )
        observed = _required_metric_float(null_stats["observed_nll_bits"], "observed_nll_bits")
        advantage = _required_metric_float(
            null_stats["order_advantage_bits"],
            "order_advantage_bits",
        )
        pvalue = _required_metric_float(null_stats["shuffle_pvalue"], "shuffle_pvalue")
    else:
        draws = int(stats_config["shuffle_draws"])
        null_stats = {
            "status": "not_computable_no_clean_primary_rows",
            "observed_nll_bits": None,
            "null_mean_nll_bits": None,
            "null_std_bits": None,
            "order_advantage_bits": None,
            "shuffle_pvalue": None,
            "shuffle_pvalue_numerator": None,
            "shuffle_pvalue_denominator": draws + 1,
            "shuffle_null_exceedances": None,
            "shuffle_draws": draws,
            "null_resolution": 1.0 / (draws + 1),
            "shuffle_binomial_standard_error_at_observed_rate": None,
            "shuffle_binomial_standard_error_interpretation": (
                "not computable because there are no clean primary rows"
            ),
            "shuffle_exceedance_rate": None,
            "shuffle_exceedance_rate_one_sided_upper_95": None,
            "shuffle_maximum_binomial_standard_error": None,
            "standardized_order_separation": None,
        }

    key_config = stats_config["key_induction"]
    if scoring_rows:
        stability = _cross_fold_key_stability(
            canonical_rows,
            group_fold_assignments,
            model,
            seed=seed,
            n_folds=int(registry["splits"]["folds"]),
            iterations=int(key_config["iterations"]),
            initial_temperature=float(key_config["initial_temperature"]),
            final_temperature=float(key_config["final_temperature"]),
            gold_key=case.gold_key,
        )
        key_agreement = _optional_metric_float(
            stability["mean_pairwise_exact_key_agreement"]
        )
    else:
        stability = {
            "status": "not_computable_no_clean_primary_rows",
            "mean_pairwise_exact_key_agreement": None,
            "pairwise_overlap_status": "not_computable_no_clean_primary_rows",
            "matching_sign_assignments": 0,
            "compared_sign_assignments": 0,
            "fold_pairs_used": 0,
            "fold_pairs_skipped_insufficient_overlap": 0,
            "initialization_mean_pairwise_exact_key_agreement": None,
            "optimizer_agreement_delta_over_initialization": None,
        }
        if case.gold_key is not None:
            stability.update(
                {
                    "induced_key_mean_gold_recovery": None,
                    "induced_key_gold_matching_sign_assignments": 0,
                    "induced_key_gold_compared_sign_assignments": 0,
                    "initialization_mean_gold_recovery": None,
                    "optimizer_gold_recovery_delta_over_initialization": None,
                }
            )

    observed_signs = sorted({sign for row in scoring_rows for sign in row.signs})
    gold_recovery: float | None = None
    gold_matching = 0
    gold_denominator = 0
    strict_gold_matching = 0
    strict_gold_denominator = 0
    if case.gold_key is not None:
        evaluated_signs = [sign for sign in observed_signs if sign in case.gold_key]
        gold_denominator = len(evaluated_signs)
        gold_matching = sum(
            1 for sign in evaluated_signs if case.key.get(sign) == case.gold_key.get(sign)
        )
        gold_recovery = gold_matching / gold_denominator if gold_denominator else None
        strict_gold_denominator = len(case.gold_key)
        strict_gold_matching = sum(
            1 for sign, token in case.gold_key.items() if case.key.get(sign) == token
        )

    gold_recovery_vacuous = case.gold_key is not None and case.key == case.gold_key
    if case.gold_key is None:
        gold_recovery_interpretation = "not_applicable_no_valid_gold_mapping"
    elif gold_recovery_vacuous:
        gold_recovery_interpretation = (
            "oracle_self_comparison_vacuous_by_construction_not_independent_mapping_evidence"
        )
    else:
        gold_recovery_interpretation = "non_trivial_candidate_key_versus_gold_comparison"

    comparator_nll: float | None = None
    comparative_effect: float | None = None
    comparative_bootstrap: dict[str, float | int | str] | None = None
    if case.comparator_key is not None and scoring_rows and observed is not None:
        comparator_nll = corpus_mean_nll(scoring_rows, case.comparator_key, model)
        comparative_effect = comparator_nll - observed
        comparative_bootstrap = _group_cluster_bootstrap_comparative_effect(
            canonical_rows,
            case.key,
            case.comparator_key,
            model,
            seed=_content_seed(seed, exact_texts, "comparative-effect-bootstrap"),
            draws=int(stats_config["comparative_bootstrap_draws"]),
        )

    thresholds = registry["thresholds"]["positive_control"]
    insufficiency_thresholds = registry["thresholds"]["insufficiency"]
    insufficiency_reasons: list[str] = []
    if effective_groups < int(insufficiency_thresholds["min_effective_source_groups"]):
        insufficiency_reasons.append(
            "insufficient_effective_source_groups_below_minimum "
            f"({effective_groups} < {insufficiency_thresholds['min_effective_source_groups']})"
        )
    if len(canonical_rows) < int(insufficiency_thresholds["min_canonical_evaluation_rows"]):
        insufficiency_reasons.append(
            "insufficient_canonical_evaluation_rows_below_minimum "
            f"({len(canonical_rows)} < {insufficiency_thresholds['min_canonical_evaluation_rows']})"
        )
    if case.gold_key is not None and gold_denominator < int(
        insufficiency_thresholds["min_gold_recovery_sign_denominator"]
    ):
        insufficiency_reasons.append(
            "insufficient_gold_recovery_sign_denominator_below_minimum "
            f"({gold_denominator} < "
            f"{insufficiency_thresholds['min_gold_recovery_sign_denominator']})"
        )
    minimum_fold_pairs = int(insufficiency_thresholds["min_fold_pairs_with_sufficient_overlap"])
    fold_pairs_used = int(stability.get("fold_pairs_used") or 0)
    if scoring_rows and fold_pairs_used < minimum_fold_pairs:
        insufficiency_reasons.append(
            "insufficient_cross_fold_sign_overlap_below_minimum "
            f"({fold_pairs_used} fold pair(s) < {minimum_fold_pairs}; "
            "agreement is null, not zero)"
        )
    gates = {
        "token_coverage": (
            coverage is not None and coverage >= float(thresholds["min_token_coverage"])
        ),
        "order_advantage": (
            advantage is not None and advantage >= float(thresholds["min_order_advantage_bits"])
        ),
        "shuffle_pvalue": (
            pvalue is not None and pvalue <= float(thresholds["max_shuffle_pvalue"])
        ),
        "gold_key_recovery": (
            gold_recovery is not None
            and gold_recovery >= float(thresholds["min_gold_key_recovery"])
        ),
        "comparative_nll_advantage": (
            comparative_effect is not None
            and comparative_effect >= float(thresholds["min_comparative_nll_advantage_bits"])
        ),
    }
    non_comparative_gates_pass = all(
        passed for name, passed in gates.items() if name != "comparative_nll_advantage"
    )
    if (
        comparative_effect is not None
        and 0.0
        <= comparative_effect
        < float(insufficiency_thresholds["comparative_reporting_floor_bits"])
        and non_comparative_gates_pass
    ):
        insufficiency_reasons.append(
            "insufficient_candidate_comparator_effect_below_reporting_floor "
            f"({comparative_effect:.6f} bits/token)"
        )
    insufficient_evidence = bool(insufficiency_reasons)

    gates_pass = all(gates.values())
    if insufficient_evidence:
        verdict = "inconclusive"
        decision_reasons = list(insufficiency_reasons)
        decision_explanation = (
            "Insufficient evidence to distinguish the candidate honestly: "
            + "; ".join(insufficiency_reasons)
        )
    elif gates_pass:
        verdict = "fixed_key_positive_control_passed"
        decision_reasons = []
        decision_explanation = "All frozen fixed-key evidence gates pass."
    else:
        verdict = "fixed_key_positive_control_not_supported"
        failed = sorted(name for name, passed in gates.items() if not passed)
        absent_dimensions: list[str] = []
        if case.gold_key is None:
            absent_dimensions.append("valid_gold_mapping_absent_by_construction")
        if case.comparator_key is None:
            absent_dimensions.append("named_comparator_absent_by_construction")
        decision_reasons = [
            f"required_controlled_evidence_absent:{name}" for name in absent_dimensions
        ] + [f"required_gate_failed:{name}" for name in failed]
        explanation_parts: list[str] = []
        if absent_dimensions:
            explanation_parts.append(
                "required controlled evidence is absent by construction: "
                + ", ".join(absent_dimensions)
            )
        if failed:
            explanation_parts.append("required gate(s) fail: " + ", ".join(failed))
        decision_explanation = "Evidence is sufficient; " + "; ".join(explanation_parts)

    site_holdout = _site_holdout_axis(
        canonical_rows,
        all_corpus,
        case.key,
        case.comparator_key,
        model,
    )
    primary_exact_texts = {canonical.exact_text_key for canonical in canonical_rows}
    quarantine_rows_with_clean_witness = sum(
        1 for row in quarantine_rows if row.exact_text_key in primary_exact_texts
    )
    witness_rows_represented = sum(canonical.witness_count for canonical in canonical_rows)

    metrics = {
        "token_coverage": _round_or_none(coverage),
        "coverage_numerator": mapped_tokens,
        "coverage_denominator": token_total,
        "witness_input_token_coverage": _round_or_none(witness_coverage),
        "witness_input_coverage_numerator": witness_mapped_tokens,
        "witness_input_coverage_denominator": witness_token_total,
        "observed_order_nll_bits": _round_or_none(observed),
        "order_advantage_bits": _round_or_none(advantage),
        "shuffle_pvalue": _round_or_none(pvalue),
        "cross_fold_key_agreement": _round_or_none(key_agreement),
        "gold_key_recovery": _round_or_none(gold_recovery),
        "gold_key_recovery_numerator": gold_matching,
        "gold_key_recovery_denominator": gold_denominator,
        "strict_gold_key_recovery_numerator": strict_gold_matching,
        "strict_gold_key_recovery_denominator": strict_gold_denominator,
        "gold_recovery_vacuous_by_construction": gold_recovery_vacuous,
        "gold_recovery_interpretation": gold_recovery_interpretation,
        "comparative_effect_size_bits_per_token": _round_or_none(comparative_effect),
        "comparator_mean_nll_bits": _round_or_none(comparator_nll),
    }

    return {
        "case_id": case.case_id,
        "case_role": case.case_role,
        "verdict": verdict,
        "decision_explanation": decision_explanation,
        "decision": {
            "insufficient_evidence": insufficient_evidence,
            "reasons": decision_reasons,
            "explanation": decision_explanation,
        },
        "passed_all_required_gates": gates_pass and not insufficient_evidence,
        "gates": gates,
        "metrics": metrics,
        "key_policy": {
            "key_id": case.key_id,
            "key_source": case.key_source,
            "key_domain_size": len(case.key),
            "key_range_size": len(set(case.key.values())),
            "key_is_injective": len(set(case.key.values())) == len(case.key),
        },
        "comparative_evidence": {
            "comparator_key_id": case.comparator_key_id,
            "candidate_mean_nll_bits": _round_or_none(observed),
            "comparator_mean_nll_bits": _round_or_none(comparator_nll),
            "nll_advantage_bits": _round_or_none(comparative_effect),
            "signed_effect_below_reporting_floor": (
                comparative_effect is not None
                and 0.0
                <= comparative_effect
                < float(insufficiency_thresholds["comparative_reporting_floor_bits"])
            ),
            "absolute_effect_below_reporting_floor": (
                comparative_effect is not None
                and abs(comparative_effect)
                < float(insufficiency_thresholds["comparative_reporting_floor_bits"])
            ),
            "insufficiency_triggered_by_reporting_floor": any(
                reason.startswith("insufficient_candidate_comparator_effect_below_reporting_floor")
                for reason in insufficiency_reasons
            ),
            "reporting_floor_decision_rule": (
                "a nonnegative effect below the floor causes abstention only when every "
                "non-comparator gate passes; negative effects are evidence against the "
                "candidate and never trigger comparator-floor abstention"
            ),
            "effect_size_unit": "unweighted_mean_of_per_row_mean_bits_per_token",
            "cluster_bootstrap": (
                None
                if comparative_bootstrap is None
                else {
                    key: (round(float(value), 6) if isinstance(value, float) else value)
                    for key, value in comparative_bootstrap.items()
                }
            ),
            "interpretation": (
                "positive values favor the candidate over the named comparator"
                if comparator_nll is not None
                else "not_applicable"
            ),
        },
        "structural_predictability": {
            key: (round(float(value), 6) if isinstance(value, float) else value)
            for key, value in null_stats.items()
        }
        | {"shuffle_seed": shuffle_seed},
        "key_stability_diagnostic": {
            key: (round(float(value), 6) if isinstance(value, float) else value)
            for key, value in stability.items()
        },
        "site_holdout_axis": site_holdout,
        "data_quality": {
            "coverage_gate_row_weighting": "canonical_exact_text_rows_unweighted",
            "clean_primary_input_rows": len(primary_rows),
            "witness_rows_total_including_quarantine": len(all_rows),
            "canonical_evaluation_rows": len(canonical_rows),
            "exact_duplicate_rows_removed_from_primary": len(primary_rows) - len(canonical_rows),
            "witness_rows_represented_by_canonical_texts": witness_rows_represented,
            "duplicate_witness_rows_beyond_canonical": (
                witness_rows_represented - len(canonical_rows)
            ),
            "quarantined_rows": len(quarantine_rows),
            "quarantined_rows_with_clean_exact_text_witness": quarantine_rows_with_clean_witness,
            "quarantined_rows_without_clean_exact_text_witness": (
                len(quarantine_rows) - quarantine_rows_with_clean_witness
            ),
            "effective_source_group_count": effective_groups,
            "source_groups_total_including_quarantine": all_corpus.group_count,
        },
        "evidence_dimensions": {
            "structural_predictability": "reported_separately",
            "mapping_recovery": (
                "reported" if case.gold_key is not None else "not_applicable_no_valid_gold_mapping"
            ),
            "comparative_evidence": (
                "reported"
                if case.comparator_key is not None
                else "not_applicable_no_named_comparator"
            ),
            "evidence_sufficiency": "insufficient" if insufficient_evidence else "sufficient",
        },
        "insufficiency_reasons": insufficiency_reasons,
        "matching_notes": list(case.matching_notes),
    }


def _preflight_case_split_integrity(
    fixture_cases: Sequence[CalibrationCase],
    *,
    n_folds: int,
) -> None:
    """Validate every case's split integrity before any case scoring begins."""

    for case in fixture_cases:
        primary_rows, quarantine_rows = flatten_artifacts(case.artifacts, case_id=case.case_id)
        all_rows = tuple(primary_rows) + tuple(quarantine_rows)
        corpus = prepare_source_corpus(all_rows)
        strict_group_fold_assignments(all_rows, n_folds=n_folds, corpus=corpus)


def run_calibration_audit(*, seed: int) -> dict[str, Any]:
    """Run the frozen six-case protocol-v2 synthetic calibration ladder."""

    registry = load_registry_v2()
    if int(registry["seed"]) != FROZEN_ACCEPTANCE_SEED:
        raise LeakageError(
            "registry seed does not match the protocol manifest frozen acceptance seed"
        )
    try:
        protocol_manifest_sha256 = verify_protocol_manifest()
    except ValueError as exc:
        raise LeakageError(f"protocol manifest verification failed before scoring: {exc}") from exc
    fixture_cases = calibration_cases()
    validate_registry_fixture_conformance(registry, fixture_cases)
    receipt = zero_overlap_receipt()
    if receipt["status"] != "pass":
        raise LeakageError(f"plaintext partition overlap detected before scoring: {receipt!r}")

    correct = correct_key()
    wrong = matched_wrong_key()
    if set(correct) != set(wrong) or set(correct.values()) != set(wrong.values()):
        raise LeakageError("matched wrong key does not preserve the correct key domain/range")
    if any(correct[sign] == wrong[sign] for sign in correct):
        raise LeakageError("matched wrong key is not a no-fixed-point mutation")

    _preflight_case_split_integrity(fixture_cases, n_folds=int(registry["splits"]["folds"]))

    model = train_synthetic_ngram_model(reference_training_plaintext(), vocabulary=TOKENS)
    cases = [
        score_calibration_case(case, registry=registry, seed=seed, model=model)
        for case in fixture_cases
    ]
    by_id = {case["case_id"]: case for case in cases}
    correct_result = by_id["planted_cipher_correct_key"]
    wrong_result = by_id["planted_cipher_matched_wrong_key"]
    within_shuffle_result = by_id["within_shuffle_structured_negative"]
    positive_comparative_effect = correct_result["comparative_evidence"]["nll_advantage_bits"]
    within_shuffle_comparative_effect = within_shuffle_result["comparative_evidence"][
        "nll_advantage_bits"
    ]
    comparator_effect_decomposition = {
        "diagnostic_only_not_a_gate": True,
        "reference_case_id": "within_shuffle_structured_negative",
        "positive_case_comparative_effect_bits": positive_comparative_effect,
        "within_shuffle_nonsequential_reference_effect_bits": within_shuffle_comparative_effect,
        "positive_minus_within_shuffle_reference_heuristic_bits": (
            round(positive_comparative_effect - within_shuffle_comparative_effect, 6)
            if positive_comparative_effect is not None
            and within_shuffle_comparative_effect is not None
            else None
        ),
        "interpretation": (
            "The within-shuffle control destroys sequential order while preserving row sign "
            "multisets. Its correct-key versus matched-wrong-key effect is therefore a "
            "non-sequential frequency/positional-fit reference for this fixed comparator "
            "contrast. Subtracting it from the positive effect is a heuristic scale check, "
            "not an exact additive causal decomposition."
        ),
    }
    positive_threshold = float(
        registry["thresholds"]["positive_control"]["min_comparative_nll_advantage_bits"]
    )
    positive_bootstrap = correct_result["comparative_evidence"]["cluster_bootstrap"]
    positive_control_uncertainty_diagnostic = {
        "diagnostic_only_not_a_gate": True,
        "comparator_gate_threshold_bits": positive_threshold,
        "positive_point_effect_bits": positive_comparative_effect,
        "point_effect_margin_over_gate_bits": (
            round(positive_comparative_effect - positive_threshold, 6)
            if positive_comparative_effect is not None
            else None
        ),
        "bootstrap_percentile_2_5_bits": (
            positive_bootstrap["percentile_2_5_bits"] if positive_bootstrap is not None else None
        ),
        "bootstrap_percentile_97_5_bits": (
            positive_bootstrap["percentile_97_5_bits"] if positive_bootstrap is not None else None
        ),
        "bootstrap_interval_crosses_gate_threshold": (
            bool(
                positive_bootstrap["percentile_2_5_bits"] <= positive_threshold
                <= positive_bootstrap["percentile_97_5_bits"]
            )
            if positive_bootstrap is not None
            else None
        ),
        "interpretation": (
            "The frozen gate uses the positive point effect. This diagnostic shows whether "
            "the source-group bootstrap interval crosses that gate threshold; crossing means "
            "the pass is not uncertainty-robust at the frozen threshold and must not be "
            "overclaimed as strong calibration power."
        ),
    }
    correct_fixture = next(
        case for case in fixture_cases if case.case_id == "planted_cipher_correct_key"
    )
    wrong_fixture = next(
        case for case in fixture_cases if case.case_id == "planted_cipher_matched_wrong_key"
    )
    mutated_fixture = replace(
        correct_fixture,
        key=wrong,
        key_id=wrong_fixture.key_id,
        key_source=wrong_fixture.key_source,
    )
    mutated_result = score_calibration_case(
        mutated_fixture,
        registry=registry,
        seed=seed,
        model=model,
    )
    mutation_receipt = {
        "mutation": "replace_positive_key_with_matched_wrong_key_comparator_held_fixed",
        "same_artifact_rows": correct_fixture.artifacts == mutated_fixture.artifacts,
        "same_comparator_identity": (
            correct_fixture.comparator_key_id == mutated_fixture.comparator_key_id
        ),
        "same_coverage": (
            correct_result["metrics"]["token_coverage"]
            == mutated_result["metrics"]["token_coverage"]
        ),
        "same_candidate_sign_inventory": set(correct) == set(wrong),
        "same_candidate_token_vocabulary": set(correct.values()) == set(wrong.values()),
        "no_fixed_point_mutation": all(correct[sign] != wrong[sign] for sign in correct),
        "equality_fields_are_construction_checks_not_pipeline_evidence": True,
        "mutated_metrics": {
            "gold_key_recovery": mutated_result["metrics"]["gold_key_recovery"],
            "order_advantage_bits": mutated_result["metrics"]["order_advantage_bits"],
            "comparative_effect_size_bits_per_token": mutated_result["metrics"][
                "comparative_effect_size_bits_per_token"
            ],
        },
        "interpretation": (
            "Because the positive case already uses the matched wrong key as comparator, "
            "this mutation makes candidate and comparator identical. The mutated run also "
            "loses gold-key recovery, so the controlled verdict is not-supported rather "
            "than an affirmative negative reading; the equality fields are construction "
            "checks, not independent pipeline-sensitivity evidence."
        ),
        "correct_verdict": correct_result["verdict"],
        "mutated_verdict": mutated_result["verdict"],
        "paired_comparator_reversed_case_verdict": wrong_result["verdict"],
        "breaks_result": (
            correct_result["verdict"] == "fixed_key_positive_control_passed"
            and mutated_result["verdict"] != "fixed_key_positive_control_passed"
        ),
        "paired_case_note": (
            "the separate matched-wrong ladder case also reverses comparator identity; "
            "it is a paired specificity control, not the single-variable mutation"
        ),
    }
    return {
        "schema_version": "calibration-audit-card/v2",
        "milestone_scope": "isolated_synthetic_calibration_only",
        "seed": seed,
        "registry_version": registry["registry_version"],
        "registry_sha256": registry_v2_sha256(),
        "protocol_manifest_sha256": protocol_manifest_sha256,
        "run_type": (
            "frozen_acceptance_seed"
            if seed == int(registry["seed"])
            else "exploratory_nonfrozen_seed_not_acceptance_evidence"
        ),
        "case_count": len(cases),
        "cases": cases,
        "plaintext_partitions": {
            name: sorted(" ".join(sequence) for sequence in values)
            for name, values in plaintext_partitions().items()
        },
        "zero_overlap_receipt": receipt,
        "comparator_effect_decomposition": comparator_effect_decomposition,
        "positive_control_uncertainty_diagnostic": positive_control_uncertainty_diagnostic,
        "mutation_receipt": mutation_receipt,
        "scope_limits": [
            "no real corpus ingestion",
            "no published Indus key scoring",
            "no external adapters",
            "no network access",
            "structured negatives are synthetic analogues rather than historical datasets",
            "the positive control scores an oracle-fixed key and does not prove practical "
            "key induction",
            "oracle-case gold recovery is a vacuous self-comparison when candidate and "
            "gold are identical; induced-key recovery is diagnostic only",
            "acceptance thresholds were developed with local exploratory probes and are not "
            "independently preregistered; hashes are drift receipts, not proof of process",
            "a positive-control pass is a mechanical frozen-gate result, not proof of "
            "uncertainty-robust calibration power",
            "the raw comparator effect includes non-sequential frequency/positional fit; "
            "the within-shuffle decomposition is a heuristic diagnostic rather than a gate",
            "plaintext partitions are exact-form holdouts with reported compositional "
            "near-neighbors",
            "the tuning partition is reserved and unused for fixed-key acceptance scoring",
            "order and comparative scores are unweighted means of per-row mean bits/token",
            "site slicing is descriptive and confounded by the synthetic mould/site assignment",
            "no population false-positive rate is claimed from these few controls",
            "synthetic results are harness-validation evidence only",
        ],
        "leakage_guard": {
            "mode": "strict_transitive_source_group_fail_closed_before_scoring",
            "plaintext_partitions_validated_before_scoring": True,
        },
    }
