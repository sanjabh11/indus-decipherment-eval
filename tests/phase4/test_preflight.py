"""Tests for Phase 4 mechanical 6-gate rights, anti-NC, and size-guard preflight."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from indus_eval.phase4.cli import main as phase4_main
from indus_eval.phase4.preflight import (
    evaluate_corpus_entry,
    run_phase4_preflight,
    sha256_bytes,
)


def _valid_gates(all_true: bool = True) -> dict[str, bool]:
    return {
        "authorization": all_true,
        "rights": all_true,
        "pinned_source": all_true,
        "independent_review": all_true,
        "lineage_preflight": all_true,
        "sufficient_groups": all_true,
    }


def test_live_phase4_preflight_passes_and_blocks_igcyr() -> None:
    receipt = run_phase4_preflight()
    assert receipt["preflight"] == "PASS"
    assert receipt["osf_stage1_doi"] == "10.17605/OSF.IO/ZGH5M"
    assert receipt["indus_gate"] == "frozen_pre_empirical"
    assert "igcyr_v0_3_greek" in receipt["blocked_corpora"]

    by_id = {c["corpus_id"]: c for c in receipt["corpora"]}
    assert by_id["ud_sanskrit_vedic"]["status"] == "ingested"
    assert by_id["ud_sanskrit_vedic"]["gates_passed"] == 6
    assert by_id["ud_akkadian_riao"]["status"] == "ingested"
    assert by_id["ud_akkadian_riao"]["gates_passed"] == 5
    assert by_id["ud_akkadian_riao"]["realized_eval_groups"] == 26
    assert by_id["ud_akkadian_riao"]["realized_verdict"] == "inconclusive"
    assert by_id["list_v1_2_latin"]["status"] == "ingested"
    assert by_id["list_v1_2_latin"]["gates_passed"] == 6
    assert by_id["proto_elamite_cdli"]["structural_only"] is True
    assert by_id["proto_elamite_cdli"]["status"] == "preflight_blocked"
    assert by_id["igcyr_v0_3_greek"]["status"] == "preflight_blocked"


def test_noncommercial_ingested_fails_closed(tmp_path: Path) -> None:
    bad_entry: dict[str, Any] = {
        "corpus_id": "igcyr_v0_3_greek",
        "spdx": "CC-BY-NC-4.0",
        "wave": 1,
        "status": "ingested",
        "pin_ref": "abc123",
        "gates": _valid_gates(True),
    }
    with pytest.raises(ValueError, match="NonCommercial"):
        evaluate_corpus_entry(
            bad_entry,
            data_dir=tmp_path,
            license_manifest=None,
            max_file_bytes=20 * 1024 * 1024,
        )


def test_indus_corpus_forbidden_in_phase4(tmp_path: Path) -> None:
    indus_entry: dict[str, Any] = {
        "corpus_id": "M77",
        "spdx": "CC0-1.0",
        "wave": 1,
        "status": "preflight_cleared_pending_pin",
        "pin_ref": None,
        "gates": _valid_gates(False),
    }
    with pytest.raises(ValueError, match="Indus corpus"):
        evaluate_corpus_entry(
            indus_entry,
            data_dir=tmp_path,
            license_manifest=None,
            max_file_bytes=20 * 1024 * 1024,
        )


def test_ingested_requires_all_six_gates_and_size_guard(tmp_path: Path) -> None:
    cid = "demo_corpus"
    cdir = tmp_path / cid
    cdir.mkdir()
    (cdir / "LICENSE").write_text("CC-BY-SA-4.0\n", encoding="utf-8")
    payload = b"x" * 64
    (cdir / "sample.conllu").write_bytes(payload)
    manifest = {
        "corpora": [
            {
                "corpus_id": cid,
                "status": "ingested",
                "files": {"sample.conllu": {"sha256": sha256_bytes(payload)}},
            }
        ]
    }
    entry: dict[str, Any] = {
        "corpus_id": cid,
        "spdx": "CC-BY-SA-4.0",
        "wave": 1,
        "status": "ingested",
        "pin_ref": "deadbeef",
        "gates": _valid_gates(True),
    }
    res = evaluate_corpus_entry(
        entry,
        data_dir=tmp_path,
        license_manifest=manifest,
        max_file_bytes=1024,
    )
    assert res["status"] == "ingested"
    assert res["gates_passed"] == 6

    with pytest.raises(ValueError, match="max_vendored_file_mb"):
        evaluate_corpus_entry(
            entry,
            data_dir=tmp_path,
            license_manifest=manifest,
            max_file_bytes=32,
        )

    bad_gates = _valid_gates(True)
    bad_gates["pinned_source"] = False
    entry["gates"] = bad_gates
    with pytest.raises(ValueError, match="pinned_source"):
        evaluate_corpus_entry(
            entry,
            data_dir=tmp_path,
            license_manifest=manifest,
            max_file_bytes=1024,
        )

    low_group_gates = _valid_gates(True)
    low_group_gates["sufficient_groups"] = False
    entry["gates"] = low_group_gates
    with pytest.raises(ValueError, match="realized_verdict='inconclusive'"):
        evaluate_corpus_entry(
            entry,
            data_dir=tmp_path,
            license_manifest=manifest,
            max_file_bytes=1024,
        )

    entry["realized_verdict"] = "inconclusive"
    entry["realized_eval_groups"] = 26
    reconciled = evaluate_corpus_entry(
        entry,
        data_dir=tmp_path,
        license_manifest=manifest,
        max_file_bytes=1024,
    )
    assert reconciled["gates_passed"] == 5
    assert reconciled["realized_verdict"] == "inconclusive"


def test_phase4_cli_preflight_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    code = phase4_main(["preflight"])
    assert code == 0
    out = capsys.readouterr().out
    assert "/Users/" not in out
    parsed = json.loads(out)
    assert parsed["preflight"] == "PASS"
    assert "igcyr_v0_3_greek" in parsed["blocked_corpora"]
