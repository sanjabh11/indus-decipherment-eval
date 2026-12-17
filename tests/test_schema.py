import pytest
from pydantic import ValidationError

from indus_eval.schema import (
    Artifact,
    Face,
    FlattenedInscription,
    Line,
    SignSequence,
    flatten_artifacts,
)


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


def test_flatten_artifact_propagates_explicit_fold_id() -> None:
    artifact = Artifact(
        artifact_id="A-fold",
        site="synthetic-site",
        object_type="seal",
        mould_family_id="MF-fold",
        fold_id=2,
        faces=(
            Face(
                face_id="F1",
                orientation="impression",
                is_complete=True,
                field_motif="synthetic",
                lines=(
                    Line(
                        line_id="L1",
                        sequence=SignSequence(signs=("S001",)),
                        lacuna_mask=(False,),
                    ),
                ),
            ),
        ),
    )

    rows, quarantine = flatten_artifacts([artifact])

    assert not quarantine
    assert rows[0].fold_id == 2


def test_flattened_row_requires_nonblank_source_provenance() -> None:
    with pytest.raises(ValidationError, match="source_provenance"):
        FlattenedInscription(
            record_id="r1",
            case_id="case",
            artifact_id="a1",
            face_id="f1",
            line_id="l1",
            signs=("S001",),
            is_complete=True,
            lacuna_mask=(False,),
            orientation="impression",
            mould_family_id="",
            mould_family_status="unknown",
            object_type="seal",
            field_motif="synthetic",
            site="site-a",
            source_provenance="",
            reading_uncertainty=0.0,
            fold_id=None,
        )


def test_blank_site_is_missing_metadata_end_to_end_not_invented() -> None:
    artifact = Artifact(
        artifact_id="A-missing-site",
        site="",
        object_type="seal",
        mould_family_id="MF-missing-site",
        faces=(
            Face(
                face_id="F1",
                orientation="impression",
                is_complete=True,
                field_motif="synthetic",
                lines=(
                    Line(
                        line_id="L1",
                        sequence=SignSequence(signs=("S001",)),
                        lacuna_mask=(False,),
                    ),
                ),
            ),
        ),
    )

    rows, quarantine = flatten_artifacts([artifact])

    assert not quarantine
    assert rows[0].site == ""


def test_object_type_and_field_motif_are_consistently_nonblank() -> None:
    valid_line = Line(
        line_id="L1",
        sequence=SignSequence(signs=("S001",)),
        lacuna_mask=(False,),
    )
    with pytest.raises(ValidationError, match="field_motif"):
        Face(
            face_id="F1",
            orientation="impression",
            is_complete=True,
            field_motif="",
            lines=(valid_line,),
        )

    valid_face = Face(
        face_id="F1",
        orientation="impression",
        is_complete=True,
        field_motif="synthetic",
        lines=(valid_line,),
    )
    with pytest.raises(ValidationError, match="object_type"):
        Artifact(
            artifact_id="A-object-type",
            site="site-a",
            object_type="",
            mould_family_id="MF-object-type",
            faces=(valid_face,),
        )


def test_schema_rejects_edge_whitespace_in_identifiers() -> None:
    with pytest.raises(ValidationError, match="line_id"):
        Line(
            line_id=" L1",
            sequence=SignSequence(signs=("S001",)),
            lacuna_mask=(False,),
        )

    with pytest.raises(ValidationError, match="face_id"):
        Face(
            face_id="F1 ",
            orientation="impression",
            is_complete=True,
            field_motif="synthetic",
            lines=(
                Line(
                    line_id="L1",
                    sequence=SignSequence(signs=("S001",)),
                    lacuna_mask=(False,),
                ),
            ),
        )

    with pytest.raises(ValidationError, match="artifact_id"):
        Artifact(
            artifact_id=" ",
            site="synthetic-site",
            object_type="seal",
            mould_family_id="MF-1",
            faces=(
                Face(
                    face_id="F1",
                    orientation="impression",
                    is_complete=True,
                    field_motif="synthetic",
                    lines=(
                        Line(
                            line_id="L1",
                            sequence=SignSequence(signs=("S001",)),
                            lacuna_mask=(False,),
                        ),
                    ),
                ),
            ),
        )
