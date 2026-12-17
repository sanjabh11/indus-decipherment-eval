"""Offline synthetic calibration and independent verification commands."""

import argparse
import hashlib
import html
import json
from itertools import product
from pathlib import Path
from typing import Any

from .v3_data import IDENTITY, WRONG_KEY, sample
from .v3_metrics import metrics
from .v3_power import evaluate, joint, select
from .v3_search import attack
from .v3_stats import validation

ROOT = Path(__file__).resolve().parents[2]
REG = ROOT / "registry"


def encode(obj: Any) -> str:
    return json.dumps(obj, allow_nan=False, sort_keys=True, ensure_ascii=False) + "\n"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inputs() -> dict[str, str]:
    paths = [
        *ROOT.glob("src/indus_eval/*.py"),
        *ROOT.glob("tests/*.py"),
        ROOT / "uv.lock",
        ROOT / "pyproject.toml",
        ROOT / ".python-version",
        REG / "registry_v3.yaml",
        ROOT / "docs/REGISTERED_REPORT_STAGE1_V3.md",
    ]
    return {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in paths}


def verify() -> dict[str, str]:
    hashes = {}
    for name in ("registry_v3.yaml", "protocol_manifest_v3.json"):
        path = REG / name
        h = digest(path.read_bytes())
        if path.with_suffix(".sha256").read_text() != f"{h}  {name}\n":
            raise ValueError("sidecar mismatch")
        hashes[name] = h
    if encode(inputs()) != (REG / "protocol_manifest_v3.json").read_text():
        raise ValueError("implementation drift")
    return hashes


def cell(length: int, noise: int, alpha: float = 0.1) -> dict[str, Any]:
    ref, _, x, info = sample(42, 256, length, noise, alpha=alpha)
    return dict(
        length=length,
        noise=noise,
        alpha=alpha,
        provenance=info,
        **evaluate(ref, x, IDENTITY, WRONG_KEY, alpha),
    )


def audit(args: argparse.Namespace) -> dict[str, Any]:
    primary = joint(256, 42)
    if not primary["pass"]:
        raise ValueError("clean power gate failed")
    cases = {}
    attacks = {}
    for name in ("positive", "matched_wrong", "sigil", "heraldic", "shuffle", "decoy"):
        ref, t, x, info = sample(42, 256, 0, 0, "positive" if name == "matched_wrong" else name)
        key, other = (WRONG_KEY, IDENTITY) if name == "matched_wrong" else (IDENTITY, WRONG_KEY)
        result = evaluate(ref, x, key, other)
        result.update(metrics(ref, t, x, key))
        result["provenance"] = info
        if args.diagnostics:
            from .v3_plugins import diagnostics

            result["diagnostics"] = diagnostics(x)
        cases[name] = result
        if args.search_sweep and name in ("sigil", "shuffle"):
            attacks[name] = attack(ref, t, x)
    horizon = [cell(leng, noise) for leng, noise in product(range(9), (0, 25, 50, 75))]
    grid = (
        [cell(*v) for v in product((3, 5, 8), (0, 50, 75), (0.05, 0.1, 0.2))]
        if args.full_grid
        else []
    )
    broken = (
        cases["positive"]["status"] == "supported"
        and cases["matched_wrong"]["status"] == "unsupported"
    )
    fp = sum(c["status"] == "supported" for c in list(cases.values())[1:])
    return {
        "primary": primary,
        "cases": cases,
        "mutation_receipt": {"breaks_result": broken},
        "false_positives": fp,
        "attacks": attacks,
        "horizon": horizon,
        "common_seed_sensitivity_not_variance": grid,
        "passed": broken
        and fp == 0
        and horizon[7]["status"] == "inconclusive"
        and not any(a["false_positives"] for a in attacks.values()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["audit-calibration-v3", "validate-statistics"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=[42], default=42)
    for name in ("full-grid", "search-sweep", "diagnostics"):
        parser.add_argument("--" + name, action="store_true")
    args = parser.parse_args(argv)
    out = args.out
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        return 2
    try:
        hashes = verify()
        if args.command == "validate-statistics":
            card: dict[str, Any] = validation()
            card["power"] = select()
            card["passed"] = card["passed"] and card["power"]["pass"]
        else:
            card = audit(args)
    except (ValueError, OSError) as error:
        print(type(error).__name__, "preflight or calibration failed")
        return 2
    card.update(scope="Synthetic only. No empirical inference.", hashes=hashes, seed=42)
    lines = [
        "# Synthetic calibration v3",
        "",
        card["scope"],
        "",
        f"Passed = {card['passed']}",
        "",
        "| Case | Verdict | Effect in bits/token | 95% BCa | E |",
        "|---|---|---:|---|---:|",
    ]
    evidence: list[str] = []
    for label, c in card.get("cases", {}).items():
        lines.append(f"| {label} | {c['status']} | {c['effect']:.5f} | {c['bca']} | {c['e']} |")
        evidence.extend(encode(dict(case=label, **s)) for s in c.pop("signs"))
    md = "\n".join(lines) + "\n"
    payload = {
        "audit_card.json": encode(card),
        "audit_card.md": md,
        "audit_card.html": '<!doctype html><meta charset="utf-8"><title>Calibration</title><pre>'
        + html.escape(md)
        + "</pre>\n",
    }
    if evidence:
        payload["sign_evidence.jsonl"] = "".join(evidence)
    files = {k: digest(v.encode()) for k, v in payload.items()}
    bundle = digest("".join(f"{k}\0{files[k]}\n" for k in sorted(files)).encode())
    payload["manifest.json"] = encode(dict(bundle_sha256=bundle, file_sha256=files))
    out.mkdir(parents=True, exist_ok=True)
    for k, v in payload.items():
        (out / k).write_text(v, encoding="utf-8")
    print(bundle)
    return 0 if card["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
