import pytest

from indus_eval.cv import LeakageError, validate_no_explicit_fold_leakage
from indus_eval.schema import FlattenedInscription


def row(record_id: str, mould: str, fold: int, signs: tuple[str, ...]) -> FlattenedInscription:
    return FlattenedInscription(
        record_id=record_id,
        case_id="probe",
        artifact_id=f"A-{record_id}",
        face_id=f"F-{record_id}",
        line_id=f"L-{record_id}",
        signs=signs,
        is_complete=True,
        lacuna_mask=tuple(False for _ in signs),
        orientation="impression",
        mould_family_id=mould,
        object_type="seal",
        field_motif="synthetic",
        site="synthetic-site",
        fold_id=fold,
    )


def test_explicit_mould_leakage_fails_closed() -> None:
    rows = [
        row("r1", "MF-leak", 0, ("S001", "S002")),
        row("r2", "MF-leak", 1, ("S003", "S004")),
    ]

    with pytest.raises(LeakageError, match="MF-leak"):
        validate_no_explicit_fold_leakage(rows)


def test_explicit_exact_text_leakage_fails_closed() -> None:
    rows = [
        row("r1", "MF-1", 0, ("S001", "S002")),
        row("r2", "MF-2", 1, ("S001", "S002")),
    ]

    with pytest.raises(LeakageError, match="exact text"):
        validate_no_explicit_fold_leakage(rows)


def test_grouped_assignment_never_splits_moulds() -> None:
    from indus_eval.cv import assign_grouped_folds

    rows = [
        row("r1", "MF-1", 0, ("S001",)),
        row("r2", "MF-1", 0, ("S002",)),
        row("r3", "MF-2", 0, ("S003",)),
        row("r4", "MF-3", 0, ("S004",)),
    ]
    implicit = []
    for item in rows:
        implicit.append(item.model_copy(update={"fold_id": None}))

    assignments = assign_grouped_folds(implicit, n_folds=2)
    by_mould: dict[str, set[int]] = {}
    for item in implicit:
        by_mould.setdefault(item.mould_family_id, set()).add(assignments[item.record_id])

    assert all(len(folds) == 1 for folds in by_mould.values())
