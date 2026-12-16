"""Deduplication and grouped split utilities with fail-closed leakage checks."""

from collections import defaultdict
from collections.abc import Iterable

from indus_eval.schema import FlattenedInscription


class LeakageError(RuntimeError):
    """Raised before scoring when train/test leakage is explicit or implied."""


def validate_no_explicit_fold_leakage(rows: Iterable[FlattenedInscription]) -> None:
    """Reject adversarial explicit fold assignments before any scoring occurs."""

    assigned = [row for row in rows if row.fold_id is not None]
    if not assigned:
        return

    exact_folds: dict[tuple[str, ...], set[int]] = defaultdict(set)
    mould_folds: dict[str, set[int]] = defaultdict(set)
    fallback_site_folds: dict[str, set[int]] = defaultdict(set)

    for row in assigned:
        assert row.fold_id is not None
        exact_folds[row.exact_text_key].add(row.fold_id)
        if row.mould_family_id:
            mould_folds[row.mould_family_id].add(row.fold_id)
        else:
            fallback_site_folds[row.site].add(row.fold_id)

    for signs, folds in sorted(exact_folds.items()):
        if len(folds) > 1:
            raise LeakageError(f"exact text appears in multiple explicit folds: {signs!r}")
    for mould, folds in sorted(mould_folds.items()):
        if len(folds) > 1:
            raise LeakageError(f"mould family {mould} appears in multiple explicit folds")
    for site, folds in sorted(fallback_site_folds.items()):
        if len(folds) > 1:
            raise LeakageError(f"site fallback group {site} appears in multiple explicit folds")


def dedupe_exact_text(
    rows: Iterable[FlattenedInscription],
) -> tuple[list[FlattenedInscription], int]:
    """Keep one deterministic exemplar per exact sign sequence."""

    chosen: dict[tuple[str, ...], FlattenedInscription] = {}
    duplicate_count = 0
    for row in sorted(rows, key=lambda item: item.record_id):
        key = row.exact_text_key
        if key in chosen:
            duplicate_count += 1
        else:
            chosen[key] = row
    return [chosen[key] for key in sorted(chosen)], duplicate_count


def grouping_key(row: FlattenedInscription) -> str:
    """Return the anti-leakage group key for a row."""

    return row.mould_family_id or f"site:{row.site}"


def assign_grouped_folds(
    rows: Iterable[FlattenedInscription],
    *,
    n_folds: int,
) -> dict[str, int]:
    """Assign disjoint mould/site groups to folds using deterministic balancing."""

    if n_folds < 2:
        raise ValueError("n_folds must be at least 2")
    rows_list = list(rows)
    if any(row.fold_id is not None for row in rows_list):
        validate_no_explicit_fold_leakage(rows_list)
        missing = [row.record_id for row in rows_list if row.fold_id is None]
        if missing:
            raise LeakageError(f"mixed explicit and implicit fold assignments: {missing!r}")
        return {row.record_id: int(row.fold_id) for row in rows_list if row.fold_id is not None}

    groups: dict[str, list[FlattenedInscription]] = defaultdict(list)
    for row in rows_list:
        groups[grouping_key(row)].append(row)

    fold_sizes = [0 for _ in range(n_folds)]
    assignments: dict[str, int] = {}
    for group in sorted(groups, key=lambda item: (-len(groups[item]), item)):
        target = min(range(n_folds), key=lambda index: (fold_sizes[index], index))
        for row in groups[group]:
            assignments[row.record_id] = target
        fold_sizes[target] += len(groups[group])
    return assignments
