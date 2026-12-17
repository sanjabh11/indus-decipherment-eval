"""Canonical implementation manifest for the frozen synthetic v2 protocol."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

from indus_eval.calibration_fixtures import (
    BRIDGES,
    CLOSERS,
    CORE_CLOSER_COMPATIBILITY,
    CORES,
    OPENER_CORE_COMPATIBILITY,
    OPENERS,
    ROUND_ROBIN_PATTERN,
    calibration_cases,
    correct_key,
    matched_wrong_key,
    plaintext_frequency_weight,
    plaintext_partitions,
)
from indus_eval.fixtures import TOKENS
from indus_eval.language_model import (
    BIGRAM_MIXTURE_WEIGHT,
    DEFAULT_FLOOR_PROBABILITY,
    DEFAULT_SMOOTHING_ALPHA,
    POSITIONAL_MIXTURE_WEIGHT,
    POSITIONAL_MODEL_ORDER,
    UNIGRAM_MIXTURE_WEIGHT,
)
from indus_eval.schema import Artifact


class ProtocolManifestDriftError(ValueError):
    """Raised when live frozen implementation inputs diverge from the manifest."""


FROZEN_ACCEPTANCE_SEED = 42

PROTOCOL_MANIFEST_PATH = (
    Path(__file__).resolve().parents[2] / "registry" / "protocol_manifest_v2.json"
)

_SOURCE_FILES = (
    "src/indus_eval/__init__.py",
    "src/indus_eval/audit.py",
    "src/indus_eval/calibration.py",
    "src/indus_eval/calibration_fixtures.py",
    "src/indus_eval/cli.py",
    "src/indus_eval/cv.py",
    "src/indus_eval/fixtures.py",
    "src/indus_eval/key_induction.py",
    "src/indus_eval/language_model.py",
    "src/indus_eval/protocol_manifest.py",
    "src/indus_eval/registry.py",
    "src/indus_eval/schema.py",
    "src/indus_eval/scoring.py",
    "tests/test_calibration_cli.py",
    "tests/test_calibration_ladder.py",
    "tests/test_determinism.py",
    "tests/test_leakage.py",
    "tests/test_schema.py",
    "tests/test_scope.py",
    "tests/test_split_integrity.py",
    "tests/test_synthetic_audit.py",
)


def canonical_manifest_json(data: Any) -> str:
    """Serialize manifest data with the same canonical JSON shape as audit cards."""

    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _sha256_bytes(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def _file_sha256(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _artifact_data(artifact: Artifact) -> dict[str, Any]:
    return {
        "artifact_id": artifact.artifact_id,
        "site": artifact.site,
        "object_type": artifact.object_type,
        "mould_family_id": artifact.mould_family_id,
        "mould_family_status": artifact.mould_family_status,
        "source_provenance": artifact.source_provenance,
        "fold_id": artifact.fold_id,
        "faces": [
            {
                "face_id": face.face_id,
                "orientation": face.orientation,
                "is_complete": face.is_complete,
                "field_motif": face.field_motif,
                "lines": [
                    {
                        "line_id": line.line_id,
                        "signs": list(line.sequence.signs),
                        "lacuna_mask": list(line.lacuna_mask),
                        "reading_uncertainty": line.reading_uncertainty,
                    }
                    for line in face.lines
                ],
            }
            for face in artifact.faces
        ],
    }


def _canonical_digest(data: Any) -> str:
    return _sha256_bytes(canonical_manifest_json(data).encode("utf-8"))


def build_protocol_manifest() -> dict[str, Any]:
    """Build the complete machine-checkable implementation receipt from live code."""

    root = Path(__file__).resolve().parents[2]
    missing_sources = [relative for relative in _SOURCE_FILES if not (root / relative).exists()]
    if missing_sources:
        raise ValueError(f"protocol source files are missing: {missing_sources!r}")

    cases = calibration_cases()
    artifact_digests = {
        case.case_id: _canonical_digest(
            [_artifact_data(artifact) for artifact in case.artifacts]
        )
        for case in cases
    }
    partitions = plaintext_partitions()
    all_forms = tuple(
        sorted({form for values in partitions.values() for form in values})
    )
    correct = correct_key()
    wrong = matched_wrong_key()
    expected_python = (root / ".python-version").read_text(encoding="utf-8").strip()
    return {
        "schema_version": "protocol-manifest/v2",
        "protocol_scope": "isolated_synthetic_calibration_only",
        "frozen_seed": FROZEN_ACCEPTANCE_SEED,
        "expected_python": expected_python,
        "expected_python_source": ".python-version",
        "dependency_lock_file": "uv.lock",
        "dependency_lock_sha256": _file_sha256(root / "uv.lock"),
        "runtime_config_sha256": {
            ".python-version": _file_sha256(root / ".python-version"),
            "pyproject.toml": _file_sha256(root / "pyproject.toml"),
        },
        "registry_file": "registry/registry_v2.yaml",
        "registry_sha256": _file_sha256(root / "registry" / "registry_v2.yaml"),
        "implementation_source_sha256": {
            relative: _file_sha256(root / relative) for relative in _SOURCE_FILES
        },
        "plaintext": {
            "tokens": list(TOKENS),
            "positional_classes": {
                "openers": list(OPENERS),
                "cores": list(CORES),
                "bridges": list(BRIDGES),
                "closers": list(CLOSERS),
            },
            "opener_core_compatibility": {
                key: list(value) for key, value in OPENER_CORE_COMPATIBILITY.items()
            },
            "core_closer_compatibility": {
                key: list(value) for key, value in CORE_CLOSER_COMPATIBILITY.items()
            },
            "round_robin_pattern": list(ROUND_ROBIN_PATTERN),
            "form_count": len(all_forms),
            "forms": [list(form) for form in all_forms],
            "frequency_weights": [
                {"form": list(form), "weight": plaintext_frequency_weight(form)}
                for form in all_forms
            ],
            "partitions": {
                name: [list(form) for form in values]
                for name, values in partitions.items()
            },
        },
        "keys": {
            "correct": {
                "key_id": "correct_positional_substitution_v2",
                "mapping": dict(sorted(correct.items())),
                "mapping_sha256": _canonical_digest(dict(sorted(correct.items()))),
            },
            "matched_wrong": {
                "key_id": "matched_wrong_positional_cycle_v2",
                "mapping": dict(sorted(wrong.items())),
                "mapping_sha256": _canonical_digest(dict(sorted(wrong.items()))),
                "derivation": "no_fixed_point_rotation_within_positional_classes",
            },
        },
        "language_model": {
            "smoothing_alpha": DEFAULT_SMOOTHING_ALPHA,
            "floor_probability": DEFAULT_FLOOR_PROBABILITY,
            "positional_model_order": POSITIONAL_MODEL_ORDER,
            "mixture_weights": {
                "bigram": BIGRAM_MIXTURE_WEIGHT,
                "positional": POSITIONAL_MIXTURE_WEIGHT,
                "unigram": UNIGRAM_MIXTURE_WEIGHT,
            },
        },
        "cases": {
            "case_order": [case.case_id for case in cases],
            "artifact_row_counts": {
                case.case_id: len(case.artifacts) for case in cases
            },
            "artifact_digests": artifact_digests,
        },
    }


def canonical_protocol_manifest_text() -> str:
    return canonical_manifest_json(build_protocol_manifest())


def verify_protocol_manifest() -> str:
    """Verify sidecar integrity and exact implementation conformance before scoring."""

    root = Path(__file__).resolve().parents[2]
    expected_python = (root / ".python-version").read_text(encoding="utf-8").strip()
    expected_parts = tuple(int(part) for part in expected_python.split(".")[:2])
    if sys.version_info[:2] != expected_parts:
        raise ValueError(
            "protocol runtime mismatch: audit-calibration requires Python "
            f"{expected_python}.x, not {sys.version_info.major}.{sys.version_info.minor}"
        )
    if not PROTOCOL_MANIFEST_PATH.exists():
        raise ValueError("protocol manifest is missing: registry/protocol_manifest_v2.json")
    raw = PROTOCOL_MANIFEST_PATH.read_bytes()
    sidecar_path = PROTOCOL_MANIFEST_PATH.with_suffix(".sha256")
    if not sidecar_path.exists():
        raise ValueError("protocol manifest integrity sidecar is missing")
    parts = sidecar_path.read_text(encoding="utf-8").split()
    if not parts:
        raise ValueError("protocol manifest integrity sidecar is empty")
    actual = _sha256_bytes(raw)
    if parts[0] != actual:
        raise ValueError("protocol manifest integrity sidecar does not match content")
    expected = canonical_protocol_manifest_text().encode("utf-8")
    if raw != expected:
        raise ProtocolManifestDriftError(
            "protocol implementation drift detected: live fixtures/source/lockfile do not "
            "match registry/protocol_manifest_v2.json"
        )
    return actual
