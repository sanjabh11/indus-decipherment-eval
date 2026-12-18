"""Tests for Phase 5E persistent e-BH ledger, ablation, leakage audit, symmetric search, and CLI."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from indus_eval.empirical.engine import PartitionedCorpus
from indus_eval.empirical.parsers import EmpiricalRecord
from indus_eval.phase5 import ablation, cli, leakage_audit, search_control
from indus_eval.phase5.ablation import plain_grouped_holdout_decision, run_ablation_benchmark
from indus_eval.phase5.cli import main as phase5_main
from indus_eval.phase5.ebh_ledger import (
    append_claim,
    read_ledger,
    replay_ledger,
    run_ebh_sequence_test,
)
from indus_eval.phase5.leakage_audit import run_post_transformation_leakage_audit
from indus_eval.phase5.search_control import (
    run_matched_capacity_search,
    run_symmetric_search_control,
)


def test_persistent_ebh_ledger_family_scoping_dedup_and_retroactive_replay(tmp_path: Path) -> None:
    ledger = tmp_path / "ebh_ledger.jsonl"
    assert read_ledger(ledger) == []

    res = run_ebh_sequence_test(ledger)
    assert res["passed"] is True
    assert res["thresholds"] == [40.0, 120.0, 240.0]
    assert res["decisions"] == ["rejected", "rejected", "rejected"]
    assert res["retroactive_eligibility_verified"] is True
    assert res["replay_exact_match"] is True
    assert len(replay_ledger(ledger, claim_family="confirmatory")) == 3

    # Independent claim family starts at position_t = 1 without cross-contamination.
    other = append_claim(ledger, claim_id="claim_1", claim_family="exploratory", e_value=50.0)
    assert other["position_t"] == 1
    assert other["singleton_threshold"] == 40.0
    assert other["decision"] == "rejected"
    assert len(replay_ledger(ledger, claim_family="confirmatory")) == 3
    assert len(replay_ledger(ledger, claim_family="exploratory")) == 1

    # Fail-closed validation: duplicate claim_id, empty fields, negative e, unsupported alpha.
    with pytest.raises(ValueError, match="duplicate"):
        append_claim(ledger, claim_id="claim_1", claim_family="confirmatory", e_value=10.0)
    with pytest.raises(ValueError):
        append_claim(ledger, claim_id="", claim_family="confirmatory", e_value=10.0)
    with pytest.raises(ValueError):
        append_claim(ledger, claim_id="c4", claim_family="confirmatory", e_value=-1.0)
    with pytest.raises(ValueError, match="alpha"):
        append_claim(ledger, claim_id="c4", claim_family="confirmatory", e_value=10.0, alpha=0.1)


def test_ablation_counts_distinct_paired_verdicts() -> None:
    res = run_ablation_benchmark(seed=42, seed_count=2, search_budget=25)
    assert res["passed"] is True
    assert res["seeds"] == [42, 43]
    assert res["n_false_key_pairs"] == 8
    assert res["n_true_key_pairs"] == 4
    for method, summary in res["methods"].items():
        negative = [r for r in res["cases"] if r["role"] == "false_key"]
        counts = summary["false_key_counts"]
        assert sum(counts.values()) == len(negative)
        for verdict, count in counts.items():
            assert count == sum(row[f"{method}_status"] == verdict for row in negative)
        assert summary["false_support_rate"] == counts["supported"] / len(negative)
        assert summary["explicit_rejection_rate"] == counts["unsupported"] / len(negative)
        assert summary["abstention_rate"] == counts["inconclusive"] / len(negative)
        assert summary["true_key_power"] == summary["true_key_counts"]["supported"] / 4
    searched = [r for r in res["cases"] if r["case"] == "shuffle_symmetric_search"]
    assert len(searched) == 2
    assert all(
        r["candidate_unique_proposals"] == r["comparator_unique_proposals"] == 25
        for r in searched
    )
    assert sum(res["paired_transitions"]["false_key"].values()) == 8
    assert plain_grouped_holdout_decision([0.0] * 10) == "inconclusive"
    assert plain_grouped_holdout_decision(np.linspace(-2, -1, 32)) == "unsupported"
    assert plain_grouped_holdout_decision(np.linspace(1, 2, 32)) == "supported"
    with pytest.raises(ValueError, match="seed_count"):
        run_ablation_benchmark(seed_count=0)


def test_post_transformation_leakage_audit_sends_filtered_rows_to_actual_scorer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scorer = leakage_audit.evaluate_empirical_corpus
    observed: list[PartitionedCorpus] = []

    def capture(
        partition: PartitionedCorpus, *, noise_pct: int, truncate_target: bool, seed: int,
    ) -> tuple[dict, list]:
        assert noise_pct == 0 and truncate_target is False and seed == 42
        observed.append(partition)
        return scorer(partition, noise_pct=noise_pct, truncate_target=truncate_target, seed=seed)

    monkeypatch.setattr(leakage_audit, "evaluate_empirical_corpus", capture)
    res = run_post_transformation_leakage_audit(seed=42)
    assert res["passed"] is True
    assert res["tier2_lowercase_clean"] is True
    assert res["tier2_truncation_resolved"] is True
    assert res["canary"]["pre_transform_overlaps"] == 0
    assert res["canary"]["post_transform_overlaps"] > 0
    assert res["canary"]["leakage_detected"] is True
    by_id = {r["corpus_id"]: r for r in res["tier2"]}
    assert by_id["ud_sanskrit_vedic"]["post_lowercase_overlaps"] == 0
    assert by_id["list_v1_2_latin"]["post_lowercase_overlaps"] == 0
    latin = by_id["list_v1_2_latin"]
    assert latin["post_filter_overlaps"] == 0
    assert latin["post_filter_eval_groups"] >= 32
    assert latin["eval_groups"] - latin["dropped_groups"] == latin["post_filter_eval_groups"]
    assert latin["filtered_rescore"]["groups"] == latin["post_filter_eval_groups"]
    assert res["latin_rescore_verified"] is True
    assert len(observed) == 1 and observed[0].corpus_id == "list_v1_2_latin"
    assert len(observed[0].evaluation) == latin["post_filter_eval_groups"]
    reference_tokens = {row.tokens for row in observed[0].reference}
    evaluation_tokens = {row.tokens for row in observed[0].evaluation}
    assert reference_tokens.isdisjoint(evaluation_tokens)


def test_filter_blocks_tuning_collisions_in_scorer_encoding() -> None:
    part = PartitionedCorpus(
        corpus_id="toy",
        reference=(
            EmpiricalRecord("toy", "ref", "1", ("shared",)),
            EmpiricalRecord("toy", "ref", "2", ("clean", "shared")),
        ),
        tuning=(EmpiricalRecord("toy", "tune", "1", ("oov_train",)),),
        evaluation=(
            EmpiricalRecord("toy", "duplicate_ref", "1", ("shared",)),
            EmpiricalRecord("toy", "encoded_tune_duplicate", "1", ("oov_eval",)),
            EmpiricalRecord("toy", "keep", "1", ("clean",)),
        ),
        component_count=5,
        largest_component=2,
    )
    filtered, receipt = leakage_audit._filtered_truncated_partition(part, seed=42)
    assert filtered.reference is part.reference and filtered.tuning is part.tuning
    assert [row.doc_id for row in filtered.evaluation] == ["keep"]
    assert receipt["post_truncation_encoded_reference_overlaps"] == 1
    assert receipt["post_truncation_encoded_tuning_overlaps"] == 1
    assert receipt["post_filter_overlaps"] == 0 and receipt["dropped_groups"] == 2


def test_symmetric_two_sided_search_control_blocks_overfit() -> None:
    res = run_symmetric_search_control(budgets=(50, 200), groups=48, seed=42, case="shuffle")
    assert res["mode"] == "symmetric_two_sided_swap_search"
    assert res["passed"] is True
    assert res["any_online_ebh_rejected"] is False
    assert len(res["rows"]) == 2
    assert all(r["status"] != "supported" for r in res["rows"])
    assert [r["candidate_unique_proposals"] for r in res["rows"]] == [50, 200]
    assert [r["comparator_unique_proposals"] for r in res["rows"]] == [50, 200]
    assert 1 <= res["rows"][0]["held_out_groups"] <= 48
    with pytest.raises(ValueError, match="distinct"):
        run_symmetric_search_control(budgets=(50, 50))
    with pytest.raises(ValueError, match="alpha"):
        run_symmetric_search_control(alpha_ebh=0.1)


def test_shared_proposals_are_unique_and_selection_does_not_read_holdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = search_control.sample
    first = run_symmetric_search_control(budgets=(10, 510), seed=42)

    def alter_holdout(*args: object, **kwargs: object) -> tuple:
        ref, tune, evaluation, lineage = original(*args, **kwargs)
        changed = np.where(evaluation < 0, -1, (evaluation + 1) % 32)
        return ref, tune, changed, lineage

    monkeypatch.setattr(search_control, "sample", alter_holdout)
    other = run_symmetric_search_control(budgets=(10, 510), seed=42)
    selection_keys = ("proposal_prefix_sha256", "candidate_key_sha256", "comparator_key_sha256")
    for row1, row2 in zip(first["rows"], other["rows"], strict=True):
        assert all(row1[key] == row2[key] for key in selection_keys)
    assert first["rows"][1]["held_out_effect_bits"] != other["rows"][1]["held_out_effect_bits"]

    proposals = search_control._shared_swap_proposals(42)
    seen: set[tuple[int, ...]] = set()
    for _ in range(510):
        before, after = next(proposals)
        perm = list(range(32))
        for i, j in zip(before, after, strict=True):
            perm[i] = j
        seen.add(tuple(perm))
    assert len(seen) == 510


def test_phase5_cli_audit_phase5e_seals_ledger_in_manifest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_dir = tmp_path / "phase5e"
    code = phase5_main(["audit-phase5e", "--seed", "42", "--out", str(out_dir)])
    assert code == 0
    stdout = json.loads(capsys.readouterr().out)
    assert stdout["passed"] is True
    assert stdout["null_fpr_ub_95"] < 0.0100
    assert stdout["ebh_thresholds"] == [40.0, 120.0, 240.0]
    assert stdout["latin_filtered_rescore_verified"] is True
    assert sum(stdout[k] for k in (
        "full_false_support_rate", "full_explicit_rejection_rate", "full_abstention_rate",
    )) == pytest.approx(1.0)
    assert (out_dir / "audit_card.md").is_file()
    assert (out_dir / "ebh_ledger.jsonl").is_file()
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["file_sha256"].keys()) == {
        "audit_card.json",
        "audit_card.md",
        "ebh_ledger.jsonl",
    }
    for name, digest in manifest["file_sha256"].items():
        assert hashlib.sha256((out_dir / name).read_bytes()).hexdigest() == digest
    payload = "".join(
        f"{name}\0{digest}\n" for name, digest in sorted(manifest["file_sha256"].items())
    )
    assert hashlib.sha256(payload.encode()).hexdigest() == stdout["bundle_sha256"]
    card = json.loads((out_dir / "audit_card.json").read_text(encoding="utf-8"))
    assert [r["budget"] for r in card["symmetric_search"]["rows"]] == [100, 1000, 10_000]
    assert len(card["ablation"]["seeds"]) == 10
    assert "Symmetric Tuning-Only Swap Search" in (out_dir / "audit_card.md").read_text()
    with pytest.raises(ValueError, match="new or empty"):
        phase5_main(["audit-phase5e", "--seed", "42", "--out", str(out_dir)])


def test_ebh_ledger_error_paths_and_multifamily_replay(tmp_path: Path) -> None:
    # Blank lines are ignored; malformed JSONL records fail closed.
    blank_ok = tmp_path / "blank_ok.jsonl"
    blank_ok.write_text(
        '\n{"claim_id":"c1","claim_family":"f1","position_t":1,"e_value":45.0}\n\n',
        encoding="utf-8",
    )
    assert len(read_ledger(blank_ok)) == 1
    assert len(replay_ledger(blank_ok)) == 1

    malformed = tmp_path / "malformed.jsonl"
    malformed.write_text('["not", "a", "dict"]\n', encoding="utf-8")
    with pytest.raises(ValueError, match="malformed"):
        read_ledger(malformed)

    with pytest.raises(ValueError, match="alpha"):
        replay_ledger(blank_ok, alpha=0.1)

    dup = tmp_path / "dup.jsonl"
    dup.write_text(
        '{"claim_id":"c1","claim_family":"f1","position_t":1,"e_value":45.0}\n'
        '{"claim_id":"c1","claim_family":"f1","position_t":2,"e_value":50.0}\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate"):
        replay_ledger(dup)

    non_mono = tmp_path / "non_mono.jsonl"
    non_mono.write_text(
        '{"claim_id":"c1","claim_family":"f1","position_t":2,"e_value":45.0}\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="non-monotonic"):
        replay_ledger(non_mono)

    # Multi-family replay with claim_family=None preserves insertion order.
    multi = tmp_path / "multi.jsonl"
    append_claim(multi, claim_id="a1", claim_family="fam_a", e_value=50.0)
    append_claim(multi, claim_id="b1", claim_family="fam_b", e_value=10.0)
    replayed_all = replay_ledger(multi, claim_family=None)
    assert [(r["claim_family"], r["claim_id"]) for r in replayed_all] == [
        ("fam_a", "a1"),
        ("fam_b", "b1"),
    ]

    # Pre-existing ledger is unlinked cleanly by run_ebh_sequence_test.
    preexisting = tmp_path / "preexisting.jsonl"
    preexisting.write_text("stale\n", encoding="utf-8")
    assert run_ebh_sequence_test(preexisting)["passed"] is True


def test_leakage_audit_and_ablation_error_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(leakage_audit, "run_phase4_preflight", lambda **_: {"corpora": []})
    with pytest.raises(ValueError, match="pinned Tier-2"):
        run_post_transformation_leakage_audit(seed=42)

    with pytest.raises(ValueError, match="unknown"):
        ablation._count_verdicts([{"full_status": "bogus"}], "full")


def test_search_control_and_cli_error_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ValueError, match="ascending"):
        run_matched_capacity_search(budgets=())
    with pytest.raises(ValueError, match="ascending"):
        run_matched_capacity_search(budgets=(0,))
    with pytest.raises(ValueError, match="ascending"):
        run_matched_capacity_search(budgets=(100, 50))

    with pytest.raises(ValueError, match="10,000"):
        run_symmetric_search_control(budgets=(0,))
    with pytest.raises(ValueError, match="10,000"):
        run_symmetric_search_control(budgets=(10_001,))

    existing_file = tmp_path / "not_a_dir"
    existing_file.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="new or empty"):
        phase5_main(["audit-phase5e", "--seed", "42", "--out", str(existing_file)])

    monkeypatch.setattr(
        cli,
        "run_phase5d_suite",
        lambda **_: (
            {
                "passed": False,
                "null_suite": {"clopper_pearson_95_ub": 0.05},
                "slot_grammar": {"status": "supported"},
            },
            "0" * 64,
        ),
    )
    assert phase5_main(["audit-phase5d", "--out", str(tmp_path / "fail5d")]) == 1

    monkeypatch.setattr(
        cli,
        "run_phase5e_suite",
        lambda **_: (
            {
                "passed": False,
                "null_suite": {"clopper_pearson_95_ub": 0.05},
                "ebh_sequence": {"thresholds": [40.0]},
                "ablation": {
                    "methods": {
                        "full": {
                            "false_support_rate": 0.1,
                            "explicit_rejection_rate": 0.4,
                            "abstention_rate": 0.5,
                        }
                    }
                },
                "leakage_audit": {"latin_rescore_verified": False},
            },
            "0" * 64,
        ),
    )
    assert phase5_main(["audit-phase5e", "--out", str(tmp_path / "fail5e")]) == 1
