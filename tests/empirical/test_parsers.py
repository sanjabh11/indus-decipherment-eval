"""Tests for zero-leakage CDLI-CoNLL and CoNLL-U empirical parsers."""

from pathlib import Path

from indus_eval.empirical.parsers import (
    BLOCKED_CONLL_COLS,
    BLOCKED_CONLLU_COLS,
    parse_cdli_conll,
    parse_conllu,
)


def test_cdli_conll_blocks_all_annotations(tmp_path: Path) -> None:
    clean = (
        "#new_text=P100065\n"
        "# ID\tFORM\tSEGM\tXPOSTAG\tHEAD\tDEPREL\tMISC\n"
        "o.1.1\t1(u)\t1(u)[ten]\tNU\t_\t_\t_\n"
        "o.1.2\tgin2\tgig[unit]\tN\t_\t_\t_\n"
        "r.1.1\tsze\tsze[barley]\tN\t_\t_\t_\n"
    )
    scrambled = (
        "#new_text=P100065\n"
        "#tr.en: LEAKED_TRANSLATION\n"
        "#note: LEAKED_NOTE\n"
        "# ID\tFORM\tSEGM\tXPOSTAG\tHEAD\tDEPREL\tMISC\n"
        "o.1.1\t1(u)\tSCRAMBLED_A\tVERB\t99\troot\tX=1\n"
        "o.1.2\tgin2\tSCRAMBLED_B\tADJ\t88\tobj\tY=2\n"
        "r.1.1\tsze\tSCRAMBLED_C\tPRON\t77\tsubj\tZ=3\n"
    )
    p1 = tmp_path / "clean.conll"
    p2 = tmp_path / "scrambled.conll"
    p1.write_text(clean, encoding="utf-8")
    p2.write_text(scrambled, encoding="utf-8")
    r1 = parse_cdli_conll(p1, "ur3_mtaac_manual")
    r2 = parse_cdli_conll(p2, "ur3_mtaac_manual")
    assert r1 == r2
    assert len(r1) == 2
    assert r1[0].doc_id == "P100065"
    assert r1[0].tokens == ("1(u)", "gin2")
    assert r1[1].tokens == ("sze",)
    assert frozenset({"SEGM", "XPOSTAG", "HEAD", "DEPREL", "MISC"}) == BLOCKED_CONLL_COLS


def test_conllu_mwt_surface_only_and_annotation_mutation(tmp_path: Path) -> None:
    clean = (
        "# newdoc id = n01001\n"
        "# sent_id = n01001011\n"
        "1-2\twd.n\t_\t_\t_\t_\t_\t_\t_\t_\n"
        "1\twd\twd\tVERB\t_\t_\t0\troot\t_\t_\n"
        "2\t=n\tn\tPRON\t_\t_\t1\tnsubj\t_\t_\n"
        "3\t[č̣(ṭ)]\tč̣ṭ\tNOUN\t_\t_\t1\tobj\t_\t_\n"
        "3.1\tEMPTY\t_\t_\t_\t_\t_\t_\t_\t_\n\n"
    )
    scrambled = (
        "# newdoc id = n01001\n"
        "# sent_id = n01001011\n"
        "1-2\twd.n\tSCRAMBLED\tX\tY\tZ=1\t9\tdep\t1:dep\tFoo=Bar\n"
        "1\tDIFF1\tLEM1\tADJ\t_\t_\t0\troot\t_\t_\n"
        "2\tDIFF2\tLEM2\tADP\t_\t_\t1\tnsubj\t_\t_\n"
        "3\t[č̣(ṭ)]\tLEM3\tPROPN\t_\t_\t99\tacl\t_\tHiero=X\n"
        "3.1\tEMPTY2\t_\t_\t_\t_\t_\t_\t_\t_\n\n"
    )
    p1 = tmp_path / "clean.conllu"
    p2 = tmp_path / "scrambled.conllu"
    p1.write_text(clean, encoding="utf-8")
    p2.write_text(scrambled, encoding="utf-8")
    r1 = parse_conllu(p1, "egyptian_pc")
    r2 = parse_conllu(p2, "egyptian_pc")
    assert r1 == r2
    assert r1[0].doc_id == "n01001"
    # MWT surface FORM "wd.n" is kept; child tokens "wd" and "=n" are skipped
    assert r1[0].tokens == ("wd.n", "č̣(ṭ)")
    assert (
        frozenset({"LEMMA", "UPOS", "XPOS", "FEATS", "HEAD", "DEPREL", "DEPS", "MISC"})
        == BLOCKED_CONLLU_COLS
    )


def test_conllu_doc_grouping_prevents_sentence_leakage(tmp_path: Path) -> None:
    content = (
        "# newdoc id = KR1h0004_012\n"
        "# sent_id = KR1h0004_012_par1_1\n"
        "1\t顏\t_\t_\t_\t_\t_\t_\t_\t_\n\n"
        "# newdoc id = KR1h0004_013\n"
        "# sent_id = KR1h0004_013_par1_1\n"
        "1\t子\t_\t_\t_\t_\t_\t_\t_\t_\n\n"
    )
    p = tmp_path / "lzh.conllu"
    p.write_text(content, encoding="utf-8")
    recs = parse_conllu(p, "classical_chinese_kyoto")
    assert recs[0].doc_id == "KR1h0004"
    assert recs[1].doc_id == "KR1h0004"
