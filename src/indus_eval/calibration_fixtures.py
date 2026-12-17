"""Fixtures for the isolated protocol-v2 calibration ladder."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from indus_eval.fixtures import TOKENS, cipher_mapping
from indus_eval.schema import Artifact, Face, Line, SignSequence

OPENERS = ("ri", "sa", "va")
CORES = ("ka", "li", "mu")
BRIDGES = ("ra", "ta")
CLOSERS = ("na", "ni", "pu", "ti")
OPENER_CORE_COMPATIBILITY = {
    "va": ("ka", "li"),
    "ri": ("mu", "ka"),
    "sa": ("li", "ka"),
}
CORE_CLOSER_COMPATIBILITY = {
    "ka": ("ti", "pu", "na"),
    "mu": ("na", "ni", "ti"),
    "li": ("pu", "ti", "ni"),
}
ROUND_ROBIN_PATTERN = (
    "reference",
    "reference",
    "tuning",
    "evaluation",
    "reference",
    "evaluation",
    "tuning",
    "reference",
    "evaluation",
    "evaluation",
)


@dataclass(frozen=True)
class CalibrationCase:
    case_id: str
    case_role: str
    title: str
    artifacts: tuple[Artifact, ...]
    key: dict[str, str]
    key_id: str
    key_source: str
    comparator_key: dict[str, str] | None
    comparator_key_id: str | None
    gold_key: dict[str, str] | None
    matching_notes: tuple[str, ...]


def _artifact(
    *,
    case: str,
    index: int,
    signs: tuple[str, ...],
    mould_index: int,
    damaged: bool = False,
) -> Artifact:
    lacuna = tuple(damaged and position == len(signs) - 1 for position in range(len(signs)))
    return Artifact(
        artifact_id=f"{case}-A{index:03d}",
        site=f"site-{(mould_index % 3) + 1}",
        object_type="seal" if index % 2 == 0 else "tablet",
        mould_family_id=f"{case}-MF{mould_index:03d}",
        mould_family_status="known",
        source_provenance="protocol-v2-synthetic-generator",
        faces=(
            Face(
                face_id="f1",
                orientation="impression" if index % 2 else "matrix",
                is_complete=not damaged,
                field_motif="fielded" if index % 2 else "plain",
                lines=(Line(line_id="l1", sequence=SignSequence(signs=signs), lacuna_mask=lacuna),),
            ),
        ),
    )


def plaintext_alphabet_check() -> None:
    missing = sorted(set(TOKENS) - set(OPENERS) - set(CORES) - set(BRIDGES) - set(CLOSERS))
    extra = sorted((set(OPENERS) | set(CORES) | set(BRIDGES) | set(CLOSERS)) - set(TOKENS))
    if missing or extra:
        raise ValueError(
            f"positional plaintext alphabet mismatch: missing={missing!r}, extra={extra!r}"
        )


def enumerate_plaintext_forms() -> tuple[tuple[str, ...], ...]:
    """Enumerate compatibility-constrained positional plaintext forms.

    The miniature positive-control language is deliberately not a Cartesian
    product of all positional classes. If every opener/core/closer combination
    were valid, a within-class wrong substitution would remain structurally
    valid everywhere and only tiny frequency accidents could distinguish it
    from the correct key. The compatibility exclusions make sequence grammar,
    rather than fixture labels, carry the positive-control evidence.
    """

    plaintext_alphabet_check()
    forms: set[tuple[str, ...]] = set()
    for opener in OPENERS:
        for core in OPENER_CORE_COMPATIBILITY[opener]:
            for closer in CORE_CLOSER_COMPATIBILITY[core]:
                forms.add((opener, core, closer))
                for bridge in BRIDGES:
                    forms.add((opener, bridge, core, closer))
                    forms.add((opener, core, bridge, closer))
                for first_bridge in BRIDGES:
                    for second_bridge in BRIDGES:
                        forms.add((opener, first_bridge, core, second_bridge, closer))
    return tuple(sorted(forms))


def plaintext_frequency_weight(plaintext: tuple[str, ...]) -> int:
    """Return the frozen coarse frequency weight for a plaintext form."""

    weight = 1
    weight += 2 * int(plaintext[0] == "va")
    weight += int("ka" in plaintext)
    weight += int("ra" in plaintext)
    weight += 2 * int(plaintext[-1] == "ti")
    return weight


def plaintext_partitions() -> dict[str, tuple[tuple[str, ...], ...]]:
    """Assign distinct plaintext forms deterministically to disjoint partitions."""

    partitions: dict[str, list[tuple[str, ...]]] = {
        "reference": [],
        "tuning": [],
        "evaluation": [],
    }
    for position, plaintext in enumerate(enumerate_plaintext_forms()):
        partition = ROUND_ROBIN_PATTERN[position % len(ROUND_ROBIN_PATTERN)]
        partitions[partition].append(plaintext)
    return {name: tuple(values) for name, values in partitions.items()}


def reference_training_plaintext() -> tuple[tuple[str, ...], ...]:
    """Return a frequency-skewed reference sample without changing partition identity."""

    weighted: list[tuple[str, ...]] = []
    for plaintext in plaintext_partitions()["reference"]:
        weighted.extend([plaintext] * plaintext_frequency_weight(plaintext))
    return tuple(weighted)


def _edit_distance(left: tuple[str, ...], right: tuple[str, ...]) -> int:
    previous = list(range(len(right) + 1))
    for left_position, left_token in enumerate(left, start=1):
        current = [left_position]
        for right_position, right_token in enumerate(right, start=1):
            current.append(
                min(
                    previous[right_position] + 1,
                    current[-1] + 1,
                    previous[right_position - 1] + int(left_token != right_token),
                )
            )
        previous = current
    return previous[-1]


def _shared_prefix_length(left: tuple[str, ...], right: tuple[str, ...]) -> int:
    length = 0
    for left_token, right_token in zip(left, right, strict=False):
        if left_token != right_token:
            break
        length += 1
    return length


def _bigram_types(values: tuple[tuple[str, ...], ...]) -> set[tuple[str, str]]:
    return {
        (sequence[position], sequence[position + 1])
        for sequence in values
        for position in range(len(sequence) - 1)
    }


def _partition_similarity_diagnostics(
    left_values: tuple[tuple[str, ...], ...],
    right_values: tuple[tuple[str, ...], ...],
) -> dict[str, object]:
    distances: list[int] = []
    prefixes: list[int] = []
    for left in left_values:
        for right in right_values:
            distances.append(_edit_distance(left, right))
            prefixes.append(_shared_prefix_length(left, right))
    return {
        "diagnostic_only_not_an_exact_overlap_gate": True,
        "pairwise_comparison_count": len(distances),
        "minimum_edit_distance": min(distances),
        "edit_distance_at_most_one_pair_count": sum(distance <= 1 for distance in distances),
        "maximum_shared_prefix_length": max(prefixes),
        "shared_bigram_type_count": len(
            _bigram_types(left_values) & _bigram_types(right_values)
        ),
    }


def zero_overlap_receipt() -> dict[str, object]:
    partitions = plaintext_partitions()
    sets = {name: set(values) for name, values in partitions.items()}
    pair_names = (
        ("reference", "tuning"),
        ("reference", "evaluation"),
        ("tuning", "evaluation"),
    )
    pairs: dict[str, dict[str, object]] = {}
    for left, right in pair_names:
        overlap = len(sets[left] & sets[right])
        pairs[f"{left}_vs_{right}"] = {
            "overlap_count": overlap,
            "pass": overlap == 0,
            "near_neighbor_diagnostics": _partition_similarity_diagnostics(
                partitions[left],
                partitions[right],
            ),
        }
    passed = all(bool(pair["pass"]) for pair in pairs.values())
    return {
        "status": "pass" if passed else "fail",
        "pass": passed,
        "normalization": "exact_token_tuple",
        "independence_interpretation": (
            "exact-form holdout with compositional template overlap reported; "
            "not a template-family or edit-neighborhood holdout"
        ),
        "partition_counts": {name: len(values) for name, values in partitions.items()},
        "partition_unique_counts": {name: len(sets[name]) for name in sorted(sets)},
        "pairs": pairs,
    }


def correct_key() -> dict[str, str]:
    return cipher_mapping()


def matched_wrong_key() -> dict[str, str]:
    """Apply a fixed no-fixed-point rotation within each positional token class.

    A position-blind token cycle is too easy a comparator: the correct key
    implicitly benefits from positional information that the wrong key is not
    allowed to use. Rotating inside the pre-registered positional classes gives
    both mappings the same vocabulary, freedom, coverage, and broad positional
    information while still making every sign assignment wrong.
    """

    correct = correct_key()
    token_to_sign = {token: sign for sign, token in correct.items()}
    wrong: dict[str, str] = {}
    for positional_class in (OPENERS, CORES, BRIDGES, CLOSERS):
        for index, token in enumerate(positional_class):
            sign = token_to_sign[token]
            wrong[sign] = positional_class[(index + 1) % len(positional_class)]
    if set(wrong) != set(correct) or any(wrong[sign] == correct[sign] for sign in correct):
        raise ValueError("matched wrong key must be a total no-fixed-point positional rotation")
    return wrong


def control_rank_key(artifacts: tuple[Artifact, ...]) -> dict[str, str]:
    """Map frequent canonical-row control signs onto frequent reference tokens injectively."""

    sign_counts: dict[str, int] = {}
    seen_sequences: set[tuple[str, ...]] = set()
    for artifact in artifacts:
        for face in artifact.faces:
            for line in face.lines:
                sequence = line.sequence.signs
                if sequence in seen_sequences:
                    continue
                seen_sequences.add(sequence)
                for sign in sequence:
                    sign_counts[sign] = sign_counts.get(sign, 0) + 1
    token_counts: dict[str, int] = {}
    for plaintext in reference_training_plaintext():
        for token in plaintext:
            token_counts[token] = token_counts.get(token, 0) + 1
    ranked_signs = sorted(sign_counts, key=lambda sign: (-sign_counts[sign], sign))
    ranked_tokens = sorted(TOKENS, key=lambda token: (-token_counts.get(token, 0), token))
    if len(ranked_signs) > len(ranked_tokens):
        raise ValueError("control key cannot be injective with more signs than tokens")
    return {sign: ranked_tokens[index] for index, sign in enumerate(ranked_signs)}


def _positive_evaluation_artifacts() -> tuple[Artifact, ...]:
    evaluation = tuple(sorted(plaintext_partitions()["evaluation"]))
    if len(evaluation) != 64:
        raise ValueError("positive evaluation partition must provide exactly 64 distinct forms")
    artifacts: list[Artifact] = []
    token_to_sign = {token: sign for sign, token in correct_key().items()}
    for mould_index, plaintext in enumerate(evaluation):
        signs = tuple(token_to_sign[token] for token in plaintext)
        for position in range(3):
            index = mould_index * 3 + position
            artifacts.append(
                _artifact(
                    case="planted-positive",
                    index=index,
                    signs=signs,
                    mould_index=mould_index,
                    damaged=False,
                )
            )
    damaged_signs = tuple(token_to_sign[token] for token in evaluation[0])
    artifacts.extend(
        [
            _artifact(
                case="planted-positive",
                index=192,
                signs=damaged_signs,
                mould_index=64,
                damaged=True,
            ),
            _artifact(
                case="planted-positive",
                index=193,
                signs=damaged_signs,
                mould_index=64,
                damaged=True,
            ),
        ]
    )
    return tuple(artifacts)


def _remapped_sign_rows(
    source: tuple[Artifact, ...],
    *,
    case: str,
    sign_transform: Callable[[tuple[str, ...], int], tuple[str, ...]],
) -> tuple[Artifact, ...]:
    artifacts: list[Artifact] = []
    for artifact_index, source_artifact in enumerate(source[:192]):
        face = source_artifact.faces[0]
        line = face.lines[0]
        signs = sign_transform(line.sequence.signs, artifact_index)
        artifacts.append(
            _artifact(
                case=case,
                index=artifact_index,
                signs=signs,
                mould_index=artifact_index // 3,
                damaged=False,
            )
        )
    return tuple(artifacts)


def _sigil_artifacts(length_pattern: tuple[int, ...]) -> tuple[Artifact, ...]:
    sign_ids = tuple(f"S{index:03d}" for index in range(1, 13))
    artifacts: list[Artifact] = []
    for index in range(len(length_pattern)):
        length = length_pattern[index]
        a = sign_ids[index % 4]
        b = sign_ids[4 + ((index // 4) % 4)]
        c = sign_ids[8 + ((index // 16) % 4)]
        signs: tuple[str, ...]
        if length == 3:
            signs = (a, b, a)
        elif length == 4:
            signs = (a, b, b, c)
        elif length == 5:
            signs = (a, b, b, c, a)
        else:
            raise ValueError(f"unsupported matched control row length: {length}")
        artifacts.append(
            _artifact(case="sigil-negative", index=index, signs=signs, mould_index=index // 3)
        )
    return tuple(artifacts)


def _heraldic_artifacts(length_pattern: tuple[int, ...]) -> tuple[Artifact, ...]:
    sign_ids = tuple(f"S{index:03d}" for index in range(1, 13))
    artifacts: list[Artifact] = []
    for index in range(len(length_pattern)):
        length = length_pattern[index]
        a = sign_ids[index % 6]
        b = sign_ids[6 + ((index // 6) % 6)]
        c = sign_ids[(index // 36) % 6]
        signs: tuple[str, ...]
        if length == 3:
            signs = (a, b, a)
        elif length == 4:
            signs = (a, b, a, c)
        elif length == 5:
            signs = (a, b, a, c, b)
        else:
            raise ValueError(f"unsupported matched control row length: {length}")
        artifacts.append(
            _artifact(case="heraldic-negative", index=index, signs=signs, mould_index=index // 3)
        )
    return tuple(artifacts)


def _shuffled_positive_artifacts() -> tuple[Artifact, ...]:
    positive = _positive_evaluation_artifacts()

    def transform(signs: tuple[str, ...], index: int) -> tuple[str, ...]:
        values = list(signs)
        local = np.random.default_rng(42043 + index)
        for _ in range(64):
            local.shuffle(values)
            if all(value != original for value, original in zip(values, signs, strict=True)):
                return tuple(values)
        raise ValueError(f"could not derange within-shuffle row {index} after 64 draws")

    return _remapped_sign_rows(positive, case="within-shuffle", sign_transform=transform)


def _sparse_ambiguous_artifacts() -> tuple[Artifact, ...]:
    evaluation = [item for item in plaintext_partitions()["evaluation"] if len(item) == 3]
    token_to_sign = {token: sign for sign, token in correct_key().items()}
    artifacts: list[Artifact] = []
    for index, plaintext in enumerate(evaluation[:6]):
        signs = tuple(token_to_sign[token] for token in plaintext)
        artifacts.append(
            _artifact(case="sparse-ambiguous", index=index, signs=signs, mould_index=index // 2)
        )
    return tuple(artifacts)


def calibration_cases() -> tuple[CalibrationCase, ...]:
    correct = correct_key()
    wrong = matched_wrong_key()
    positive = _positive_evaluation_artifacts()
    length_pattern = tuple(
        len(artifact.faces[0].lines[0].sequence.signs) for artifact in positive[:192]
    )
    sigil = _sigil_artifacts(length_pattern)
    heraldic = _heraldic_artifacts(length_pattern)
    key_match_note = (
        "correct and matched-wrong keys share sign inventory, token vocabulary, "
        "coverage, and fixed-key scoring budget"
    )
    structured_negative_note = (
        "raw witness row length distribution matched before deduplication; canonical "
        "deduplicated length distribution is not exactly matched in duplicate-heavy "
        "controls; exact slot topology and token vocabulary not matched"
    )
    wrong_key_limitation_note = (
        "matched wrong key is a fixed no-fixed-point rotation inside each positional "
        "token class; it is a matched control, not a hardest adversarial wrong key"
    )
    order_not_mapping_note = (
        "order/structure can remain high under positional-class-preserving relabeling; "
        "structural predictability is not key-recovery evidence"
    )
    smoothing_limitation_note = (
        "the smoothed bigram component can leniently score unseen closer-initial "
        "continuations; this known smoothing artifact is not evidence of linguistic correctness"
    )
    comparator_notes = (
        key_match_note,
        wrong_key_limitation_note,
        order_not_mapping_note,
        smoothing_limitation_note,
    )
    structured_scope_notes = (
        "structured negatives are synthetic analogues, not historical emblem datasets",
        (
            "control keys are injective and use the same 12-token vocabulary "
            "and full observed-sign coverage"
        ),
        (
            "structured-negative control keys are frequency-fitted to the canonical rows "
            "being scored; they are strong fixed decoys, not independently induced keys"
        ),
        structured_negative_note,
    )
    return (
        CalibrationCase(
            case_id="planted_cipher_correct_key",
            case_role="positive",
            title="Planted cipher — correct key",
            artifacts=positive,
            key=correct,
            key_id="correct_positional_substitution_v2",
            key_source="oracle_fixed_key",
            comparator_key=wrong,
            comparator_key_id="matched_wrong_positional_cycle_v2",
            gold_key=correct,
            matching_notes=comparator_notes,
        ),
        CalibrationCase(
            case_id="planted_cipher_matched_wrong_key",
            case_role="mutation",
            title="Planted cipher — matched wrong key mutation",
            artifacts=positive,
            key=wrong,
            key_id="matched_wrong_positional_cycle_v2",
            key_source="oracle_fixed_key_mutation",
            comparator_key=correct,
            comparator_key_id="correct_positional_substitution_v2",
            gold_key=correct,
            matching_notes=(
                *comparator_notes,
                (
                    "paired specificity case reverses both candidate and comparator roles; "
                    "the audit mutation receipt separately tests a single-variable key replacement"
                ),
            ),
        ),
        CalibrationCase(
            case_id="synthetic_sigil_structured_negative",
            case_role="negative",
            title="Synthetic SIGIL-like structured negative",
            artifacts=sigil,
            key=control_rank_key(sigil),
            key_id="sigil_rank_decoy_v2",
            key_source="fixed_rank_control_key",
            comparator_key=None,
            comparator_key_id=None,
            gold_key=None,
            matching_notes=structured_scope_notes,
        ),
        CalibrationCase(
            case_id="heraldic_structured_negative",
            case_role="negative",
            title="Heraldic structured negative",
            artifacts=heraldic,
            key=control_rank_key(heraldic),
            key_id="heraldic_rank_decoy_v2",
            key_source="fixed_rank_control_key",
            comparator_key=None,
            comparator_key_id=None,
            gold_key=None,
            matching_notes=structured_scope_notes,
        ),
        CalibrationCase(
            case_id="within_shuffle_structured_negative",
            case_role="negative",
            title="Within-inscription shuffle structured negative",
            artifacts=_shuffled_positive_artifacts(),
            key=correct,
            key_id="correct_positional_substitution_v2",
            key_source="oracle_fixed_key_on_shuffled_rows",
            comparator_key=wrong,
            comparator_key_id="matched_wrong_positional_cycle_v2",
            gold_key=correct,
            matching_notes=(
                *comparator_notes,
                "row sign multisets matched; within-row order destroyed",
            ),
        ),
        CalibrationCase(
            case_id="sparse_ambiguous_positive",
            case_role="ambiguity",
            title="Sparse ambiguous positive",
            artifacts=_sparse_ambiguous_artifacts(),
            key=correct,
            key_id="correct_positional_substitution_v2",
            key_source="oracle_fixed_key_sparse_probe",
            comparator_key=wrong,
            comparator_key_id="matched_wrong_positional_cycle_v2",
            gold_key=correct,
            matching_notes=(
                *comparator_notes,
                "deliberately sparse short observation set",
            ),
        ),
    )
