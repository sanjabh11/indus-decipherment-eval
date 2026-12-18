"""Zero-leakage parser, doc-stem grouping, and Wave 1 runner tests for Phase 4."""

from __future__ import annotations

import json
from pathlib import Path

from indus_eval.empirical.engine import (
    PartitionedCorpus,
    apply_target_truncation,
    evaluate_empirical_corpus,
    transitive_split,
)
from indus_eval.phase4.parsers import (
    BLOCKED_CONLLU_COLS,
    load_phase4_corpus,
    parse_phase4_conllu,
    parse_phase4_jsonl,
)
from indus_eval.phase4.preflight import PHASE4_DATA_DIR, REG_DIR, sha256_bytes
from indus_eval.phase4.runner import run_phase4_wave1


def test_phase4_jsonl_zero_extra_field_leakage(tmp_path: Path) -> None:
    p1 = tmp_path / "base.jsonl"
    p2 = tmp_path / "mut.jsonl"
    row = {"doc_id": "Italia::Roma", "line_id": "1", "tokens": ["dis", "manibus", "sacrum"]}
    p1.write_text(json.dumps(row) + "\n", encoding="utf-8")
    p2.write_text(
        json.dumps(
            {
                "doc_id": "Italia::Roma",
                "line_id": "1",
                "tokens": ["dis", "manibus", "sacrum"],
                "lemma": "LEAKED",
                "upos": "NOUN",
                "feats": "Case=Dat",
                "translation": "LEAKED",
                "gloss": "LEAKED",
                "editorial_note": "LEAKED",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    r1 = parse_phase4_jsonl(p1, "list_v1_2_latin")
    r2 = parse_phase4_jsonl(p2, "list_v1_2_latin")
    assert r1 == r2
    p3 = tmp_path / "changed_token.jsonl"
    p3.write_text(
        json.dumps({"doc_id": "Italia::Roma", "line_id": "1", "tokens": ["dis", "manibus"]})
        + "\n",
        encoding="utf-8",
    )
    assert parse_phase4_jsonl(p3, "list_v1_2_latin") != r1


def test_phase4_conllu_zero_annotation_leakage_and_mwt(tmp_path: Path) -> None:
    base = (
        "# sent_id = 71508_1\n"
        "# citation_text=KauśS\n"
        "# citation_chapter=7, 3\n"
        "1-2\tathaiva\t_\t_\t_\t_\t_\t_\t_\t_\n"
        "1\tatha\tatha\tADV\t_\t_\t0\troot\t_\t_\n"
        "2\teva\teva\tPART\t_\t_\t1\tadvmod\t_\t_\n"
        "2.1\tEMPTY\tEMPTY\tNOUN\t_\t_\t_\t_\t_\t_\n"
        "3\tsomaḥ\tsoma\tNOUN\tCase=Nom\t_\t1\tnsubj\t_\t_\n\n"
    )
    mutated = (
        "# sent_id = 71508_1\n"
        "# text = LEAKED_TRANSLATION_COMMENT\n"
        "# gloss = LEAKED_GLOSS\n"
        "# citation_text=KauśS\n"
        "# citation_chapter=7, 3\n"
        "1-2\tathaiva\tMUT\tMUT\tMUT\tMUT\t99\tMUT\tMUT\tMUT\n"
        "1\tDIFF_CHILD_1\tMUT\tMUT\tMUT\tMUT\t99\tMUT\tMUT\tMUT\n"
        "2\tDIFF_CHILD_2\tMUT\tMUT\tMUT\tMUT\t99\tMUT\tMUT\tMUT\n"
        "2.1\tEMPTY_MUT\tMUT\tMUT\tMUT\tMUT\t99\tMUT\tMUT\tMUT\n"
        "3\tsomaḥ\tMUT\tMUT\tMUT\tMUT\t99\tMUT\tMUT\tMUT\n\n"
    )
    p1 = tmp_path / "base.conllu"
    p2 = tmp_path / "mut.conllu"
    p1.write_text(base, encoding="utf-8")
    p2.write_text(mutated, encoding="utf-8")

    r1 = parse_phase4_conllu(p1, "ud_sanskrit_vedic")
    r2 = parse_phase4_conllu(p2, "ud_sanskrit_vedic")
    assert r1 == r2
    assert len(r1) == 1
    assert r1[0].doc_id == "KauśS::7, 3"
    assert r1[0].tokens == ("athaiva", "somaḥ")
    assert (
        frozenset({"LEMMA", "UPOS", "XPOS", "FEATS", "HEAD", "DEPREL", "DEPS", "MISC"})
        == BLOCKED_CONLLU_COLS
    )


def test_wave1_real_doc_stem_grouping_and_eval_group_counts() -> None:
    vedic = load_phase4_corpus("ud_sanskrit_vedic", PHASE4_DATA_DIR)
    vedic_docs = {r.doc_id for r in vedic}
    assert len(vedic_docs) >= 300
    v_part = transitive_split(vedic, seed=42)
    assert len({r.doc_id for r in v_part.evaluation}) >= 32

    akk = load_phase4_corpus("ud_akkadian_riao", PHASE4_DATA_DIR)
    akk_docs = {r.doc_id for r in akk}
    assert len(akk_docs) >= 130
    assert all("-" not in d for d in akk_docs)
    a_part = transitive_split(akk, seed=42)
    assert a_part.component_count >= 130
    # Largest royal-inscription component (517 lines) leaves 26 eval groups (< 32),
    # exercising the pre-registered fail-closed insufficient_groups guard.
    assert 0 < len({r.doc_id for r in a_part.evaluation}) < 32


def test_run_phase4_wave1_isolated_mini_bundle(tmp_path: Path) -> None:
    reg_dir = tmp_path / "registry"
    data_dir = tmp_path / "data"
    out_dir = tmp_path / "out"
    reg_dir.mkdir()
    cdir = data_dir / "mini_vedic"
    cdir.mkdir(parents=True)

    v3_src = (REG_DIR / "registry_v3.yaml").read_bytes()
    (reg_dir / "registry_v3.yaml").write_bytes(v3_src)
    (cdir / "LICENSE").write_text("CC-BY-SA-4.0\n", encoding="utf-8")

    lines: list[str] = []
    for d in range(40):
        lines.append(f"# sent_id = {d}_1")
        lines.append("# citation_text=RV")
        lines.append(f"# citation_chapter=1, {d}")
        lines.append(f"1\ta{d % 5}\t_\t_\t_\t_\t_\t_\t_\t_")
        lines.append(f"2\tb{(d + 1) % 5}\t_\t_\t_\t_\t_\t_\t_\t_")
        lines.append(f"3\tc{(d + 2) % 5}\t_\t_\t_\t_\t_\t_\t_\t_")
        lines.append("")
    conllu_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    (cdir / "mini.conllu").write_bytes(conllu_bytes)

    manifest = {
        "version": "4.0-test",
        "zero_nc_verified": True,
        "corpora": [
            {
                "corpus_id": "mini_vedic",
                "spdx": "CC-BY-SA-4.0",
                "status": "ingested",
                "files": {"mini.conllu": {"sha256": sha256_bytes(conllu_bytes)}},
            }
        ],
    }
    (data_dir / "LICENSE_MANIFEST.json").write_text(
        json.dumps(manifest, sort_keys=True), encoding="utf-8"
    )

    cat_text = (
        'version: "4.0-test"\n'
        "parent_protocol:\n"
        "  path: registry/registry_v3.yaml\n"
        f"  sha256: {sha256_bytes(v3_src)}\n"
        "provenance_anchors:\n"
        '  osf_stage1_doi: "10.17605/OSF.IO/ZGH5M"\n'
        "max_vendored_file_mb: 20\n"
        "indus_gate:\n"
        "  status: frozen_pre_empirical\n"
        "  ingested: false\n"
        "tier2_corpora:\n"
        "  - corpus_id: mini_vedic\n"
        "    spdx: CC-BY-SA-4.0\n"
        "    wave: 1\n"
        '    pin_ref: "git:deadbeef"\n'
        "    status: ingested\n"
        "    gates:\n"
        "      authorization: true\n"
        "      rights: true\n"
        "      pinned_source: true\n"
        "      independent_review: true\n"
        "      lineage_preflight: true\n"
        "      sufficient_groups: true\n"
    )
    (reg_dir / "phase4_catalog.yaml").write_text(cat_text, encoding="utf-8")
    (reg_dir / "phase4_catalog.sha256").write_text(
        f"{sha256_bytes(cat_text.encode('utf-8'))}  phase4_catalog.yaml\n",
        encoding="utf-8",
    )

    card, bundle = run_phase4_wave1(
        out_dir=out_dir,
        seed=42,
        reg_dir=reg_dir,
        data_dir=data_dir,
    )
    assert len(bundle) == 64
    assert "mini_vedic" in card["empirical"]
    assert (out_dir / "manifest.json").is_file()
    assert (out_dir / "tables" / "phase4_wave1_ladder.tex").is_file()


def test_post_truncation_overlap_sensitivity_tier2_positives() -> None:
    """Tier-2 positives remain supported after dropping post-truncation prefix overlaps."""
    for cid in ("ud_sanskrit_vedic", "list_v1_2_latin"):
        recs = load_phase4_corpus(cid, PHASE4_DATA_DIR)
        part = transitive_split(recs, seed=42)
        trunc_eval, _ = apply_target_truncation(part.evaluation, seed=42)
        ref_prefixes = {
            r.tokens[:k]
            for r in part.reference
            for k in range(1, min(9, len(r.tokens) + 1))
        }
        filtered_eval = tuple(
            orig
            for orig, tr in zip(part.evaluation, trunc_eval, strict=True)
            if tr.tokens not in ref_prefixes
        )
        assert len(filtered_eval) >= 32
        filtered_part = PartitionedCorpus(
            corpus_id=part.corpus_id,
            reference=part.reference,
            tuning=part.tuning,
            evaluation=filtered_eval,
            component_count=part.component_count,
            largest_component=part.largest_component,
        )
        res, _ = evaluate_empirical_corpus(
            filtered_part,
            noise_pct=0,
            truncate_target=True,
            seed=42,
        )
        assert res["status"] == "supported"
        assert res["groups"] >= 32
        assert res["bca"][0] > 0.25
        assert res["order_advantage"] >= 0.35
        assert res["e"] >= 40.0
