"""Canonical epigraphic schema for the closed synthetic milestone."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Orientation = Literal["matrix", "impression"]


class ImmutableModel(BaseModel):
    """Base model for immutable epigraphic records."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class SignSequence(ImmutableModel):
    """Ordered sequence of canonical sign identifiers."""

    signs: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def signs_are_not_blank(self) -> "SignSequence":
        if any(not sign.strip() for sign in self.signs):
            raise ValueError("sign identifiers must be non-blank")
        return self


class Line(ImmutableModel):
    """One inscribed line."""

    line_id: str
    sequence: SignSequence
    lacuna_mask: tuple[bool, ...]

    @model_validator(mode="after")
    def lacuna_mask_matches_signs(self) -> "Line":
        if len(self.lacuna_mask) != len(self.sequence.signs):
            raise ValueError("lacuna_mask length must match signs length")
        return self


class Face(ImmutableModel):
    """One face of an artifact."""

    face_id: str
    orientation: Orientation
    is_complete: bool
    field_motif: str
    lines: tuple[Line, ...] = Field(min_length=1)


class Artifact(ImmutableModel):
    """Artifact containing one or more inscribed faces."""

    artifact_id: str
    site: str
    object_type: str
    mould_family_id: str
    faces: tuple[Face, ...] = Field(min_length=1)


class FlattenedInscription(ImmutableModel):
    """Line-level analysis record derived from the canonical hierarchy."""

    record_id: str
    case_id: str
    artifact_id: str
    face_id: str
    line_id: str
    signs: tuple[str, ...]
    is_complete: bool
    lacuna_mask: tuple[bool, ...]
    orientation: Orientation
    mould_family_id: str
    object_type: str
    field_motif: str
    site: str
    fold_id: int | None = None

    @property
    def exact_text_key(self) -> tuple[str, ...]:
        return self.signs


def flatten_artifacts(
    artifacts: list[Artifact] | tuple[Artifact, ...],
    *,
    case_id: str = "unspecified",
) -> tuple[list[FlattenedInscription], list[FlattenedInscription]]:
    """Flatten artifacts into primary and quarantined line-level records.

    Incomplete faces and lines containing lacunae are never mixed into the
    primary linguistic scoring set; they are returned separately.
    """

    primary: list[FlattenedInscription] = []
    quarantine: list[FlattenedInscription] = []
    for artifact in artifacts:
        for face in artifact.faces:
            for line in face.lines:
                row = FlattenedInscription(
                    record_id=f"{artifact.artifact_id}/{face.face_id}/{line.line_id}",
                    case_id=case_id,
                    artifact_id=artifact.artifact_id,
                    face_id=face.face_id,
                    line_id=line.line_id,
                    signs=line.sequence.signs,
                    is_complete=face.is_complete,
                    lacuna_mask=line.lacuna_mask,
                    orientation=face.orientation,
                    mould_family_id=artifact.mould_family_id,
                    object_type=artifact.object_type,
                    field_motif=face.field_motif,
                    site=artifact.site,
                )
                damaged = (not face.is_complete) or any(line.lacuna_mask)
                (quarantine if damaged else primary).append(row)
    return primary, quarantine
