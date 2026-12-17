"""Command-line interface for the isolated synthetic milestone."""

import argparse
import sys
from pathlib import Path

from indus_eval.audit import (
    OutputDirectoryNotEmptyError,
    write_audit_bundle,
    write_calibration_audit_bundle,
)
from indus_eval.cv import (
    LeakageError,
    assign_strict_grouped_folds,
    prepare_source_corpus,
    validate_strict_explicit_folds,
)
from indus_eval.fixtures import synthetic_cases
from indus_eval.schema import FlattenedInscription, MouldFamilyStatus

INTEGRITY_PROBES = (
    "artifact-overlap",
    "mould-overlap",
    "exact-overlap",
    "out-of-range-fold",
    "mixed-fold",
    "transitive-valid",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="indus_eval")
    subparsers = parser.add_subparsers(dest="command", required=True)
    audit = subparsers.add_parser(
        "audit-synthetic", help="run the closed synthetic milestone audit"
    )
    audit.add_argument("--out", type=Path, default=Path("artifacts/synthetic-run"))
    audit.add_argument("--seed", type=int, default=42)
    audit.add_argument(
        "--leakage-probe",
        action="store_true",
        help="run the deliberate leakage case, which must fail before scoring",
    )

    calibration = subparsers.add_parser(
        "audit-calibration", help="run the protocol-v2 synthetic calibration audit"
    )
    calibration.add_argument("--out", type=Path, default=Path("artifacts/calibration-run"))
    calibration.add_argument("--seed", type=int, default=42)
    calibration.add_argument(
        "--integrity-probe",
        choices=INTEGRITY_PROBES,
        help="validate a split/provenance probe without scoring or writing output",
    )
    return parser


def _probe_row(
    record_id: str,
    *,
    artifact_id: str | None = None,
    mould: str = "",
    mould_status: MouldFamilyStatus = "unknown",
    fold: int | None = None,
    signs: tuple[str, ...] = ("S001",),
) -> FlattenedInscription:
    return FlattenedInscription(
        record_id=record_id,
        case_id="cli-split-integrity-probe",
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
        site="site-a",
        source_provenance="synthetic-cli-probe",
        reading_uncertainty=0.0,
        fold_id=fold,
    )


def _integrity_probe_rows(probe: str) -> tuple[FlattenedInscription, ...]:
    if probe == "artifact-overlap":
        return (
            _probe_row(
                "r1",
                artifact_id="A1",
                mould="MF-x",
                mould_status="known",
                fold=0,
                signs=("S001",),
            ),
            _probe_row(
                "r2",
                artifact_id="A1",
                mould="MF-y",
                mould_status="known",
                fold=1,
                signs=("S002",),
            ),
        )
    if probe == "mould-overlap":
        return (
            _probe_row("r1", mould="MF-x", mould_status="known", fold=0, signs=("S001",)),
            _probe_row("r2", mould="MF-x", mould_status="known", fold=1, signs=("S002",)),
        )
    if probe == "exact-overlap":
        return (
            _probe_row("r1", mould="MF-x", mould_status="known", fold=0, signs=("S001", "S002")),
            _probe_row("r2", mould="MF-y", mould_status="known", fold=1, signs=("S001", "S002")),
        )
    if probe == "out-of-range-fold":
        return (
            _probe_row("r1", mould="MF-x", mould_status="known", fold=0, signs=("S001",)),
            _probe_row("r2", mould="MF-y", mould_status="known", fold=9, signs=("S002",)),
        )
    if probe == "mixed-fold":
        return (
            _probe_row("r1", mould="MF-x", mould_status="known", fold=0, signs=("S001",)),
            _probe_row("r2", mould="MF-y", mould_status="known", fold=None, signs=("S002",)),
        )
    if probe == "transitive-valid":
        return (
            _probe_row("r1", artifact_id="A1", mould="MF-1", mould_status="known", signs=("S001",)),
            _probe_row("r2", artifact_id="A1", mould="MF-2", mould_status="known", signs=("S002",)),
            _probe_row("r3", artifact_id="A2", mould="MF-2", mould_status="known", signs=("S003",)),
            _probe_row("r4", artifact_id="A3", mould="MF-3", mould_status="known", signs=("S003",)),
            _probe_row("r5", artifact_id="A4", mould="MF-4", mould_status="known", signs=("S004",)),
        )
    raise ValueError(f"unknown integrity probe: {probe}")


def run_integrity_probe(probe: str) -> None:
    """Run a split/provenance probe without scoring or output artifact creation."""

    rows = _integrity_probe_rows(probe)
    if probe == "transitive-valid":
        assignments = assign_strict_grouped_folds(rows, n_folds=3)
        transitive_ids = ("r1", "r2", "r3", "r4")
        if len({assignments[record_id] for record_id in transitive_ids}) != 1:
            raise LeakageError("transitive source group was split across implicit folds")
        if prepare_source_corpus(rows).group_count != 2:
            raise LeakageError("transitive-valid probe did not produce exactly two source groups")
        return
    try:
        validate_strict_explicit_folds(rows, n_folds=3)
    except LeakageError as exc:
        raise LeakageError(f"integrity probe {probe} detected expected leakage: {exc}") from exc
    raise LeakageError(f"integrity probe {probe} failed to detect the expected leakage")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "audit-calibration":
        if args.integrity_probe:
            try:
                run_integrity_probe(args.integrity_probe)
            except LeakageError as exc:
                print(
                    f"LeakageError: {exc}; scoring aborted before artifact generation",
                    file=sys.stderr,
                )
                return 2
            print("integrity_probe=pass")
            return 0

        try:
            manifest = write_calibration_audit_bundle(args.out, seed=args.seed)
        except LeakageError as exc:
            print(
                f"LeakageError: {exc}; scoring aborted before artifact generation",
                file=sys.stderr,
            )
            return 2
        except OutputDirectoryNotEmptyError as exc:
            print(f"OutputDirectoryNotEmptyError: {exc}", file=sys.stderr)
            return 2
        print(f"audit_card_cases={manifest['case_count']}")
        print(f"bundle_sha256={manifest['bundle_sha256']}")
        print(f"output_dir={args.out}")
        return 0

    if args.command != "audit-synthetic":
        raise AssertionError("unreachable command dispatch")

    if args.leakage_probe:
        try:
            from indus_eval.audit import run_synthetic_audit

            run_synthetic_audit(seed=args.seed, leakage_probe=True)
        except LeakageError as exc:
            print(
                f"LeakageError: {exc}; scoring aborted before artifact generation",
                file=sys.stderr,
            )
            return 2

    try:
        manifest = write_audit_bundle(args.out, seed=args.seed)
    except LeakageError as exc:
        print(
            f"LeakageError: {exc}; scoring aborted before artifact generation",
            file=sys.stderr,
        )
        return 2
    except OutputDirectoryNotEmptyError as exc:
        print(f"OutputDirectoryNotEmptyError: {exc}", file=sys.stderr)
        return 2

    print(f"audit_card_cases={len(synthetic_cases())}")
    print(f"bundle_sha256={manifest['bundle_sha256']}")
    print(f"output_dir={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
