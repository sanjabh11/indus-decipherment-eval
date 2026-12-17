"""Offline CLI for Phase 4 preflight and future Tier-2 blind calibration."""

from __future__ import annotations

import argparse
import json
from typing import Any

from .preflight import run_phase4_preflight


def _encode(obj: Any) -> str:
    return json.dumps(obj, allow_nan=False, sort_keys=True, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="indus_eval.phase4.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("preflight", help="verify Phase 4 6-gate rights, anti-NC, and catalog hashes")

    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            receipt = run_phase4_preflight()
            print(_encode(receipt))
            return 0
    except (ValueError, OSError) as exc:
        print(f"{type(exc).__name__}: {exc}")
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
