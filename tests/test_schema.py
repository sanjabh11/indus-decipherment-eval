import pytest
from pydantic import ValidationError

from indus_eval.schema import Artifact, Face, Line, SignSequence, flatten_artifacts


def test_line_requires_lacuna_mask_length() -> None:
    with pytest.raises(ValidationError, match="lacuna_mask"):
        Line(
            line_id="L1",
            sequence=SignSequence(signs=("S001", "S002")),
            lacuna_mask=(False,),
        )


def test_flatten_artifact_preserves_epigraphic_fields_and_quarantines_lacunae() -> None:
    artifact = Artifact(
        artifact_id="A1",
        site="synthetic-site",
        object_type="seal",
        mould_family_id="MF-1",
        faces=(
            Face(
                face_id="F1",
                orientation="impression",
                is_complete=True,
                field_motif="unicorn-like synthetic motif",
                lines=(
                    Line(
                        line_id="L1",
                        sequence=SignSequence(signs=("S001", "S002", "S003")),
                        lacuna_mask=(False, False, False),
                    ),
                ),
            ),
            Face(
                face_id="F2",
                orientation="matrix",
                is_complete=False,
                field_motif="broken synthetic motif",
                lines=(
                    Line(
                        line_id="L2",
                        sequence=SignSequence(signs=("S001", "S003")),
                        lacuna_mask=(False, True),
                    ),
                ),
            ),
        ),
    )

    rows, quarantine = flatten_artifacts([artifact])

    assert len(rows) == 1
    assert len(quarantine) == 1
    row = rows[0]
    assert row.signs == ("S001", "S002", "S003")
    assert row.orientation == "impression"
    assert row.mould_family_id == "MF-1"
    assert row.object_type == "seal"
    assert row.field_motif == "unicorn-like synthetic motif"
    assert row.site == "synthetic-site"
