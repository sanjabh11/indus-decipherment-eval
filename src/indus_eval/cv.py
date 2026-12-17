"""Deduplication and grouped split utilities with fail-closed leakage checks."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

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


@dataclass(frozen=True)
class SourceGroup:
    """Transitive independent-source group used by the revised split protocol."""

    group_id: str
    rows: tuple[FlattenedInscription, ...]
    record_ids: tuple[str, ...]
    artifact_ids: tuple[str, ...]
    mould_family_ids: tuple[str, ...]
    exact_texts: tuple[tuple[str, ...], ...]
    sites: tuple[str, ...]

    @property
    def row_count(self) -> int:
        return len(self.rows)


@dataclass(frozen=True)
class CanonicalText:
    """Canonical exact-text exemplar with duplicate witnesses preserved."""

    exact_text_key: tuple[str, ...]
    exemplar: FlattenedInscription
    witness_record_ids: tuple[str, ...]
    witness_count: int
    source_group_id: str


@dataclass(frozen=True)
class SourceCorpus:
    """Grouped provenance view constructed before deduplication or scoring."""

    groups: tuple[SourceGroup, ...]
    canonical_texts: tuple[CanonicalText, ...]
    exact_duplicate_rows_removed: int
    group_by_record_id: Mapping[str, str]
    canonical_by_text: Mapping[tuple[str, ...], CanonicalText]

    @property
    def group_count(self) -> int:
        return len(self.groups)

    @property
    def canonical_count(self) -> int:
        return len(self.canonical_texts)


def _union_find_components(rows: list[FlattenedInscription]) -> list[list[FlattenedInscription]]:
    parent = {row.record_id: row.record_id for row in rows}

    def find(record_id: str) -> str:
        root = record_id
        while parent[root] != root:
            root = parent[root]
        while parent[record_id] != record_id:
            parent[record_id], record_id = root, parent[record_id]
        return root

    def union(left: str, right: str) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root == right_root:
            return
        if right_root < left_root:
            left_root, right_root = right_root, left_root
        parent[right_root] = left_root

    by_artifact: dict[str, list[FlattenedInscription]] = defaultdict(list)
    by_mould: dict[str, list[FlattenedInscription]] = defaultdict(list)
    by_exact_text: dict[tuple[str, ...], list[FlattenedInscription]] = defaultdict(list)
    for row in rows:
        if row.artifact_id.strip():
            by_artifact[row.artifact_id].append(row)
        if row.mould_family_status == "known" and row.mould_family_id.strip():
            by_mould[row.mould_family_id].append(row)
        by_exact_text[row.exact_text_key].append(row)

    for relations in (by_artifact, by_mould, by_exact_text):
        for related_rows in relations.values():
            first = related_rows[0].record_id
            for row in related_rows[1:]:
                union(first, row.record_id)

    components: dict[str, list[FlattenedInscription]] = defaultdict(list)
    for row in rows:
        components[find(row.record_id)].append(row)
    return list(components.values())


def prepare_source_corpus(rows: Iterable[FlattenedInscription]) -> SourceCorpus:
    """Build transitive source groups before exact-text canonicalization.

    Artifact identity, known mould family, and exact normalized text are grouping
    evidence. Missing mould or site metadata is never invented; an unknown mould
    simply contributes no mould edge. Exact-text witnesses are canonicalized only
    after those relations have been preserved.
    """

    rows_list = sorted(rows, key=lambda row: row.record_id)
    record_ids = [row.record_id for row in rows_list]
    if len(record_ids) != len(set(record_ids)):
        raise LeakageError("record_id values must be unique")
    if not rows_list:
        return SourceCorpus(
            groups=(),
            canonical_texts=(),
            exact_duplicate_rows_removed=0,
            group_by_record_id={},
            canonical_by_text={},
        )

    components = _union_find_components(rows_list)
    components.sort(key=lambda component: min(row.record_id for row in component))
    groups: list[SourceGroup] = []
    group_by_record_id: dict[str, str] = {}
    for position, component in enumerate(components, start=1):
        group_id = f"SG{position:04d}"
        component_rows = tuple(sorted(component, key=lambda row: row.record_id))
        for row in component_rows:
            group_by_record_id[row.record_id] = group_id
        groups.append(
            SourceGroup(
                group_id=group_id,
                rows=component_rows,
                record_ids=tuple(row.record_id for row in component_rows),
                artifact_ids=tuple(
                    sorted({row.artifact_id for row in component_rows if row.artifact_id})
                ),
                mould_family_ids=tuple(
                    sorted(
                        {
                            row.mould_family_id
                            for row in component_rows
                            if row.mould_family_status == "known" and row.mould_family_id
                        }
                    )
                ),
                exact_texts=tuple(sorted({row.exact_text_key for row in component_rows})),
                sites=tuple(sorted({row.site for row in component_rows if row.site})),
            )
        )

    witnesses_by_text: dict[tuple[str, ...], list[FlattenedInscription]] = defaultdict(list)
    for row in rows_list:
        witnesses_by_text[row.exact_text_key].append(row)
    canonical_by_text: dict[tuple[str, ...], CanonicalText] = {}
    for exact_text in sorted(witnesses_by_text):
        witnesses = tuple(sorted(witnesses_by_text[exact_text], key=lambda row: row.record_id))
        clean_witnesses = tuple(
            row for row in witnesses if row.is_complete and not any(row.lacuna_mask)
        )
        canonical_by_text[exact_text] = CanonicalText(
            exact_text_key=exact_text,
            exemplar=clean_witnesses[0] if clean_witnesses else witnesses[0],
            witness_record_ids=tuple(row.record_id for row in witnesses),
            witness_count=len(witnesses),
            source_group_id=group_by_record_id[witnesses[0].record_id],
        )

    return SourceCorpus(
        groups=tuple(groups),
        canonical_texts=tuple(canonical_by_text[text] for text in sorted(canonical_by_text)),
        exact_duplicate_rows_removed=len(rows_list) - len(canonical_by_text),
        group_by_record_id=group_by_record_id,
        canonical_by_text=canonical_by_text,
    )


def validate_strict_explicit_folds(
    rows: Iterable[FlattenedInscription],
    *,
    n_folds: int,
) -> None:
    """Validate complete, in-range explicit folds against transitive source groups."""

    if n_folds < 2:
        raise ValueError("n_folds must be at least 2")
    rows_list = list(rows)
    explicitly_assigned = [row for row in rows_list if row.fold_id is not None]
    if not explicitly_assigned:
        return
    missing = [row.record_id for row in rows_list if row.fold_id is None]
    if missing:
        raise LeakageError(f"mixed explicit and implicit fold assignments: {missing!r}")

    invalid = sorted(
        {
            int(row.fold_id)
            for row in rows_list
            if row.fold_id is not None and not 0 <= row.fold_id < n_folds
        }
    )
    if invalid:
        raise LeakageError(f"explicit fold id(s) {invalid!r} out of range for n_folds={n_folds}")

    artifact_folds: dict[str, set[int]] = defaultdict(set)
    mould_folds: dict[str, set[int]] = defaultdict(set)
    exact_folds: dict[tuple[str, ...], set[int]] = defaultdict(set)
    group_folds: dict[str, set[int]] = defaultdict(set)
    corpus = prepare_source_corpus(rows_list)
    for row in rows_list:
        assert row.fold_id is not None
        artifact_folds[row.artifact_id].add(row.fold_id)
        if row.mould_family_status == "known" and row.mould_family_id:
            mould_folds[row.mould_family_id].add(row.fold_id)
        exact_folds[row.exact_text_key].add(row.fold_id)
        group_folds[corpus.group_by_record_id[row.record_id]].add(row.fold_id)

    for artifact_id, folds in sorted(artifact_folds.items()):
        if artifact_id and len(folds) > 1:
            raise LeakageError(f"artifact {artifact_id} appears in multiple explicit folds")
    for mould_id, folds in sorted(mould_folds.items()):
        if len(folds) > 1:
            raise LeakageError(f"mould family {mould_id} appears in multiple explicit folds")
    for signs, folds in sorted(exact_folds.items()):
        if len(folds) > 1:
            raise LeakageError(
                f"exact normalized text appears in multiple explicit folds: {signs!r}"
            )
    for group_id, folds in sorted(group_folds.items()):
        if len(folds) > 1:
            raise LeakageError(f"connected source group {group_id} spans multiple explicit folds")


def assign_group_ids_to_folds(
    group_sizes: Mapping[str, int],
    *,
    n_folds: int,
) -> dict[str, int]:
    """Balance precomputed source-group IDs into deterministic folds."""

    if n_folds < 2:
        raise ValueError("n_folds must be at least 2")
    fold_sizes = [0 for _ in range(n_folds)]
    assignments: dict[str, int] = {}
    for group_id in sorted(group_sizes, key=lambda item: (-group_sizes[item], item)):
        target = min(range(n_folds), key=lambda index: (fold_sizes[index], index))
        assignments[group_id] = target
        fold_sizes[target] += group_sizes[group_id]
    return assignments


def assign_strict_grouped_folds(
    rows: Iterable[FlattenedInscription],
    *,
    n_folds: int,
) -> dict[str, int]:
    """Assign transitive source groups to folds without using site as a fallback."""

    if n_folds < 2:
        raise ValueError("n_folds must be at least 2")
    rows_list = list(rows)
    if any(row.fold_id is not None for row in rows_list):
        validate_strict_explicit_folds(rows_list, n_folds=n_folds)
        return {row.record_id: int(row.fold_id) for row in rows_list if row.fold_id is not None}

    corpus = prepare_source_corpus(rows_list)
    group_sizes = {group.group_id: group.row_count for group in corpus.groups}
    group_assignments = assign_group_ids_to_folds(group_sizes, n_folds=n_folds)
    return {
        row.record_id: group_assignments[corpus.group_by_record_id[row.record_id]]
        for row in rows_list
    }
