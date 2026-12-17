"""Offline CLI for Ratchet 3B multi-database empirical calibration and hygiene gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .engine import (
    evaluate_empirical_corpus,
    fit_reference_vocabulary,
    run_empirical_search_overfit,
    run_synthetic_controls,
    transitive_split,
)
from .html import render_audit_html
from .parsers import load_empirical_corpus
from .standards import (
    build_croissant_dataset,
    build_croissant_tasks,
    build_epidoc_sample,
    build_ladder_tables,
)

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data" / "empirical"
REG_DIR = ROOT / "registry"
_FORBIDDEN_PATH_RE = re.compile(r"/Users/sanjayb\b")
_NC_RE = re.compile(r"\b(non-?commercial|by-nc)\b", re.IGNORECASE)


def encode(obj: Any) -> str:
    return json.dumps(obj, allow_nan=False, sort_keys=True, ensure_ascii=False) + "\n"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_empirical_gate() -> dict[str, str]:
    """Verify frozen v3 registry, empirical_v3b sidecar, LICENSE_MANIFEST, and zero-NC."""
    v3_reg = REG_DIR / "registry_v3.yaml"
    v3_hash = digest(v3_reg.read_bytes())
    expected_v3 = "e1a3692ee44e4461f8d86f6feb82f7e05d8528b4a2e7be5dd7ee368527b8d22e"
    if v3_hash != expected_v3:
        raise ValueError("registry_v3.yaml mutated")

    emp_reg = REG_DIR / "empirical_v3b.yaml"
    emp_hash = digest(emp_reg.read_bytes())
    if emp_reg.with_suffix(".sha256").read_text() != f"{emp_hash}  empirical_v3b.yaml\n":
        raise ValueError("empirical_v3b.sha256 sidecar mismatch")

    lic_path = DATA_DIR / "LICENSE_MANIFEST.json"
    lic_raw = lic_path.read_text(encoding="utf-8")
    if _FORBIDDEN_PATH_RE.search(lic_raw):
        raise ValueError("absolute user path found in LICENSE_MANIFEST.json")
    lic = json.loads(lic_raw)
    for corpus in lic.get("corpora", []):
        if _NC_RE.search(str(corpus.get("spdx", ""))):
            raise ValueError(f"NC license in LICENSE_MANIFEST: {corpus['corpus_id']}")
        if corpus.get("status") == "ingested":
            cdir = DATA_DIR / corpus["corpus_id"]
            if not (cdir / "LICENSE").is_file():
                raise ValueError(f"missing segregated LICENSE in {cdir}")
            for fname, finfo in corpus.get("files", {}).items():
                fpath = cdir / fname
                if not fpath.is_file() or digest(fpath.read_bytes()) != finfo["sha256"]:
                    raise ValueError(f"file checksum mismatch: {fpath}")
    return {
        "registry_v3.yaml": v3_hash,
        "empirical_v3b.yaml": emp_hash,
        "LICENSE_MANIFEST.json": digest(lic_raw.encode("utf-8")),
    }


def run_audit_empirical(args: argparse.Namespace) -> dict[str, Any]:
    lic_manifest = json.loads((DATA_DIR / "LICENSE_MANIFEST.json").read_text(encoding="utf-8"))
    ingested_ids = [
        c["corpus_id"] for c in lic_manifest.get("corpora", []) if c.get("status") == "ingested"
    ]
    partitions = {}
    for cid in ingested_ids:
        recs = load_empirical_corpus(cid, DATA_DIR)
        partitions[cid] = transitive_split(recs, seed=args.seed)

    empirical_results: dict[str, Any] = {}
    horizon_rows: list[dict[str, Any]] = []
    sign_evidence: list[dict[str, Any]] = []
    noise_levels = (0, 25, 50, 75) if args.full_grid else (0, 50, 75)

    ur3_ref = partitions["ur3_mtaac_manual"].reference
    for cid in ingested_ids:
        part = partitions[cid]
        is_decoy = cid == "japanese_pud"
        res0, signs0 = evaluate_empirical_corpus(
            part,
            noise_pct=0,
            truncate_target=True,
            seed=args.seed,
            override_reference=ur3_ref if is_decoy else None,
            cross_language_decoy=is_decoy,
        )
        empirical_results[cid] = res0
        sign_evidence.extend(signs0)
        if not is_decoy:
            for noise in noise_levels:
                h_res, _ = evaluate_empirical_corpus(
                    part, noise_pct=noise, truncate_target=True, seed=args.seed
                )
                horizon_rows.append({"corpus_id": cid, "noise_pct": noise, **h_res})

    synth_controls, breaks_result = run_synthetic_controls(seed=args.seed)
    attacks: dict[str, Any] = {}
    if args.search_sweep:
        ur3_vocab = fit_reference_vocabulary(ur3_ref)
        attacks["japanese_pud_decoy"] = run_empirical_search_overfit(
            partitions["japanese_pud"], ur3_vocab, seed=args.seed, cross_language_decoy=True
        )

    decoy_fp = int(empirical_results.get("japanese_pud", {}).get("status") == "supported")
    synth_fp = sum(
        synth_controls[k]["status"] == "supported"
        for k in ("matched_wrong", "sigil", "heraldic", "shuffle", "decoy")
    )
    attack_fp = sum(a["false_positives"] for a in attacks.values())
    total_fp = decoy_fp + synth_fp + attack_fp
    passed = (
        breaks_result
        and total_fp == 0
        and synth_controls["sparse_boundary"]["status"] == "inconclusive"
    )
    sample_rec = partitions["ur3_mtaac_manual"].evaluation[0]
    return {
        "scope": "Empirical oracle calibration + cross-language decoy. Zero Indus scoring.",
        "seed": args.seed,
        "empirical": empirical_results,
        "horizon": horizon_rows,
        "synthetic_controls": synth_controls,
        "attacks": attacks,
        "mutation_receipt": {"breaks_result": breaks_result},
        "false_positives": total_fp,
        "passed": passed,
        "_sign_evidence": sign_evidence,
        "_license_manifest": lic_manifest,
        "_epidoc_sample": (sample_rec.doc_id, sample_rec.tokens),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="indus_eval.v3b_cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("gate", help="verify frozen manifests, licenses, and repo hygiene")
    emp = sub.add_parser("audit-empirical", help="run blind empirical calibration")
    emp.add_argument("--out", type=Path, required=True)
    emp.add_argument("--seed", type=int, choices=[42], default=42)
    emp.add_argument("--full-grid", action="store_true")
    emp.add_argument("--search-sweep", action="store_true")

    args = parser.parse_args(argv)
    try:
        hashes = verify_empirical_gate()
        if args.command == "gate":
            print(encode({"gate": "PASS", "hashes": hashes}).strip())
            return 0
        out: Path = args.out
        if out.exists() and (not out.is_dir() or any(out.iterdir())):
            return 2
        card = run_audit_empirical(args)
    except (ValueError, OSError) as exc:
        print(f"{type(exc).__name__}: {exc}")
        return 2

    sign_evidence = card.pop("_sign_evidence")
    lic_manifest = card.pop("_license_manifest")
    ep_doc, ep_toks = card.pop("_epidoc_sample")
    card["hashes"] = hashes

    md_lines = [
        "# Ratchet 3B Empirical Calibration",
        "",
        card["scope"],
        "",
        f"Passed = {card['passed']} | False positives = {card['false_positives']}",
        "",
        "| Corpus / Case | Verdict | Effect (bits/tok) | 95% BCa | Order Adv |",
        "|---|---|---:|---|---:|",
    ]
    for name, res in card["empirical"].items():
        eff = f"{res['effect']:.4f}" if res["effect"] is not None else "NA"
        ord_s = f"{res['order_advantage']:.4f}" if res["order_advantage"] is not None else "NA"
        md_lines.append(f"| {name} | {res['status']} | {eff} | {res['bca']} | {ord_s} |")
    md_text = "\n".join(md_lines) + "\n"

    csv_text, tex_text = build_ladder_tables(card)
    html_text = render_audit_html(card, lic_manifest, sign_evidence)
    jsonl_text = "".join(encode(row) for row in sign_evidence)
    epidoc_text = build_epidoc_sample(ep_doc, ep_toks)
    tasks_text = build_croissant_tasks(card)

    payload: dict[str, str] = {
        "audit_card.json": encode(card),
        "audit_card.md": md_text,
        "audit_card.html": html_text,
        "sign_evidence.jsonl": jsonl_text,
        "croissant_tasks.json": tasks_text,
        "epidoc_sample.xml": epidoc_text,
        "tables/empirical_ladder.csv": csv_text,
        "tables/empirical_ladder.tex": tex_text,
    }
    pre_bundle = digest(
        "".join(f"{k}\0{digest(v.encode('utf-8'))}\n" for k, v in sorted(payload.items())).encode()
    )
    payload["croissant_dataset.json"] = build_croissant_dataset(lic_manifest, pre_bundle)

    files = {k: digest(v.encode("utf-8")) for k, v in payload.items()}
    bundle = digest("".join(f"{k}\0{files[k]}\n" for k in sorted(files)).encode("utf-8"))
    payload["manifest.json"] = encode({"bundle_sha256": bundle, "file_sha256": files})

    for rel, content in payload.items():
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    print(bundle)
    return 0 if card["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
