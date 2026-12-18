"""Append-only cross-claim weighted online e-BH ledger with family scoping and replay."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from ..v3_stats import online

_LOCKED_ALPHA = 0.05


def _singleton_threshold(position_t: int, alpha: float = _LOCKED_ALPHA) -> float:
    return (1.0 / alpha) * position_t * (position_t + 1)


def read_ledger(ledger_path: Path) -> list[dict[str, Any]]:
    """Read all append-only JSONL input events from a persistent e-BH ledger."""
    if not ledger_path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line_no, raw in enumerate(ledger_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        parsed = json.loads(line)
        if not isinstance(parsed, dict) or "claim_id" not in parsed or "e_value" not in parsed:
            raise ValueError(f"malformed ledger record at line {line_no}")
        rows.append(parsed)
    return rows


def append_claim(
    ledger_path: Path,
    *,
    claim_id: str,
    claim_family: str,
    e_value: float,
    alpha: float = _LOCKED_ALPHA,
) -> dict[str, Any]:
    """Append one immutable claim event to the ledger and return its current replay state."""
    cid = claim_id.strip()
    fam = claim_family.strip()
    if not cid or not fam:
        raise ValueError("claim_id and claim_family must be non-empty")
    if not math.isclose(alpha, _LOCKED_ALPHA, rel_tol=0.0, abs_tol=1e-12):
        raise ValueError("alpha is locked to 0.05 to match frozen v3_stats.online")
    if not math.isfinite(e_value) or e_value < 0.0:
        raise ValueError("e_value must be finite and nonnegative")

    existing = read_ledger(ledger_path)
    family_rows = [r for r in existing if str(r["claim_family"]) == fam]
    if any(str(r["claim_id"]) == cid for r in family_rows):
        raise ValueError(f"duplicate claim_id {cid!r} in claim_family {fam!r}")

    position_t = len(family_rows) + 1
    singleton_thresh = _singleton_threshold(position_t, alpha=alpha)
    event: dict[str, Any] = {
        "claim_id": cid,
        "claim_family": fam,
        "position_t": position_t,
        "e_value": float(e_value),
        "singleton_threshold": float(singleton_thresh),
        "alpha": float(alpha),
    }
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, sort_keys=True) + "\n")

    replayed_family = replay_ledger(ledger_path, claim_family=fam, alpha=alpha)
    return replayed_family[-1]


def replay_ledger(
    ledger_path: Path,
    *,
    claim_family: str | None = None,
    alpha: float = _LOCKED_ALPHA,
) -> list[dict[str, Any]]:
    """Replay weighted online e-BH per claim family (including retroactive eligibility)."""
    if not math.isclose(alpha, _LOCKED_ALPHA, rel_tol=0.0, abs_tol=1e-12):
        raise ValueError("alpha is locked to 0.05 to match frozen v3_stats.online")

    raw_rows = read_ledger(ledger_path)
    families: dict[str, list[dict[str, Any]]] = {}
    for row in raw_rows:
        fam = str(row["claim_family"])
        if claim_family is not None and fam != claim_family:
            continue
        families.setdefault(fam, []).append(row)

    # Evaluate each family independently so unrelated claim families never cross-contaminate.
    evaluated_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for fam, fam_rows in families.items():
        seen_ids: set[str] = set()
        e_seq: list[float] = []
        for idx, row in enumerate(fam_rows, start=1):
            cid = str(row["claim_id"])
            if cid in seen_ids:
                raise ValueError(f"corrupt ledger: duplicate claim_id {cid!r} in {fam!r}")
            seen_ids.add(cid)
            if int(row.get("position_t", idx)) != idx:
                raise ValueError(
                    f"corrupt ledger: non-monotonic position_t for {cid!r} in {fam!r}"
                )
            e_seq.append(float(row["e_value"]))

        rejected = online(e_seq)
        k_rej = len(rejected)
        denom = max(k_rej, 1)
        for idx, row in enumerate(fam_rows):
            pos = idx + 1
            singleton_thresh = _singleton_threshold(pos, alpha=alpha)
            effective_thresh = singleton_thresh / denom
            decision = "rejected" if idx in rejected else "retained"
            evaluated_by_key[(fam, str(row["claim_id"]))] = {
                "claim_id": str(row["claim_id"]),
                "claim_family": fam,
                "position_t": pos,
                "e_value": float(row["e_value"]),
                "singleton_threshold": float(singleton_thresh),
                "effective_threshold": float(effective_thresh),
                "threshold": float(singleton_thresh),
                "family_rejections_k": k_rej,
                "decision": decision,
                "alpha": float(alpha),
            }

    replayed: list[dict[str, Any]] = []
    for row in raw_rows:
        fam = str(row["claim_family"])
        if claim_family is not None and fam != claim_family:
            continue
        replayed.append(evaluated_by_key[(fam, str(row["claim_id"]))])
    return replayed


def run_ebh_sequence_test(ledger_path: Path) -> dict[str, Any]:
    """Run deterministic weighted online e-BH test including retroactive eligibility."""
    if ledger_path.exists():
        ledger_path.unlink()
    # claim_2 (e=50) is retained at t=2 (60 required for k=2: 50/6 = 8.33 < 20/2 = 10)
    # and becomes retroactively rejected once claim_3 (e=250) raises k to 3 (50/6 >= 20/3 = 6.67).
    claims = [
        ("claim_1", "confirmatory", 45.0),
        ("claim_2", "confirmatory", 50.0),
        ("claim_3", "confirmatory", 250.0),
    ]
    at_append = [
        append_claim(ledger_path, claim_id=cid, claim_family=fam, e_value=ev)
        for cid, fam, ev in claims
    ]
    replayed_1 = replay_ledger(ledger_path, claim_family="confirmatory")
    replayed_2 = replay_ledger(ledger_path, claim_family="confirmatory")

    thresholds = [r["singleton_threshold"] for r in replayed_1]
    decisions = [r["decision"] for r in replayed_1]
    retroactive_ok = (
        at_append[1]["decision"] == "retained"
        and replayed_1[1]["decision"] == "rejected"
    )
    replay_exact_match = replayed_1 == replayed_2
    passed = (
        replay_exact_match
        and retroactive_ok
        and thresholds == [40.0, 120.0, 240.0]
        and decisions == ["rejected", "rejected", "rejected"]
    )
    return {
        "rows": replayed_1,
        "thresholds": thresholds,
        "decisions": decisions,
        "replay_exact_match": replay_exact_match,
        "retroactive_eligibility_verified": retroactive_ok,
        "passed": passed,
    }
