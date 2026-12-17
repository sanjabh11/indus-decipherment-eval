"""Tests for single-file audit_card.html explorer, standards outputs, and hygiene."""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from indus_eval.empirical import cli as v3b_cli


def test_html_hygiene_and_standards_outputs(tmp_path: Path) -> None:
    out = tmp_path / "bundle"
    assert v3b_cli.main(["audit-empirical", "--seed", "42", "--out", str(out)]) == 0

    html_path = out / "audit_card.html"
    html_bytes = html_path.read_bytes()
    assert len(html_bytes) < 500_000
    html_text = html_bytes.decode("utf-8")
    assert not re.search(r'<script[^>]+src=|<link[^>]+href=["\']https?://', html_text, re.I)
    assert "/Users/sanjayb" not in html_text
    assert "Per-Dataset License" in html_text
    assert "Filterable Per-Sign Evidence Inspector" in html_text

    # Croissant 1.1 + RAI 1.0
    croissant = json.loads((out / "croissant_dataset.json").read_text(encoding="utf-8"))
    assert croissant["@type"] == "Dataset"
    assert "rai:dataAnnotationProtocol" in croissant
    assert len(croissant["distribution"]) > 0

    # Croissant Tasks
    tasks = json.loads((out / "croissant_tasks.json").read_text(encoding="utf-8"))
    assert tasks["@type"] == "crt:TaskProblem"
    assert "crt:splitRule" in tasks

    # EpiDoc TEI-XML well-formedness and required tags
    epidoc_text = (out / "epidoc_sample.xml").read_text(encoding="utf-8")
    root = ET.fromstring(epidoc_text)
    assert root.tag.endswith("TEI")
    assert "<lb " in epidoc_text
    assert "<w " in epidoc_text

    # Paper tables
    csv_text = (out / "tables/empirical_ladder.csv").read_text(encoding="utf-8")
    tex_text = (out / "tables/empirical_ladder.tex").read_text(encoding="utf-8")
    assert "ur3_mtaac_manual" in csv_text
    assert "\\begin{tabular}" in tex_text
