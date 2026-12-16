"""Command-line interface for the isolated synthetic milestone."""

import argparse
import sys
from pathlib import Path

from indus_eval.audit import run_synthetic_audit, write_audit_bundle
from indus_eval.cv import LeakageError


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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command != "audit-synthetic":
        raise AssertionError("unreachable command dispatch")

    if args.leakage_probe:
        try:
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

    print("audit_card_cases=4")
    print(f"bundle_sha256={manifest['bundle_sha256']}")
    print(f"output_dir={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
