"""Isolated Phase 4 blind-calibration runner reusing frozen v3 decision rules."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..empirical.engine import (
    evaluate_empirical_corpus,
    fit_reference_vocabulary,
    run_empirical_search_overfit,
    transitive_split,
)
from ..empirical.standards import build_ladder_tables
from .parsers import load_phase4_corpus
from .preflight import PHASE4_DATA_DIR, REG_DIR, run_phase4_preflight, sha256_bytes


def _encode(obj: Any) -> str:
    return json.dumps(obj, allow_nan=False, sort_keys=True, ensure_ascii=False) + "\n"


def run_phase4_wave1(
    *,
    out_dir: Path,
    seed: int = 42,
    full_grid: bool = False,
    search_sweep: bool = False,
    reg_dir: Path = REG_DIR,
    data_dir: Path = PHASE4_DATA_DIR,
) -> tuple[dict[str, Any], str]:
    """Execute blind confirmatory Wave 1 calibration under frozen v3 thresholds."""
    preflight = run_phase4_preflight(reg_dir=reg_dir, data_dir=data_dir)
    manifest_path = data_dir / "LICENSE_MANIFEST.json"
    if not manifest_path.is_file():
        raise FileNotFoundError("missing data/phase4/LICENSE_MANIFEST.json")
    lic_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    ingested_ids = [
        str(c["corpus_id"])
        for c in lic_manifest.get("corpora", [])
        if c.get("status") == "ingested"
    ]
    if not ingested_ids:
        raise ValueError("no ingested corpora in data/phase4/LICENSE_MANIFEST.json")

    partitions = {
        cid: transitive_split(load_phase4_corpus(cid, data_dir), seed=seed)
        for cid in ingested_ids
    }
    noise_levels = (0, 25, 50, 75) if full_grid else (0, 50, 75)
    empirical_results: dict[str, Any] = {}
    horizon_rows: list[dict[str, Any]] = []
    sign_evidence: list[dict[str, Any]] = []
    attacks: dict[str, Any] = {}

    for cid in ingested_ids:
        part = partitions[cid]
        res0, signs0 = evaluate_empirical_corpus(
            part,
            noise_pct=0,
            truncate_target=True,
            seed=seed,
        )
        empirical_results[cid] = res0
        sign_evidence.extend(signs0)
        for noise in noise_levels:
            h_res, _ = evaluate_empirical_corpus(
                part,
                noise_pct=noise,
                truncate_target=True,
                seed=seed,
            )
            horizon_rows.append({"corpus_id": cid, "noise_pct": noise, **h_res})
        if search_sweep:
            vocab = fit_reference_vocabulary(part.reference)
            attacks[cid] = run_empirical_search_overfit(part, vocab, seed=seed)

    card: dict[str, Any] = {
        "scope": (
            "Phase 4 blind Tier-2 calibration (Wave 1 + Wave 2; "
            "frozen v3 rules; zero Indus scoring)."
        ),
        "seed": seed,
        "preflight": preflight,
        "empirical": empirical_results,
        "horizon": horizon_rows,
        "attacks": attacks,
        "passed": all(
            r["status"] in {"supported", "inconclusive"} for r in empirical_results.values()
        ),
    }
    csv_text, tex_text = build_ladder_tables({"empirical": empirical_results})
    md_lines = [
        "# Phase 4 Blind Tier-2 Calibration (Wave 1 + Wave 2)",
        "",
        card["scope"],
        "",
        "| Corpus | Verdict | Eval Groups | Effect (bits/tok) | 95% BCa | Order Adv | E-value |",
        "|---|---|---:|---:|---|---:|---:|",
    ]
    for cid, res in empirical_results.items():
        eff = f"{res['effect']:.4f}" if res.get("effect") is not None else "NA"
        ord_s = f"{res['order_advantage']:.4f}" if res.get("order_advantage") is not None else "NA"
        n_grp = res.get("groups", 0)
        bca = res.get("bca")
        bca_s = (
            f"[{bca[0]:.4f}, {bca[1]:.4f}]"
            if bca is not None
            else str(res.get("bca_reason") or "NA")
        )
        e_val = res.get("e")
        e_s = f"{e_val:.2f}" if e_val is not None else "NA"
        md_lines.append(
            f"| {cid} | {res['status']} | {n_grp} | {eff} | {bca_s} | {ord_s} | {e_s} |"
        )

    payload: dict[str, str] = {
        "audit_card.json": _encode(card),
        "audit_card.md": "\n".join(md_lines) + "\n",
        "sign_evidence.jsonl": "".join(_encode(row) for row in sign_evidence),
        "tables/phase4_wave1_ladder.csv": csv_text,
        "tables/phase4_wave1_ladder.tex": tex_text,
    }
    files = {k: sha256_bytes(v.encode("utf-8")) for k, v in payload.items()}
    bundle = sha256_bytes("".join(f"{k}\0{files[k]}\n" for k in sorted(files)).encode("utf-8"))
    payload["manifest.json"] = _encode({"bundle_sha256": bundle, "file_sha256": files})

    for rel, content in payload.items():
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    return card, bundle
