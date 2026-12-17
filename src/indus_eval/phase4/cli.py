"""Offline CLI for Phase 4 preflight and Tier-2 blind calibration."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .preflight import run_phase4_preflight


def _encode(obj: Any) -> str:
    return json.dumps(obj, allow_nan=False, sort_keys=True, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="indus_eval.phase4.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("preflight", help="verify Phase 4 6-gate rights, anti-NC, and catalog hashes")
    w1 = sub.add_parser("audit-phase4", help="run blind Phase 4 Wave 1 Tier-2 calibration")
    w1.add_argument("--out", type=Path, required=True)
    w1.add_argument("--seed", type=int, choices=[42], default=42)
    w1.add_argument("--full-grid", action="store_true")
    w1.add_argument("--search-sweep", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            receipt = run_phase4_preflight()
            print(_encode(receipt))
            return 0
        if args.command == "audit-phase4":
            out: Path = args.out
            if out.exists() and (not out.is_dir() or any(out.iterdir())):
                return 2
            from .runner import run_phase4_wave1

            card, bundle = run_phase4_wave1(
                out_dir=out,
                seed=args.seed,
                full_grid=args.full_grid,
                search_sweep=args.search_sweep,
            )
            print(bundle)
            return 0 if card["passed"] else 1
    except (ValueError, OSError) as exc:
        print(f"{type(exc).__name__}: {exc}")
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
