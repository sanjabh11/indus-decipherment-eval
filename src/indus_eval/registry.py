"""Registry loading and hashing."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any

import yaml

REGISTRY_PATH = Path(__file__).resolve().parents[2] / "registry" / "registry_v1.yaml"


@lru_cache(maxsize=1)
def load_registry() -> dict[str, Any]:
    with REGISTRY_PATH.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError("registry_v1.yaml must contain a YAML mapping")
    return data


def registry_sha256() -> str:
    return sha256(REGISTRY_PATH.read_bytes()).hexdigest()
