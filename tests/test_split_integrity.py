import pytest

from indus_eval.cv import (
    LeakageError,
    assign_strict_grouped_folds,
    prepare_source_corpus,
    validate_strict_explicit_folds,
)
from indus_eval.schema import FlattenedInscription


def probe_row(
    record_id: str,
    *,
    artifact_id: str | None = None,
    mould: str = "",
    mould_status: str = "unknown",
    fold: int | None = None,
    signs: tuple[str, ...] = ("S001",),
    site: str = "site-a",
) -> FlattenedInscription:
    return FlattenedInscription(
        record_id=record_id,
        case_id="split-integrity-probe",
        artifact_id=artifact_id or f"A-{record_id}",
        face_id=f"F-{record_id}",
        line_id="L1",
        signs=signs,
        is_complete=True,
        lacuna_mask=tuple(False for _ in signs),
        orientation="impression",
        mould_family_id=mould,
        mould_family_status=mould_status,
        object_type="seal",
        field_motif="synthetic",
        site=site,
        source_provenance="synthetic-test",
        reading_uncertainty=0.0,
        fold_id=fold,
    )


def test_same_artifact_faces_cannot_cross_explicit_folds_when_mould_labels_differ() -> None:
    rows = [
        probe_row(
            "A1/F1", artifact_id="A1", mould="MF-x", mould_status="known", fold=0, signs=("S001",)
        ),
        probe_row(
            "A1/F2", artifact_id="A1", mould="MF-y", mould_status="known", fold=1, signs=("S002",)
        ),
    ]

    with pytest.raises(LeakageError, match="artifact A1"):
        validate_strict_explicit_folds(rows, n_folds=3)


def test_transitive_source_group_is_kept_in_one_implicit_fold() -> None:
    rows = [
        probe_row("r1", artifact_id="A1", mould="MF-1", mould_status="known", signs=("S001",)),
        probe_row("r2", artifact_id="A1", mould="MF-2", mould_status="known", signs=("S002",)),
        probe_row("r3", artifact_id="A2", mould="MF-2", mould_status="known", signs=("S003",)),
        probe_row("r4", artifact_id="A3", mould="MF-3", mould_status="known", signs=("S003",)),
    ]

    assignments = assign_strict_grouped_folds(rows, n_folds=3)

    assert len({assignments[row.record_id] for row in rows}) == 1


def test_exact_duplicate_across_explicit_folds_fails_closed() -> None:
    rows = [
        probe_row("r1", mould="MF-1", mould_status="known", fold=0, signs=("S001", "S002")),
        probe_row("r2", mould="MF-2", mould_status="known", fold=1, signs=("S001", "S002")),
    ]

    with pytest.raises(LeakageError, match="exact normalized text"):
        validate_strict_explicit_folds(rows, n_folds=3)


def test_out_of_range_explicit_fold_is_rejected() -> None:
    rows = [
        probe_row("r0", mould="MF-0", mould_status="known", fold=0, signs=("S001",)),
        probe_row("r1", mould="MF-1", mould_status="known", fold=1, signs=("S002",)),
        probe_row("r9", mould="MF-9", mould_status="known", fold=9, signs=("S009",)),
    ]

    with pytest.raises(LeakageError, match="out of range"):
        validate_strict_explicit_folds(rows, n_folds=3)


def test_negative_explicit_fold_is_rejected() -> None:
    rows = [
        probe_row("r0", mould="MF-0", mould_status="known", fold=0, signs=("S001",)),
        probe_row("r1", mould="MF-1", mould_status="known", fold=-1, signs=("S002",)),
    ]

    with pytest.raises(LeakageError, match="out of range"):
        validate_strict_explicit_folds(rows, n_folds=3)


def test_mixed_explicit_and_implicit_fold_assignments_are_rejected() -> None:
    rows = [
        probe_row("r0", mould="MF-0", mould_status="known", fold=0, signs=("S001",)),
        probe_row("r1", mould="MF-1", mould_status="known", fold=None, signs=("S002",)),
    ]

    with pytest.raises(LeakageError, match="mixed explicit"):
        validate_strict_explicit_folds(rows, n_folds=3)


def test_valid_grouped_case_passes_and_missing_mould_is_not_invented() -> None:
    rows = [
        probe_row("r1", artifact_id="A1", mould="", mould_status="unknown", signs=("S001",)),
        probe_row("r2", artifact_id="A1", mould="", mould_status="unknown", signs=("S002",)),
        probe_row("r3", artifact_id="A2", mould="", mould_status="unknown", signs=("S003",)),
        probe_row("r4", artifact_id="A3", mould="MF-3", mould_status="known", signs=("S004",)),
    ]

    assignments = assign_strict_grouped_folds(rows, n_folds=2)

    assert assignments["r1"] == assignments["r2"]
    assert set(assignments.values()) <= {0, 1}
    corpus = prepare_source_corpus(rows)
    assert corpus.group_count >= 3


def test_valid_explicit_grouped_folds_are_honored_not_reassigned() -> None:
    rows = [
        probe_row(
            "r1", artifact_id="A1", mould="MF-1", mould_status="known",
            fold=2, signs=("S001",),
        ),
        probe_row(
            "r2", artifact_id="A1", mould="MF-1", mould_status="known",
            fold=2, signs=("S001",),
        ),
        probe_row(
            "r3", artifact_id="A2", mould="MF-2", mould_status="known",
            fold=0, signs=("S002",),
        ),
        probe_row(
            "r4", artifact_id="A3", mould="MF-3", mould_status="known",
            fold=1, signs=("S003",),
        ),
    ]

    assignments = assign_strict_grouped_folds(rows, n_folds=3)

    assert assignments == {"r1": 2, "r2": 2, "r3": 0, "r4": 1}


def test_source_corpus_prefers_clean_witness_as_canonical_exemplar() -> None:
    damaged = probe_row(
        "r1", artifact_id="A1", mould="MF-1", mould_status="known", signs=("S001", "S002")
    ).model_copy(update={"is_complete": False})
    clean = probe_row(
        "r2", artifact_id="A1", mould="MF-1", mould_status="known", signs=("S001", "S002")
    )

    corpus = prepare_source_corpus([damaged, clean])

    canonical = corpus.canonical_by_text[("S001", "S002")]
    assert canonical.exemplar.record_id == "r2"
    assert canonical.witness_count == 2


def test_exact_duplicate_witness_counts_are_preserved_before_canonical_scoring() -> None:
    rows = [
        probe_row(
            "r1", artifact_id="A1", mould="MF-1", mould_status="known", signs=("S001", "S002")
        ),
        probe_row(
            "r2", artifact_id="A1", mould="MF-1", mould_status="known", signs=("S001", "S002")
        ),
        probe_row(
            "r3", artifact_id="A2", mould="MF-1", mould_status="known", signs=("S001", "S002")
        ),
        probe_row("r4", artifact_id="A3", mould="MF-2", mould_status="known", signs=("S003",)),
    ]

    corpus = prepare_source_corpus(rows)

    assert corpus.canonical_count == 2
    assert corpus.exact_duplicate_rows_removed == 2
    canonical = corpus.canonical_by_text[("S001", "S002")]
    assert canonical.witness_count == 3
    assert canonical.witness_record_ids == ("r1", "r2", "r3")
