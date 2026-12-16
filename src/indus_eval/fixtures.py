"""Closed deterministic synthetic fixtures for the isolated milestone."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from indus_eval.language_model import SyntheticNgramModel, train_synthetic_ngram_model
from indus_eval.schema import Artifact, Face, FlattenedInscription, Line, SignSequence

TOKENS = ("va", "ri", "ka", "mu", "ti", "na", "sa", "li", "pu", "ta", "ra", "ni")


@dataclass(frozen=True)
class SyntheticCase:
    case_id: str
    case_role: str
    artifacts: tuple[Artifact, ...]
    key: dict[str, str]


def reference_plaintext() -> list[tuple[str, ...]]:
    """Return the closed synthetic reference language sample.

    The miniature language is intentionally positional: three opener classes,
    compatible cores, optional bridges, and characteristic closers. It is not
    a model of any real ancient language; it exists only to give the harness a
    recoverable positive control with enough exact-unique texts after dedupe.
    """

    frames: dict[str, tuple[tuple[str, ...], ...]] = {
        "va": (
            ("ka", "ti"),
            ("ka", "mu", "ti"),
            ("li", "ti"),
            ("li", "pu", "ti"),
        ),
        "ri": (
            ("mu", "na"),
            ("mu", "ka", "na"),
            ("ka", "na"),
            ("ka", "mu", "na"),
        ),
        "sa": (
            ("li", "pu"),
            ("li", "pu", "ni"),
            ("ka", "pu"),
            ("ka", "pu", "ti"),
        ),
    }
    sequences: list[tuple[str, ...]] = []
    for opener, suffixes in frames.items():
        for suffix in suffixes:
            sequences.append((opener, *suffix))
    # Frequent canonical forms get repeated reference evidence; rare prolonged
    # forms add exact-text diversity without destroying positional identifiability.
    sequences.extend(
        [
            ("va", "ka", "ti"),
            ("va", "ka", "ti"),
            ("ri", "mu", "na"),
            ("ri", "mu", "na"),
            ("sa", "li", "pu"),
            ("sa", "li", "pu"),
            ("va", "ra", "ka", "ti"),
            ("ri", "ra", "mu", "na"),
            ("sa", "ra", "li", "pu"),
            ("va", "ka", "ra", "mu", "ti"),
            ("ri", "mu", "ra", "ka", "na"),
            ("sa", "li", "ra", "pu", "ni"),
        ]
    )
    sequences.extend(
        [
            ("va", "ka", "ra", "ti"),
            ("va", "li", "ra", "ti"),
            ("va", "li", "pu", "ra", "ti"),
            ("va", "ka", "mu", "ra", "ti"),
            ("va", "ra", "ka", "mu", "ti"),
            ("va", "ra", "li", "ti"),
        ]
    )
    canonical = sorted(set(sequences))
    for sequence in canonical[:12]:
        if len(sequence) < 5 and sequence[-2] != "ra":
            sequences.append((*sequence[:-1], "ra", sequence[-1]))
    return sequences


def language_model() -> SyntheticNgramModel:
    return train_synthetic_ngram_model(reference_plaintext(), vocabulary=TOKENS)


def cipher_mapping() -> dict[str, str]:
    """Return the deterministic synthetic sign-to-token substitution key."""

    signs = tuple(f"S{index:03d}" for index in range(1, len(TOKENS) + 1))
    # Fixed permutation chosen explicitly rather than relying on platform randomness.
    order = (4, 0, 8, 2, 10, 6, 1, 9, 3, 11, 5, 7)
    return {signs[index]: TOKENS[order[index]] for index in range(len(TOKENS))}


def _artifact(
    signs: tuple[str, ...],
    *,
    case_id: str,
    index: int,
    complete: bool = True,
    lacuna_index: int | None = None,
) -> Artifact:
    mould_index = index // 3
    site = ("north", "east", "west")[mould_index % 3]
    object_type = ("seal", "tablet", "sealing")[index % 3]
    lacuna = tuple(position == lacuna_index for position in range(len(signs)))
    return Artifact(
        artifact_id=f"{case_id}-A{index:03d}",
        site=site,
        object_type=object_type,
        mould_family_id=f"{case_id}-MF{mould_index:03d}",
        faces=(
            Face(
                face_id="F1",
                orientation="impression" if index % 2 == 0 else "matrix",
                is_complete=complete,
                field_motif=("synthetic-beast", "synthetic-tree", "synthetic-geometric")[index % 3],
                lines=(
                    Line(
                        line_id="L1",
                        sequence=SignSequence(signs=signs),
                        lacuna_mask=lacuna,
                    ),
                ),
            ),
        ),
    )


def _encrypt(plaintext: tuple[str, ...], token_by_sign: dict[str, str]) -> tuple[str, ...]:
    sign_by_token = {token: sign for sign, token in token_by_sign.items()}
    return tuple(sign_by_token[token] for token in plaintext)


def positive_artifacts() -> tuple[Artifact, ...]:
    """Generate a deterministic ciphered corpus from the synthetic language."""

    case_id = "planted_cipher_positive"
    key = cipher_mapping()
    rng = np.random.default_rng(42)
    artifacts: list[Artifact] = []
    plaintext_bank = sorted(set(reference_plaintext()))
    bank_order = rng.permutation(len(plaintext_bank))
    plaintext_bank = [plaintext_bank[int(position)] for position in bank_order]
    for index in range(72):
        if index < len(plaintext_bank):
            plaintext = plaintext_bank[index]
        else:
            plaintext = plaintext_bank[int(rng.integers(0, len(plaintext_bank)))]
        signs = _encrypt(plaintext, key)
        artifacts.append(_artifact(signs, case_id=case_id, index=index))
    # Two deliberately damaged records exercise quarantine without entering primary scoring.
    for index in range(72, 74):
        plaintext = plaintext_bank[index % len(plaintext_bank)]
        signs = _encrypt(plaintext, key)
        artifacts.append(
            _artifact(
                signs,
                case_id=case_id,
                index=index,
                complete=False,
                lacuna_index=1,
            )
        )
    return tuple(artifacts)


def _remap_rows(
    source: tuple[Artifact, ...],
    *,
    case_id: str,
    transform: Callable[[tuple[str, ...], int], tuple[str, ...]],
) -> tuple[Artifact, ...]:
    artifacts: list[Artifact] = []
    for index, artifact in enumerate(source[:72]):
        face = artifact.faces[0]
        line = face.lines[0]
        signs = transform(tuple(line.sequence.signs), index)
        artifacts.append(_artifact(signs, case_id=case_id, index=index))
    return tuple(artifacts)


def shuffled_positive_artifacts() -> tuple[Artifact, ...]:
    """Destroy within-text order while preserving exact sign multisets."""

    case_id = "within_shuffle_negative"
    rng = np.random.default_rng(4242)

    def shuffled(signs: tuple[str, ...], index: int) -> tuple[str, ...]:
        permutation = rng.permutation(len(signs))
        result = tuple(signs[int(position)] for position in permutation)
        if result == signs and len(signs) > 1:
            result = signs[1:] + signs[:1]
        return result

    return _remap_rows(positive_artifacts(), case_id=case_id, transform=shuffled)


def _slot_artifacts(
    *,
    case_id: str,
    prefix: str,
    slot_variants: tuple[tuple[int, ...], ...],
    seed: int,
) -> tuple[Artifact, ...]:
    rng = np.random.default_rng(seed)
    artifacts: list[Artifact] = []
    for index in range(72):
        use_four = bool(rng.random() < 0.65)
        slot_count = 4 if use_four else 3
        signs_list: list[str] = []
        for slot in range(slot_count):
            variant = int(rng.choice(slot_variants[slot]))
            signs_list.append(f"{prefix}{variant:03d}")
        artifacts.append(_artifact(tuple(signs_list), case_id=case_id, index=index))
    return tuple(artifacts)


def sigil_artifacts() -> tuple[Artifact, ...]:
    """Generate a compositional non-linguistic SIGIL-like control corpus."""

    return _slot_artifacts(
        case_id="synthetic_sigil_negative",
        prefix="G",
        slot_variants=(
            tuple(range(1, 6)),
            tuple(range(6, 13)),
            tuple(range(13, 18)),
            tuple(range(18, 23)),
        ),
        seed=107,
    )


def heraldic_artifacts() -> tuple[Artifact, ...]:
    """Generate a heraldic/emblematic non-linguistic control corpus."""

    return _slot_artifacts(
        case_id="heraldic_negative",
        prefix="H",
        slot_variants=(
            tuple(range(1, 5)),
            tuple(range(5, 12)),
            tuple(range(12, 17)),
            tuple(range(17, 22)),
        ),
        seed=211,
    )


def rank_decoy_key(artifacts: tuple[Artifact, ...]) -> dict[str, str]:
    """Map frequent control signs onto high-frequency synthetic-language tokens."""

    counts: dict[str, int] = {}
    for artifact in artifacts:
        for face in artifact.faces:
            for line in face.lines:
                for sign in line.sequence.signs:
                    counts[sign] = counts.get(sign, 0) + 1
    ranked_signs = sorted(counts, key=lambda sign: (-counts[sign], sign))
    reference = reference_plaintext()
    token_counts: dict[str, int] = {}
    for sequence in reference:
        for token in sequence:
            token_counts[token] = token_counts.get(token, 0) + 1
    ranked_tokens = sorted(TOKENS, key=lambda token: (-token_counts.get(token, 0), token))
    return {
        sign: ranked_tokens[index % len(ranked_tokens)] for index, sign in enumerate(ranked_signs)
    }


def synthetic_cases() -> tuple[SyntheticCase, ...]:
    correct = cipher_mapping()
    sigil = sigil_artifacts()
    heraldic = heraldic_artifacts()
    return (
        SyntheticCase(
            case_id="planted_cipher_positive",
            case_role="positive",
            artifacts=positive_artifacts(),
            key=correct,
        ),
        SyntheticCase(
            case_id="synthetic_sigil_negative",
            case_role="negative",
            artifacts=sigil,
            key=rank_decoy_key(sigil),
        ),
        SyntheticCase(
            case_id="heraldic_negative",
            case_role="negative",
            artifacts=heraldic,
            key=rank_decoy_key(heraldic),
        ),
        SyntheticCase(
            case_id="within_shuffle_negative",
            case_role="negative",
            artifacts=shuffled_positive_artifacts(),
            key=correct,
        ),
    )


def leakage_probe_rows() -> list[FlattenedInscription]:
    """Return explicit adversarial rows that must never reach scoring."""

    def row(record_id: str, fold: int, signs: tuple[str, ...]) -> FlattenedInscription:
        return FlattenedInscription(
            record_id=record_id,
            case_id="leakage_probe",
            artifact_id=f"{record_id}-artifact",
            face_id="F1",
            line_id="L1",
            signs=signs,
            is_complete=True,
            lacuna_mask=tuple(False for _ in signs),
            orientation="impression",
            mould_family_id="DELIBERATE-LEAK-MF",
            object_type="seal",
            field_motif="synthetic",
            site="synthetic-site",
            fold_id=fold,
        )

    return [
        row("leak-train", 0, ("S001", "S002")),
        row("leak-test", 1, ("S003", "S004")),
    ]
