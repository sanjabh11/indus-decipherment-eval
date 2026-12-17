"""Isolated standards emitters (Croissant 1.1+RAI 1.0, Tasks SHACL, EpiDoc TEI-XML, LaTeX)."""

from __future__ import annotations

import csv
import html
import io
import json
from typing import Any


def build_croissant_dataset(
    license_manifest: dict[str, Any],
    bundle_sha256: str,
) -> str:
    """Emit Croissant 1.1 + Responsible AI (RAI 1.0) JSON-LD metadata."""
    ingested = [c for c in license_manifest.get("corpora", []) if c.get("status") == "ingested"]
    distributions = []
    for c in ingested:
        cid = c["corpus_id"]
        for fname, finfo in sorted(c.get("files", {}).items()):
            distributions.append(
                {
                    "@type": "cr:FileObject",
                    "@id": f"{cid}/{fname}",
                    "name": fname,
                    "contentUrl": f"data/empirical/{cid}/{fname}",
                    "sha256": finfo["sha256"],
                    "encodingFormat": "text/plain",
                }
            )
    first_file_id = distributions[0]["@id"] if distributions else "manifest.json"
    doc = {
        "@context": {
            "@language": "en",
            "@vocab": "https://schema.org/",
            "citeAs": "cr:citeAs",
            "column": "cr:column",
            "conformsTo": "dct:conformsTo",
            "cr": "http://mlcommons.org/croissant/",
            "data": {"@id": "cr:data", "@type": "@json"},
            "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
            "dct": "http://purl.org/dc/terms/",
            "examples": {"@id": "cr:examples", "@type": "@json"},
            "extract": "cr:extract",
            "field": "cr:field",
            "fileObject": "cr:fileObject",
            "fileProperty": "cr:fileProperty",
            "fileSet": "cr:fileSet",
            "format": "cr:format",
            "includes": "cr:includes",
            "isLiveDataset": "cr:isLiveDataset",
            "jsonPath": "cr:jsonPath",
            "key": "cr:key",
            "md5": "cr:md5",
            "parentField": "cr:parentField",
            "path": "cr:path",
            "rai": "http://mlcommons.org/croissant/RAI/",
            "recordSet": "cr:recordSet",
            "references": "cr:references",
            "regex": "cr:regex",
            "repeated": "cr:repeated",
            "replace": "cr:replace",
            "samplingRate": "cr:samplingRate",
            "sc": "https://schema.org/",
            "separator": "cr:separator",
            "source": "cr:source",
            "subField": "cr:subField",
            "transform": "cr:transform",
        },
        "@type": "Dataset",
        "name": "indus-decipherment-eval-empirical-3b",
        "description": (
            "Rights-cleared multi-typology empirical calibration benchmark "
            "(oracle-known positives and cross-language unrelated decoy). "
            "Contains zero Indus script or restricted corpora."
        ),
        "citation": "Indus Decipherment Evaluation Harness (Ratchet 3B, 2026).",
        "citeAs": (
            "@misc{indus_decipherment_eval_3b, "
            "title={Indus Decipherment Evaluation Harness Ratchet 3B}, year={2026}}"
        ),
        "datePublished": "2026-12-17",
        "version": "3.1.0-3b",
        "license": "CC0-1.0 / CC-BY-SA-3.0 / CC-BY-SA-4.0 (per-directory segregated)",
        "conformsTo": "http://mlcommons.org/croissant/1.0",
        "rai:dataCollection": "Pinned upstream GitHub snapshots with mechanical anti-NC preflight.",
        "rai:dataAnnotationProtocol": (
            "Zero-leakage surface FORM extraction only; linguistic annotations hard-blocked."
        ),
        "rai:dataUseCases": "Statistical calibration of decipherment evaluation harnesses.",
        "rai:dataBiases": (
            "Oracle-known historical positives establish sensitivity only, not blind decipherment."
        ),
        "distribution": distributions,
        "recordSet": [
            {
                "@type": "cr:RecordSet",
                "@id": "empirical_groups",
                "name": "empirical_groups",
                "field": [
                    {
                        "@type": "cr:Field",
                        "@id": "empirical_groups/corpus_id",
                        "dataType": "sc:Text",
                        "source": {"fileObject": {"@id": first_file_id}},
                    },
                    {
                        "@type": "cr:Field",
                        "@id": "empirical_groups/doc_id",
                        "dataType": "sc:Text",
                        "source": {"fileObject": {"@id": first_file_id}},
                    },
                    {
                        "@type": "cr:Field",
                        "@id": "empirical_groups/tokens",
                        "dataType": "sc:Text",
                        "source": {"fileObject": {"@id": first_file_id}},
                    },
                ],
            }
        ],
        "identifier": f"sha256:{bundle_sha256}",
    }
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_croissant_tasks(card: dict[str, Any]) -> str:
    """Emit Croissant Tasks JSON-LD defining inputs, splits, and metrics."""
    doc = {
        "@context": {
            "@language": "en",
            "@vocab": "https://schema.org/",
            "cr": "http://mlcommons.org/croissant/",
            "crt": "http://mlcommons.org/croissant/tasks/",
        },
        "@type": "crt:TaskProblem",
        "name": "blind_decipherment_calibration_3b",
        "description": (
            "Evaluate candidate vs. comparator mappings over transitively grouped "
            "surface sequences under frozen v3 BCa, order-advantage, and e-BH gates."
        ),
        "crt:input": "empirical_groups/tokens",
        "crt:splitRule": (
            "Transitive Union-Find over doc_id and exact full-sequence text "
            "before prefix truncation and decoy noise."
        ),
        "crt:metrics": [
            "mean_group_comparator_minus_candidate_bits_per_token",
            "exact_within_line_order_advantage_bits_per_token",
            "bounded_mean_betting_e_value",
        ],
        "crt:summary": {
            "empirical_cases": len(card.get("empirical", {})),
            "false_positives": card.get("false_positives", 0),
            "passed": card.get("passed", False),
        },
    }
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_epidoc_sample(sample_doc_id: str, tokens: tuple[str, ...]) -> str:
    """Emit deterministic EpiDoc TEI-XML sample with <lb/>, <w xml:id>, <gap/>, FAIR URIs."""
    words = []
    for idx, tok in enumerate(tokens[:12], 1):
        safe = html.escape(tok)
        if tok == "[LACUNA]" or tok == "_":
            words.append('        <gap reason="lost" unit="character" quantity="1"/>')
        elif "(" in tok or "[" in tok:
            words.append(f'        <w xml:id="w{idx}"><unclear>{safe}</unclear></w>')
        else:
            words.append(f'        <w xml:id="w{idx}">{safe}</w>')
    body_words = "\n".join(words)
    doc_esc = html.escape(sample_doc_id)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<?xml-model href="https://epidoc.stoa.org/schema/latest/tei-epidoc.rng" type="application/xml" schematypens="http://relaxng.org/ns/structure/1.0"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader>
    <fileDesc>
      <titleStmt>
        <title>EpiDoc Sample Record: {doc_esc}</title>
      </titleStmt>
      <publicationStmt>
        <p>Deterministic Ratchet 3B EpiDoc interoperability sample (FAIR Epigraphy URI ref).</p>
      </publicationStmt>
      <sourceDesc>
        <msDesc>
          <msIdentifier>
            <idno type="URI">https://cdli.mpiwg-berlin.mpg.de/artifacts/{doc_esc}</idno>
          </msIdentifier>
        </msDesc>
      </sourceDesc>
    </fileDesc>
  </teiHeader>
  <text>
    <body>
      <div type="edition" xml:space="preserve">
        <ab>
        <lb n="1"/>
{body_words}
        </ab>
      </div>
    </body>
  </text>
</TEI>
"""


def build_ladder_tables(card: dict[str, Any]) -> tuple[str, str]:
    """Emit paper-ready CSV and LaTeX tables for the empirical calibration ladder."""
    rows: list[tuple[str, str, str, str, str, str, str]] = []
    for name, res in card.get("empirical", {}).items():
        bca = res.get("bca")
        bca_str = f"[{bca[0]:.3f}, {bca[1]:.3f}]" if bca else (res.get("bca_reason") or "null")
        eff = f"{res['effect']:.4f}" if res.get("effect") is not None else "NA"
        ord_adv = (
            f"{res['order_advantage']:.4f}" if res.get("order_advantage") is not None else "NA"
        )
        e_val = f"{res['e']:.2e}" if res.get("e") is not None else "NA"
        rows.append(
            (name, res.get("calibration_role", ""), res["status"], eff, bca_str, ord_adv, e_val)
        )
    for name, res in card.get("synthetic_controls", {}).items():
        bca = res.get("bca")
        bca_str = f"[{bca[0]:.3f}, {bca[1]:.3f}]" if bca else "null"
        eff = f"{res['effect']:.4f}" if res.get("effect") is not None else "NA"
        ord_adv = (
            f"{res['order_advantage']:.4f}" if res.get("order_advantage") is not None else "NA"
        )
        e_val = f"{res['e']:.2e}" if res.get("e") is not None else "NA"
        rows.append(
            (f"synthetic:{name}", "synthetic_control", res["status"], eff, bca_str, ord_adv, e_val)
        )

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["case", "role", "status", "effect_bits", "bca_95", "order_adv", "e_value"])
    writer.writerows(rows)
    csv_text = buf.getvalue()

    tex_lines = [
        "\\begin{tabular}{lllrrrr}",
        "\\toprule",
        "Case & Role & Verdict & Effect & 95\\% BCa & Order Adv & E-value \\\\",
        "\\midrule",
    ]
    for c, r, s, eff, bca_s, ord_s, e_s in rows:
        c_esc = c.replace("_", "\\_")
        r_esc = r.replace("_", "\\_")
        tex_lines.append(
            f"{c_esc} & {r_esc} & {s} & {eff} & {bca_s} & {ord_s} & {e_s} \\\\"
        )
    tex_lines.extend(["\\bottomrule", "\\end{tabular}", ""])
    return csv_text, "\n".join(tex_lines)
