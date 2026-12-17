"""Tests for Ratchet 3B empirical calibration, splits, and CLI."""

import json
from hashlib import sha256
from pathlib import Path

from indus_eval.empirical import cli as v3b_cli
from indus_eval.empirical.engine import (
    evaluate_empirical_corpus,
    fit_reference_vocabulary,
    transitive_split,
)
from indus_eval.empirical.parsers import EmpiricalRecord


def test_transitive_split_prevents_doc_and_text_leakage() -> None:
    recs = tuple(
        EmpiricalRecord(
            corpus_id="toy",
            doc_id=f"doc_{i // 2}",
            line_id=f"line_{i}",
            tokens=(f"tok_{i % 7}", f"tok_{(i + 1) % 7}", f"u_{i}"),
        )
        for i in range(40)
    )
    part = transitive_split(recs, seed=42)
    ref_docs = {r.doc_id for r in part.reference}
    tune_docs = {r.doc_id for r in part.tuning}
    eval_docs = {r.doc_id for r in part.evaluation}
    assert not (ref_docs & tune_docs)
    assert not (ref_docs & eval_docs)
    assert not (tune_docs & eval_docs)
    ref_texts = {r.tokens for r in part.reference}
    eval_texts = {r.tokens for r in part.evaluation}
    assert not (ref_texts & eval_texts)


def test_full_vocab_no_top31_collapse() -> None:
    # Build > 40 distinct tokens so top-31 collapse would have created OOVs
    recs = tuple(
        EmpiricalRecord(
            corpus_id="toy",
            doc_id=f"d{i}",
            line_id=f"l{i}",
            tokens=(f"w{i}", f"w{(i + 1) % 45}", f"w{(i + 2) % 45}"),
        )
        for i in range(90)
    )
    part = transitive_split(recs, seed=42)
    vocab = fit_reference_vocabulary(part.reference)
    assert len(vocab) > 31
    res, _ = evaluate_empirical_corpus(part, noise_pct=0, truncate_target=False, seed=42)
    assert res["vocab_size"] == len(vocab)
    assert 0.0 <= res["oov_rate"] <= 1.0


def test_gate_and_audit_empirical_byte_identical(tmp_path: Path) -> None:
    assert v3b_cli.main(["gate"]) == 0
    out1 = tmp_path / "emp1"
    out2 = tmp_path / "emp2"
    assert v3b_cli.main(["audit-empirical", "--seed", "42", "--out", str(out1)]) == 0
    assert v3b_cli.main(["audit-empirical", "--seed", "42", "--out", str(out2)]) == 0
    m1 = json.loads((out1 / "manifest.json").read_text(encoding="utf-8"))
    m2 = json.loads((out2 / "manifest.json").read_text(encoding="utf-8"))
    assert m1["bundle_sha256"] == m2["bundle_sha256"]
    for fname, digest in m1["file_sha256"].items():
        b1 = (out1 / fname).read_bytes()
        b2 = (out2 / fname).read_bytes()
        assert b1 == b2
        assert sha256(b1).hexdigest() == digest

    card = json.loads((out1 / "audit_card.json").read_text(encoding="utf-8"))
    assert card["passed"] is True
    assert card["false_positives"] == 0
    assert card["mutation_receipt"]["breaks_result"] is True
    assert card["empirical"]["ur3_mtaac_manual"]["status"] == "supported"
    assert card["empirical"]["japanese_pud"]["status"] == "unsupported"
    assert card["empirical"]["japanese_pud"]["calibration_role"] == "cross_language_unrelated_decoy"
    assert card["synthetic_controls"]["sparse_boundary"]["status"] == "inconclusive"


def test_audit_empirical_full_grid_and_search_sweep(tmp_path: Path) -> None:
    out = tmp_path / "emp_full"
    assert (
        v3b_cli.main(
            ["audit-empirical", "--seed", "42", "--full-grid", "--search-sweep", "--out", str(out)]
        )
        == 0
    )
    card = json.loads((out / "audit_card.json").read_text(encoding="utf-8"))
    assert card["false_positives"] == 0
    assert card["attacks"]["japanese_pud_decoy"]["false_positives"] == 0
    assert [r["budget"] for r in card["attacks"]["japanese_pud_decoy"]["curve"]] == [10, 100, 1000]
