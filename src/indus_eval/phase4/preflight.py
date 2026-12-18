"""Mechanical 6-gate rights, anti-NC, and provenance preflight for Phase 4 Tier-2 corpora."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
REG_DIR = ROOT / "registry"
PHASE4_DATA_DIR = ROOT / "data" / "phase4"

EXPECTED_V3_SHA256 = "e1a3692ee44e4461f8d86f6feb82f7e05d8528b4a2e7be5dd7ee368527b8d22e"
REQUIRED_GATES: tuple[str, ...] = (
    "authorization",
    "rights",
    "pinned_source",
    "independent_review",
    "lineage_preflight",
    "sufficient_groups",
)
_NC_RE = re.compile(r"\b(non-?commercial|by-nc)\b", re.IGNORECASE)
_FORBIDDEN_PATH_RE = re.compile(r"(/Users/|/home/|C:\\Users\\)")
_INDUS_IDS = frozenset({"m77", "icit", "ecit", "cisi", "mayig"})


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_noncommercial(text: str) -> bool:
    return bool(_NC_RE.search(text))


def evaluate_corpus_entry(
    entry: dict[str, Any],
    *,
    data_dir: Path,
    license_manifest: dict[str, Any] | None,
    max_file_bytes: int,
) -> dict[str, Any]:
    """Validate a single Phase 4 catalog entry against all 6 gates and anti-NC rules."""
    cid = str(entry.get("corpus_id", "")).strip()
    if not cid:
        raise ValueError("catalog entry missing corpus_id")
    if cid.lower() in _INDUS_IDS:
        raise ValueError(f"Indus corpus {cid!r} is frozen and forbidden in Phase 4 Tier-2")

    spdx = str(entry.get("spdx", "")).strip()
    status = str(entry.get("status", "")).strip()
    gates = entry.get("gates")
    if not isinstance(gates, dict):
        raise ValueError(f"{cid}: missing gates mapping")

    missing_gates = [g for g in REQUIRED_GATES if g not in gates]
    if missing_gates:
        raise ValueError(f"{cid}: missing required gates {missing_gates}")

    if is_noncommercial(spdx):
        if status != "preflight_blocked" or bool(gates.get("rights", False)):
            raise ValueError(
                f"{cid}: NonCommercial license ({spdx}) must fail closed as preflight_blocked"
            )
        return {
            "corpus_id": cid,
            "spdx": spdx,
            "wave": entry.get("wave"),
            "status": "preflight_blocked",
            "reason": "noncommercial_license_forbidden",
            "gates_passed": sum(bool(gates[g]) for g in REQUIRED_GATES),
            "gates_total": len(REQUIRED_GATES),
        }

    if status == "ingested":
        non_group_gates = [g for g in REQUIRED_GATES if g != "sufficient_groups"]
        failed_core = [g for g in non_group_gates if not bool(gates[g])]
        if failed_core:
            raise ValueError(f"{cid}: status=ingested but failed gates: {failed_core}")
        if not bool(gates["sufficient_groups"]) and entry.get("realized_verdict") != "inconclusive":
            raise ValueError(
                f"{cid}: status=ingested with sufficient_groups=false requires "
                "realized_verdict='inconclusive'"
            )
        if not entry.get("pin_ref"):
            raise ValueError(f"{cid}: status=ingested requires non-empty pin_ref")
        cdir = data_dir / cid
        lic_file = cdir / "LICENSE"
        if not lic_file.is_file():
            raise ValueError(f"{cid}: missing segregated LICENSE file at {cdir.name}/LICENSE")
        lic_text = lic_file.read_text(encoding="utf-8", errors="replace")
        if is_noncommercial(lic_text):
            raise ValueError(f"{cid}: NonCommercial language found inside segregated LICENSE")
        if license_manifest is None:
            raise ValueError(f"{cid}: ingested corpus requires data/phase4/LICENSE_MANIFEST.json")
        manifest_by_id = {
            str(c.get("corpus_id")): c for c in license_manifest.get("corpora", [])
        }
        m_entry = manifest_by_id.get(cid)
        if not isinstance(m_entry, dict) or m_entry.get("status") != "ingested":
            raise ValueError(f"{cid}: missing ingested record in data/phase4/LICENSE_MANIFEST.json")
        files_map = m_entry.get("files", {})
        if not isinstance(files_map, dict) or not files_map:
            raise ValueError(f"{cid}: LICENSE_MANIFEST entry has no verified files")
        for fname, finfo in files_map.items():
            fpath = cdir / str(fname)
            if not fpath.is_file():
                raise ValueError(f"{cid}: missing manifest file {fname}")
            raw = fpath.read_bytes()
            if len(raw) > max_file_bytes:
                raise ValueError(
                    f"{cid}: file {fname} ({len(raw)} bytes) exceeds max_vendored_file_mb guard"
                )
            if sha256_bytes(raw) != finfo.get("sha256"):
                raise ValueError(f"{cid}: SHA-256 mismatch on {fname}")

    res = {
        "corpus_id": cid,
        "spdx": spdx,
        "wave": entry.get("wave"),
        "status": status,
        "structural_only": bool(entry.get("structural_only", False)),
        "pin_ref": entry.get("pin_ref"),
        "gates_passed": sum(bool(gates[g]) for g in REQUIRED_GATES),
        "gates_total": len(REQUIRED_GATES),
    }
    if "realized_verdict" in entry:
        res["realized_verdict"] = entry["realized_verdict"]
    if "realized_eval_groups" in entry:
        res["realized_eval_groups"] = entry["realized_eval_groups"]
    return res


def run_phase4_preflight(
    *,
    reg_dir: Path = REG_DIR,
    data_dir: Path = PHASE4_DATA_DIR,
) -> dict[str, Any]:
    """Run mechanical Phase 4 preflight over v3 parent, catalog sidecar, and Tier-2 entries."""
    v3_path = reg_dir / "registry_v3.yaml"
    v3_hash = sha256_bytes(v3_path.read_bytes())
    if v3_hash != EXPECTED_V3_SHA256:
        raise ValueError("registry_v3.yaml mutated")

    cat_path = reg_dir / "phase4_catalog.yaml"
    cat_raw = cat_path.read_text(encoding="utf-8")
    if _FORBIDDEN_PATH_RE.search(cat_raw):
        raise ValueError("local user path found in phase4_catalog.yaml")
    cat_hash = sha256_bytes(cat_raw.encode("utf-8"))
    sidecar = cat_path.with_suffix(".sha256")
    if not sidecar.is_file() or sidecar.read_text(encoding="utf-8") != (
        f"{cat_hash}  phase4_catalog.yaml\n"
    ):
        raise ValueError("phase4_catalog.sha256 sidecar mismatch")

    catalog = yaml.safe_load(cat_raw)
    if not isinstance(catalog, dict):
        raise ValueError("invalid phase4_catalog.yaml root")
    if catalog.get("parent_protocol", {}).get("sha256") != EXPECTED_V3_SHA256:
        raise ValueError("phase4_catalog.yaml parent_protocol sha256 mismatch")

    indus_gate = catalog.get("indus_gate", {})
    if indus_gate.get("status") != "frozen_pre_empirical" or bool(indus_gate.get("ingested")):
        raise ValueError("indus_gate must remain frozen_pre_empirical with ingested=false")

    max_mb = int(catalog.get("max_vendored_file_mb", 20))
    max_bytes = max_mb * 1024 * 1024

    lic_manifest: dict[str, Any] | None = None
    manifest_path = data_dir / "LICENSE_MANIFEST.json"
    if manifest_path.is_file():
        m_raw = manifest_path.read_text(encoding="utf-8")
        if _FORBIDDEN_PATH_RE.search(m_raw):
            raise ValueError("local user path found in data/phase4/LICENSE_MANIFEST.json")
        lic_manifest = json.loads(m_raw)

    entries = catalog.get("tier2_corpora", [])
    if not isinstance(entries, list) or not entries:
        raise ValueError("phase4_catalog.yaml missing tier2_corpora list")

    results = [
        evaluate_corpus_entry(
            entry,
            data_dir=data_dir,
            license_manifest=lic_manifest,
            max_file_bytes=max_bytes,
        )
        for entry in entries
    ]
    blocked = [r["corpus_id"] for r in results if r["status"] == "preflight_blocked"]
    return {
        "preflight": "PASS",
        "hashes": {
            "registry_v3.yaml": v3_hash,
            "phase4_catalog.yaml": cat_hash,
        },
        "osf_stage1_doi": catalog.get("provenance_anchors", {}).get("osf_stage1_doi"),
        "indus_gate": "frozen_pre_empirical",
        "blocked_corpora": blocked,
        "corpora": results,
    }
