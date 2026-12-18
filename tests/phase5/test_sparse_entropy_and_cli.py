"""Tests for Phase 5D sparse-regime entropy diagnostics and CLI receipt bundle."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from indus_eval.phase5.cli import main as phase5_main
from indus_eval.phase5.sparse_entropy import (
    chao_shen_entropy,
    evaluate_sparse_entropy,
    miller_madow_entropy,
)


def test_sparse_entropy_warnings_and_brackets() -> None:
    counts = np.array([10, 5, 3, 2, 1, 1, 0, 0], dtype=np.int64)
    res_warn = evaluate_sparse_entropy(counts, vocab_size=1500, sample_size=22)
    assert res_warn["confirmatory_verdict"] == "not_applicable_structural_only"
    assert res_warn["sparsity_warning"] is True
    assert set(res_warn["warning_reasons"]) == {"vocab_gt_1024", "n_per_vocab_lt_2"}
    assert res_warn["chao_shen_bits"] is not None
    assert res_warn["miller_madow_bits"] is not None
    assert res_warn["nsb_bits"] is not None
    lo, hi = res_warn["sensitivity_bracket_bits"]
    assert lo <= hi

    dense_counts = np.array([50, 40, 30, 20, 10], dtype=np.int64)
    res_ok = evaluate_sparse_entropy(dense_counts, vocab_size=5)
    assert res_ok["sparsity_warning"] is False
    assert res_ok["warning_reasons"] == []

    assert chao_shen_entropy(np.zeros(4, dtype=np.int64)) is None
    assert miller_madow_entropy(np.zeros(4, dtype=np.int64)) is None
    with pytest.raises(ValueError):
        evaluate_sparse_entropy(dense_counts, vocab_size=0)


def test_phase5_cli_audit_phase5d_isolated(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_dir = tmp_path / "phase5d"
    code = phase5_main(["audit-phase5d", "--seed", "42", "--out", str(out_dir)])
    assert code == 0
    stdout = json.loads(capsys.readouterr().out)
    assert stdout["passed"] is True
    assert len(stdout["bundle_sha256"]) == 64
    assert (out_dir / "audit_card.json").is_file()
    assert (out_dir / "audit_card.md").is_file()
    assert (out_dir / "manifest.json").is_file()
