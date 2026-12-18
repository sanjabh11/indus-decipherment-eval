"""Offline CLI for Phase 5D statistical validation and Phase 5E governance receipts."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from .ablation import run_ablation_benchmark
from .ebh_ledger import run_ebh_sequence_test
from .leakage_audit import run_post_transformation_leakage_audit
from .null_power import run_null_suite, run_power_curve
from .search_control import run_matched_capacity_search, run_symmetric_search_control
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


def run_phase5e_suite(*, out_dir: Path, seed: int = 42) -> tuple[dict[str, Any], str]:
    """Run Phase 5E validation: N=300 null suite, ablation, e-BH ledger, and leakage audit."""
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise ValueError("Phase 5E output directory must be new or empty")
    out_dir.mkdir(parents=True, exist_ok=True)
    null_suite = run_null_suite(trials=300, groups=64, seed=seed, case="decoy")
    symmetric = run_symmetric_search_control(seed=seed)
    ablation = run_ablation_benchmark(seed=seed)
    ledger_path = out_dir / "ebh_ledger.jsonl"
    ebh_seq = run_ebh_sequence_test(ledger_path)
    leakage = run_post_transformation_leakage_audit(seed=seed)

    card: dict[str, Any] = {
        "scope": (
            "Phase 5E validation (N=300 same-family decoy null, exploratory ablation, "
            "family-scoped persistent online e-BH ledger, post-transform leakage audit)."
        ),
        "seed": seed,
        "null_suite": null_suite,
        "symmetric_search": symmetric,
        "ablation": ablation,
        "ebh_sequence": ebh_seq,
        "leakage_audit": leakage,
        "passed": bool(
            null_suite["passed"]
            and symmetric["passed"]
            and ablation["passed"]
            and ebh_seq["passed"]
            and leakage["passed"]
        ),
    }

    md_lines = [
        "# Phase 5E Statistical & Governance Validation Receipt",
        "",
        card["scope"],
        "",
        "## 1. Monte Carlo Null Suite (`N = 300`, Same Seeded Decoy Family)",
        f"- Trials: `{null_suite['trials']}` | False positives: `{null_suite['false_positives']}`"
        f" | FPR: `{null_suite['fpr']:.4f}` | 95% Clopper-Pearson UB: "
        f"`{null_suite['clopper_pearson_95_ub']:.6f}` (not an independent replication)",
        "",
        "## 2. Exploratory Ablation: Full Harness vs. Plain Grouped Holdout",
        ablation["scope"],
        f"- Seeds `{ablation['seeds'][0]}` through `{ablation['seeds'][-1]}`; "
        f"`{ablation['n_false_key_pairs']}` false-key and `{ablation['n_true_key_pairs']}` "
        "true-key pairs. Each pair uses the same selected keys and held-out groups.",
        f"- Searched null budget per key: `{ablation['searched_null_budget_per_side']}` "
        "distinct tuning proposals in addition to the initial key; other pairs use fixed keys.",
        "",
        "| Method | False support | Explicit rejection | Abstention | True-key power |",
        "|---|---:|---:|---:|---:|",
    ]
    for method, summary in ablation["methods"].items():
        false = summary["false_key_counts"]
        true = summary["true_key_counts"]
        md_lines.append(
            f"| {method} | {false['supported']} ({summary['false_support_rate']:.1%}) | "
            f"{false['unsupported']} ({summary['explicit_rejection_rate']:.1%}) | "
            f"{false['inconclusive']} ({summary['abstention_rate']:.1%}) | "
            f"{true['supported']} ({summary['true_key_power']:.1%}) |"
        )
    md_lines.extend(
        [
            "",
            "Paired verdicts, transitions, and proposal and winning-key hashes are in the JSON.",
            "",
            "## 3. Symmetric Tuning-Only Swap Search",
            "Both keys receive the same unique swap perturbations, with selection on tuning only.",
            "| Budget | Candidate unique | Comparator unique | Held-out groups | Held-out E | "
            "Verdict |",
            "|---:|---:|---:|---:|---:|---|",
        ]
    )
    for row in symmetric["rows"]:
        md_lines.append(
            f"| {row['budget']} | {row['candidate_unique_proposals']} | "
            f"{row['comparator_unique_proposals']} | {row['held_out_groups']} | "
            f"{row['held_out_e']:.6g} | {row['status']} |"
        )
    md_lines.extend(
        [
            "",
            "## 4. Persistent Cross-Claim Weighted Online e-BH Sequence",
            "| `t` | Family | Claim ID | `e_value` | Singleton Thresh | Effective Thresh | "
            "Decision |",
            "|---:|---|---|---:|---:|---:|---|",
        ]
    )
    for row in ebh_seq["rows"]:
        md_lines.append(
            f"| {row['position_t']} | {row['claim_family']} | {row['claim_id']} | "
            f"{row['e_value']} | {row['singleton_threshold']} | "
            f"{row['effective_threshold']} | {row['decision']} |"
        )
    md_lines.extend(
        [
            "",
            f"- Deterministic replay exact match: `{ebh_seq['replay_exact_match']}` | "
            f"Retroactive eligibility verified: `{ebh_seq['retroactive_eligibility_verified']}`",
            "",
            "## 5. Post-Transformation Leakage Audit",
            f"- Collapsed-mapping canary detected: `{leakage['canary']['leakage_detected']}` "
            f"(pre `{leakage['canary']['pre_transform_overlaps']}` -> post "
            f"`{leakage['canary']['post_transform_overlaps']}`)",
        ]
    )
    for trow in leakage["tier2"]:
        md_lines.append(
            f"- `{trow['corpus_id']}`: eval_groups=`{trow['eval_groups']}`, "
            f"post_lowercase_overlaps=`{trow['post_lowercase_overlaps']}`, "
            "post_truncation_reference_overlaps="
            f"`{trow['post_truncation_encoded_reference_overlaps']}`, "
            "post_truncation_tuning_overlaps="
            f"`{trow['post_truncation_encoded_tuning_overlaps']}`, "
            f"post_filter_eval_groups=`{trow['post_filter_eval_groups']}`, "
            f"post_filter_overlaps=`{trow['post_filter_overlaps']}`"
        )
        if "filtered_rescore" in trow:
            score = trow["filtered_rescore"]
            md_lines.append(
                f"  - Rescored the filtered {score['groups']} groups: {score['status']}; "
                f"effect {score['effect']:.6g}, order advantage {score['order_advantage']:.6g}, "
                f"E={score['e']}, BCa={score['bca']}. Same-split oracle diagnostic only."
            )

    ledger_content = ledger_path.read_text(encoding="utf-8")
    payload: dict[str, str] = {
        "audit_card.json": _encode(card),
        "audit_card.md": "\n".join(md_lines) + "\n",
        "ebh_ledger.jsonl": ledger_content,
    }
    files = {k: _sha256_bytes(v.encode("utf-8")) for k, v in payload.items()}
    bundle = _sha256_bytes("".join(f"{k}\0{files[k]}\n" for k in sorted(files)).encode("utf-8"))
    payload["manifest.json"] = _encode({"bundle_sha256": bundle, "file_sha256": files})

    for rel, content in payload.items():
        if rel == "ebh_ledger.jsonl":
            continue
        dest = out_dir / rel
        dest.write_text(content, encoding="utf-8")
    return card, bundle


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="indus-eval-phase5")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("audit-phase5d", help="Run Phase 5D statistical validation suite.")
    p_run.add_argument("--seed", type=int, default=42)
    p_run.add_argument("--out", type=Path, required=True)

    p_run_e = sub.add_parser("audit-phase5e", help="Run Phase 5E validation suite.")
    p_run_e.add_argument("--seed", type=int, default=42)
    p_run_e.add_argument("--out", type=Path, required=True)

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
    if args.cmd == "audit-phase5e":
        card, bundle = run_phase5e_suite(out_dir=args.out, seed=args.seed)
        full = card["ablation"]["methods"]["full"]
        print(
            json.dumps(
                {
                    "bundle_sha256": bundle,
                    "passed": card["passed"],
                    "null_fpr_ub_95": card["null_suite"]["clopper_pearson_95_ub"],
                    "ebh_thresholds": card["ebh_sequence"]["thresholds"],
                    "full_false_support_rate": full["false_support_rate"],
                    "full_explicit_rejection_rate": full["explicit_rejection_rate"],
                    "full_abstention_rate": full["abstention_rate"],
                    "latin_filtered_rescore_verified": (
                        card["leakage_audit"]["latin_rescore_verified"]
                    ),
                },
                sort_keys=True,
            )
        )
        return 0 if card["passed"] else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
