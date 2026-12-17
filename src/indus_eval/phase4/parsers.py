"""Zero-leakage Phase 4 Tier-2 corpus parsers with verified document-stem grouping.

Strictly extracts only document/line identifiers and surface FORM tokens.
All linguistic/morphological/syntactic annotation columns (LEMMA, UPOS, XPOS,
FEATS, HEAD, DEPREL, DEPS, MISC) are never read into outputs.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..empirical.parsers import EmpiricalRecord

BLOCKED_CONLLU_COLS = frozenset(
    {"LEMMA", "UPOS", "XPOS", "FEATS", "HEAD", "DEPREL", "DEPS", "MISC"}
)
_MWT_RANGE = re.compile(r"^(\d+)-(\d+)$")
_EMPTY_NODE = re.compile(r"^\d+\.\d+$")


def derive_phase4_doc_id(
    corpus_id: str,
    *,
    newdoc_id: str | None,
    sent_id: str,
    citation_text: str | None,
    citation_chapter: str | None,
) -> str:
    """Derive leak-free document-level group ID strictly before splitting."""
    if corpus_id == "ud_sanskrit_vedic":
        if citation_text and citation_chapter:
            return f"{citation_text}::{citation_chapter}"
        if citation_text:
            return citation_text
        if newdoc_id:
            return newdoc_id
        return sent_id.split("_", 1)[0]
    if corpus_id == "ud_akkadian_riao":
        if newdoc_id:
            return newdoc_id
        return sent_id.split("-", 1)[0]
    if newdoc_id:
        return newdoc_id
    return sent_id


def parse_phase4_conllu(path: Path, corpus_id: str) -> tuple[EmpiricalRecord, ...]:
    """Parse a Phase 4 CoNLL-U file using only doc/sent IDs and surface FORM (MWT-safe)."""
    records: list[EmpiricalRecord] = []
    newdoc_id: str | None = None
    citation_text: str | None = None
    citation_chapter: str | None = None
    sent_id = path.stem
    tokens: list[str] = []
    skip_until = 0

    def _flush() -> None:
        nonlocal tokens
        if tokens:
            doc = derive_phase4_doc_id(
                corpus_id,
                newdoc_id=newdoc_id,
                sent_id=sent_id,
                citation_text=citation_text,
                citation_chapter=citation_chapter,
            )
            records.append(
                EmpiricalRecord(
                    corpus_id=corpus_id,
                    doc_id=doc,
                    line_id=sent_id,
                    tokens=tuple(tokens),
                )
            )
            tokens = []

    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            _flush()
            skip_until = 0
            citation_text = None
            citation_chapter = None
            continue
        if line.startswith("#"):
            if line.startswith("# newdoc id"):
                newdoc_id = line.split("=", 1)[1].strip()
            elif line.startswith("# sent_id"):
                sent_id = line.split("=", 1)[1].strip()
            elif line.startswith("# citation_text="):
                citation_text = line.split("=", 1)[1].strip()
            elif line.startswith("# citation_chapter="):
                citation_chapter = line.split("=", 1)[1].strip()
            continue
        cols = line.split("\t")
        if len(cols) < 2:
            continue
        tok_id, form = cols[0].strip(), cols[1].strip()
        if _EMPTY_NODE.match(tok_id):
            continue
        mwt = _MWT_RANGE.match(tok_id)
        if mwt:
            tokens.append(form)
            skip_until = int(mwt.group(2))
            continue
        if tok_id.isdigit():
            idx = int(tok_id)
            if idx <= skip_until:
                continue
            tokens.append(form)
    _flush()
    return tuple(records)


def parse_phase4_jsonl(path: Path, corpus_id: str) -> tuple[EmpiricalRecord, ...]:
    """Parse a Phase 4 JSONL corpus using strictly doc_id, line_id, and tokens."""
    import json

    records: list[EmpiricalRecord] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        obj = json.loads(line)
        toks = tuple(str(t) for t in obj.get("tokens", []) if str(t))
        if not toks:
            continue
        records.append(
            EmpiricalRecord(
                corpus_id=corpus_id,
                doc_id=str(obj["doc_id"]),
                line_id=str(obj["line_id"]),
                tokens=toks,
            )
        )
    return tuple(records)


def load_phase4_corpus(corpus_id: str, data_dir: Path) -> tuple[EmpiricalRecord, ...]:
    """Load all deterministic files for a single vendored Phase 4 corpus."""
    corpus_dir = data_dir / corpus_id
    if not corpus_dir.is_dir():
        raise FileNotFoundError(f"missing phase4 corpus directory: {corpus_dir}")
    records: list[EmpiricalRecord] = []
    for path in sorted(corpus_dir.iterdir()):
        if path.name == "LICENSE" or not path.is_file():
            continue
        if path.suffix == ".conllu":
            records.extend(parse_phase4_conllu(path, corpus_id))
        elif path.suffix == ".jsonl":
            records.extend(parse_phase4_jsonl(path, corpus_id))
    return tuple(records)
