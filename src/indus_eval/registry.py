"""Registry loading and hashing."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any

import yaml

REGISTRY_PATH = Path(__file__).resolve().parents[2] / "registry" / "registry_v1.yaml"
REGISTRY_V2_PATH = Path(__file__).resolve().parents[2] / "registry" / "registry_v2.yaml"


def _verify_registry_sidecar_bytes(path: Path, label: str, raw: bytes) -> str:
    actual = sha256(raw).hexdigest()
    sidecar_path = path.with_suffix(".sha256")
    if not sidecar_path.exists():
        raise ValueError(f"{label} integrity sidecar is missing: {sidecar_path.name}")
    parts = sidecar_path.read_text(encoding="utf-8").split()
    if not parts:
        raise ValueError(f"{label} integrity sidecar is empty: {sidecar_path.name}")
    expected = parts[0]
    if expected != actual:
        raise ValueError(
            f"{label} integrity mismatch: sidecar {expected} does not match content {actual}"
        )
    return actual


def verify_registry_sidecar(path: Path, label: str) -> str:
    """Verify the checked-in integrity receipt for a frozen registry file."""

    return _verify_registry_sidecar_bytes(path, label, path.read_bytes())


def _load_yaml_mapping(path: Path, label: str) -> dict[str, Any]:
    raw = path.read_bytes()
    _verify_registry_sidecar_bytes(path, label, raw)
    data = yaml.safe_load(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{label} must contain a YAML mapping")
    return data


@lru_cache(maxsize=1)
def load_registry() -> dict[str, Any]:
    return _load_yaml_mapping(REGISTRY_PATH, "registry_v1.yaml")


@lru_cache(maxsize=1)
def load_registry_v2() -> dict[str, Any]:
    return _load_yaml_mapping(REGISTRY_V2_PATH, "registry_v2.yaml")


def registry_sha256() -> str:
    return verify_registry_sidecar(REGISTRY_PATH, "registry_v1.yaml")


def registry_v2_sha256() -> str:
    return verify_registry_sidecar(REGISTRY_V2_PATH, "registry_v2.yaml")
