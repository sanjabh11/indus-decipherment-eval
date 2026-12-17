"""Zero-leakage empirical corpus parsers (CDLI-CoNLL, CoNLL-U, optional CSV).

Strictly extracts only document/line identifiers and surface FORM tokens.
All linguistic/morphological/syntactic annotation columns (LEMMA, UPOS, XPOS,
SEGM, XPOSTAG, FEATS, HEAD, DEPREL, DEPS, MISC) are never read into outputs.
For CoNLL-U multi-word tokens (e.g., 1-2), extracts the surface orthographic
MWT FORM and skips its decomposed syntactic child rows (1, 2).
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

BLOCKED_CONLL_COLS = frozenset({"SEGM", "XPOSTAG", "HEAD", "DEPREL", "MISC"})
BLOCKED_CONLLU_COLS = frozenset(
    {"LEMMA", "UPOS", "XPOS", "FEATS", "HEAD", "DEPREL", "DEPS", "MISC"}
)
_MWT_RANGE = re.compile(r"^(\d+)-(\d+)$")
_EMPTY_NODE = re.compile(r"^\d+\.\d+$")
_DAMAGE_BRACKETS = re.compile(r"[\[\]\u2e22\u2e23]")


@dataclass(frozen=True, slots=True)
class EmpiricalRecord:
    corpus_id: str
    doc_id: str
    line_id: str
    tokens: tuple[str, ...]


def _normalize_surface_token(token: str, corpus_id: str) -> str:
    """Preserve surface tokens; quarantine Egyptian damage brackets deterministically."""
    if corpus_id == "egyptian_pc":
        stripped = _DAMAGE_BRACKETS.sub("", token)
        return stripped if stripped else "[LACUNA]"
    return token


def _derive_conllu_doc_id(corpus_id: str, newdoc_id: str | None, sent_id: str) -> str:
    if newdoc_id:
        if corpus_id == "classical_chinese_kyoto":
            # Group by book/chapter document stem (e.g. KR1h0004_012 -> KR1h0004)
            return newdoc_id.split("_", 1)[0]
        return newdoc_id
    if corpus_id == "japanese_pud":
        # Group by article prefix (e.g. n01001011 -> n01001)
        return sent_id[:6] if len(sent_id) >= 6 else sent_id
    if corpus_id == "classical_chinese_kyoto":
        return sent_id.split("_", 1)[0]
    if corpus_id == "egyptian_pc":
        parts = sent_id.split("_")
        return "_".join(parts[:3]) if len(parts) >= 3 else sent_id
    return sent_id


def parse_cdli_conll(path: Path, corpus_id: str) -> tuple[EmpiricalRecord, ...]:
    """Parse a CDLI-CoNLL file using only #new_text, ID (surface.line), and FORM."""
    records: list[EmpiricalRecord] = []
    doc_id = path.stem
    lines_by_key: dict[str, list[str]] = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#new_text="):
            doc_id = line.split("=", 1)[1].strip() or path.stem
            continue
        if line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) < 2:
            continue
        tok_id, form = cols[0].strip(), cols[1].strip()
        if not tok_id or not form:
            continue
        # Group tokens by tablet surface+line (e.g. o.1.1 -> o.1)
        parts = tok_id.split(".")
        line_key = ".".join(parts[:2]) if len(parts) >= 2 else tok_id
        lines_by_key.setdefault(line_key, []).append(form)
    for line_key, toks in lines_by_key.items():
        if toks:
            records.append(
                EmpiricalRecord(
                    corpus_id=corpus_id,
                    doc_id=doc_id,
                    line_id=f"{doc_id}:{line_key}",
                    tokens=tuple(toks),
                )
            )
    return tuple(records)


def parse_conllu(path: Path, corpus_id: str) -> tuple[EmpiricalRecord, ...]:
    """Parse CoNLL-U using only doc/sent IDs and surface FORM (MWT-safe)."""
    records: list[EmpiricalRecord] = []
    newdoc_id: str | None = None
    sent_id = path.stem
    tokens: list[str] = []
    skip_until = 0

    def _flush() -> None:
        nonlocal tokens
        if tokens:
            doc = _derive_conllu_doc_id(corpus_id, newdoc_id, sent_id)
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
            continue
        if line.startswith("#"):
            if line.startswith("# newdoc id"):
                newdoc_id = line.split("=", 1)[1].strip()
            elif line.startswith("# sent_id"):
                sent_id = line.split("=", 1)[1].strip()
            continue
        cols = line.split("\t")
        if len(cols) < 2:
            continue
        tok_id, form = cols[0].strip(), cols[1].strip()
        if _EMPTY_NODE.match(tok_id):
            continue
        mwt = _MWT_RANGE.match(tok_id)
        if mwt:
            tokens.append(_normalize_surface_token(form, corpus_id))
            skip_until = int(mwt.group(2))
            continue
        if tok_id.isdigit():
            idx = int(tok_id)
            if idx <= skip_until:
                continue
            tokens.append(_normalize_surface_token(form, corpus_id))
    _flush()
    return tuple(records)


def parse_csv_marks(path: Path, corpus_id: str) -> tuple[EmpiricalRecord, ...]:
    """Optional CSV parser for non-linguistic ownership mark sequences."""
    records: list[EmpiricalRecord] = []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for i, row in enumerate(reader):
            doc = (row.get("zip") or row.get("doc_id") or f"row_{i}").strip()
            seq = (row.get("components") or row.get("sequence") or "").strip().split()
            if seq:
                records.append(
                    EmpiricalRecord(
                        corpus_id=corpus_id,
                        doc_id=doc,
                        line_id=f"{corpus_id}:{i}",
                        tokens=tuple(seq),
                    )
                )
    return tuple(records)


def load_empirical_corpus(corpus_id: str, data_dir: Path) -> tuple[EmpiricalRecord, ...]:
    """Load all deterministic files for a single vendored empirical corpus."""
    corpus_dir = data_dir / corpus_id
    if not corpus_dir.is_dir():
        raise FileNotFoundError(f"missing corpus directory: {corpus_dir}")
    records: list[EmpiricalRecord] = []
    for path in sorted(corpus_dir.iterdir()):
        if path.name == "LICENSE" or not path.is_file():
            continue
        if path.suffix == ".conll":
            records.extend(parse_cdli_conll(path, corpus_id))
        elif path.suffix == ".conllu":
            records.extend(parse_conllu(path, corpus_id))
        elif path.suffix == ".csv":
            records.extend(parse_csv_marks(path, corpus_id))
    return tuple(records)
