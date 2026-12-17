"""Canonical epigraphic schema for the closed synthetic milestone."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Orientation = Literal["matrix", "impression"]
MouldFamilyStatus = Literal["known", "unknown", "not_applicable"]


class ImmutableModel(BaseModel):
    """Base model for immutable epigraphic records."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class SignSequence(ImmutableModel):
    """Ordered sequence of canonical sign identifiers."""

    signs: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def signs_are_canonical_identifiers(self) -> "SignSequence":
        if any(not sign.strip() for sign in self.signs):
            raise ValueError("sign identifiers must be non-blank")
        if any(sign != sign.strip() for sign in self.signs):
            raise ValueError("sign identifiers must not have leading or trailing whitespace")
        return self


class Line(ImmutableModel):
    """One inscribed line."""

    line_id: str
    sequence: SignSequence
    lacuna_mask: tuple[bool, ...]
    reading_uncertainty: float = 0.0

    @model_validator(mode="after")
    def lacuna_mask_matches_signs(self) -> "Line":
        if self.line_id != self.line_id.strip() or not self.line_id.strip():
            raise ValueError("line_id must be non-blank without edge whitespace")
        if len(self.lacuna_mask) != len(self.sequence.signs):
            raise ValueError("lacuna_mask length must match signs length")
        if not 0.0 <= self.reading_uncertainty <= 1.0:
            raise ValueError("reading_uncertainty must be between 0 and 1")
        return self


class Face(ImmutableModel):
    """One face of an artifact."""

    face_id: str
    orientation: Orientation
    is_complete: bool
    field_motif: str
    lines: tuple[Line, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def face_fields_are_consistent(self) -> "Face":
        if self.face_id != self.face_id.strip() or not self.face_id.strip():
            raise ValueError("face_id must be non-blank without edge whitespace")
        if self.field_motif != self.field_motif.strip():
            raise ValueError("field_motif must not have leading or trailing whitespace")
        if not self.field_motif.strip():
            raise ValueError("field_motif must be non-blank")
        return self


class Artifact(ImmutableModel):
    """Artifact containing one or more inscribed faces."""

    artifact_id: str
    site: str
    object_type: str
    mould_family_id: str
    mould_family_status: MouldFamilyStatus = "known"
    source_provenance: str = "synthetic-generated"
    fold_id: int | None = None
    faces: tuple[Face, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def provenance_fields_are_consistent(self) -> "Artifact":
        for field_name in (
            "artifact_id",
            "site",
            "object_type",
            "mould_family_id",
            "source_provenance",
        ):
            value = getattr(self, field_name)
            if value != value.strip():
                raise ValueError(f"{field_name} must not have leading or trailing whitespace")
        if not self.artifact_id.strip():
            raise ValueError("artifact_id must be non-blank")
        if not self.object_type.strip():
            raise ValueError("object_type must be non-blank")
        if not self.source_provenance.strip():
            raise ValueError("source_provenance must be non-blank")
        if self.mould_family_status == "known" and not self.mould_family_id.strip():
            raise ValueError("known mould_family_status requires a non-blank mould_family_id")
        return self


class FlattenedInscription(ImmutableModel):
    """Line-level analysis record derived from the canonical hierarchy."""

    record_id: str
    case_id: str
    artifact_id: str
    face_id: str
    line_id: str
    signs: tuple[str, ...] = Field(min_length=1)
    is_complete: bool
    lacuna_mask: tuple[bool, ...]
    orientation: Orientation
    mould_family_id: str
    mould_family_status: MouldFamilyStatus = "known"
    object_type: str
    field_motif: str
    site: str
    source_provenance: str = "synthetic-generated"
    reading_uncertainty: float = 0.0
    fold_id: int | None = None

    @model_validator(mode="after")
    def analysis_fields_are_consistent(self) -> "FlattenedInscription":
        for field_name in (
            "record_id",
            "case_id",
            "artifact_id",
            "face_id",
            "line_id",
            "mould_family_id",
            "object_type",
            "field_motif",
            "site",
            "source_provenance",
        ):
            value = getattr(self, field_name)
            if value != value.strip():
                raise ValueError(f"{field_name} must not have leading or trailing whitespace")
        for field_name in (
            "record_id",
            "case_id",
            "artifact_id",
            "face_id",
            "line_id",
            "object_type",
            "field_motif",
            "source_provenance",
        ):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must be non-blank")
        if any(not sign.strip() for sign in self.signs):
            raise ValueError("sign identifiers must be non-blank")
        if any(sign != sign.strip() for sign in self.signs):
            raise ValueError("sign identifiers must not have leading or trailing whitespace")
        if len(self.lacuna_mask) != len(self.signs):
            raise ValueError("lacuna_mask length must match signs length")
        if not 0.0 <= self.reading_uncertainty <= 1.0:
            raise ValueError("reading_uncertainty must be between 0 and 1")
        if self.mould_family_status == "known" and not self.mould_family_id.strip():
            raise ValueError("known mould_family_status requires a non-blank mould_family_id")
        return self

    @property
    def exact_text_key(self) -> tuple[str, ...]:
        """Canonical exact-text key: the ordered, case-sensitive sign identifier tuple."""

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
                    mould_family_status=artifact.mould_family_status,
                    object_type=artifact.object_type,
                    field_motif=face.field_motif,
                    site=artifact.site,
                    source_provenance=artifact.source_provenance,
                    reading_uncertainty=line.reading_uncertainty,
                    fold_id=artifact.fold_id,
                )
                damaged = (not face.is_complete) or any(line.lacuna_mask)
                (quarantine if damaged else primary).append(row)
    return primary, quarantine
