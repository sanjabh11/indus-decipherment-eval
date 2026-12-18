"""Offline CLI for Phase 5D statistical validation and diagnostic receipts."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from .null_power import run_null_suite, run_power_curve
from .search_control import run_matched_capacity_search
from .slot_grammar import evaluate_slot_grammar
from .sparse_entropy import evaluate_sparse_entropy


def _encode(obj: Any) -> str:
    return json.dumps(obj, allow_nan=False, sort_keys=True, ensure_ascii=False) + "\n"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_phase5d_suite(*, out_dir: Path, seed: int = 42) -> tuple[dict[str, Any], str]:
    """Run all four Phase 5D statistical validation modules and emit canonical bundle."""
    null_suite = run_null_suite(trials=200, groups=64, seed=seed, case="decoy")
    power_curve = run_power_curve(
        group_grid=(16, 24, 32, 48, 64, 96),
        noise_grid=(0, 25, 50, 75),
        trials_per_cell=10,
        seed=seed,
    )
    search_control = run_matched_capacity_search(
        budgets=(100, 1000, 10000), groups=64, seed=seed, case="shuffle"
    )
    slot_grammar = evaluate_slot_grammar(n_ref=512, n_eval=64, seed=seed)

    # Representative sparse-regime sample: V=1500, N=1800 (N/V = 1.2 < 2.0 and V > 1024)
    rng = np.random.default_rng(seed)
    sparse_counts = np.zeros(1500, dtype=np.int64)
    draws = rng.zipf(1.4, size=1800) % 1500
    np.add.at(sparse_counts, draws, 1)
    sparse_sample = evaluate_sparse_entropy(sparse_counts, vocab_size=1500)

    card: dict[str, Any] = {
        "scope": "Phase 5D statistical validation (offline synthetic; zero Indus scoring).",
        "seed": seed,
        "null_suite": null_suite,
        "power_curve": power_curve,
        "search_control": search_control,
        "slot_grammar": slot_grammar,
        "sparse_entropy_sample": sparse_sample,
        "passed": bool(
            null_suite["passed"] and search_control["passed"] and slot_grammar["passed"]
        ),
    }

    md_lines = [
        "# Phase 5D Statistical Validation Receipt",
        "",
        card["scope"],
        "",
        "## 1. Monte Carlo Null Suite",
        f"- Trials: `{null_suite['trials']}` | False positives: `{null_suite['false_positives']}`"
        f" | FPR: `{null_suite['fpr']:.4f}` | 95% Clopper-Pearson UB: "
        f"`{null_suite['clopper_pearson_95_ub']:.6f}`",
        "",
        "## 2. Matched-Capacity Swap-Search Control",
        "| Budget `B` | Tuning Inflation | Held-out Effect | Held-out `E` | Online e-BH Thresh | "
        "Verdict |",
        "|---:|---:|---:|---:|---:|---|",
    ]
    for row in search_control["rows"]:
        md_lines.append(
            f"| {row['budget']} | {row['tuning_inflation_bits']:.4f} | "
            f"{row['held_out_effect_bits']:.4f} | {row['held_out_e']:.2f} | "
            f"{row['online_ebh_threshold']:.1f} | {row['status']} |"
        )
    md_lines.extend(
        [
            "",
            "## 3. Slot-Grammar Non-Linguistic Control",
            f"- Mean eval length: `{slot_grammar['mean_eval_length']}` | Effect: "
            f"`{slot_grammar['effect_bits']}` | `E`: `{slot_grammar['e']}` | "
            f"Verdict: `{slot_grammar['status']}`",
            "",
            "## 4. Sparse-Regime Entropy Sample",
            f"- `V={sparse_sample['vocab_size']}`, `N={sparse_sample['sample_size']}` "
            f"(`N/V={sparse_sample['n_per_vocab']}`) | Warnings: "
            f"`{sparse_sample['warning_reasons']}` | Bracket: "
            f"`{sparse_sample['sensitivity_bracket_bits']}` | "
            f"`{sparse_sample['confirmatory_verdict']}`",
        ]
    )

    payload: dict[str, str] = {
        "audit_card.json": _encode(card),
        "audit_card.md": "\n".join(md_lines) + "\n",
    }
    files = {k: _sha256_bytes(v.encode("utf-8")) for k, v in payload.items()}
    bundle = _sha256_bytes("".join(f"{k}\0{files[k]}\n" for k in sorted(files)).encode("utf-8"))
    payload["manifest.json"] = _encode({"bundle_sha256": bundle, "file_sha256": files})

    for rel, content in payload.items():
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    return card, bundle


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="indus-eval-phase5")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("audit-phase5d", help="Run Phase 5D statistical validation suite.")
    p_run.add_argument("--seed", type=int, default=42)
    p_run.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.cmd == "audit-phase5d":
        card, bundle = run_phase5d_suite(out_dir=args.out, seed=args.seed)
        print(
            json.dumps(
                {
                    "bundle_sha256": bundle,
                    "passed": card["passed"],
                    "null_fpr_ub_95": card["null_suite"]["clopper_pearson_95_ub"],
                    "slot_grammar_status": card["slot_grammar"]["status"],
                },
                sort_keys=True,
            )
        )
        return 0 if card["passed"] else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
