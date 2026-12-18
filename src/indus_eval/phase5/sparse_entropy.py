"""Sparse-regime entropy diagnostics with Chao-Shen, Miller-Madow, and NSB sensitivity."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from ..v3_metrics import nsb

_MAX_NSB_BINS = 1_048_576  # 1024 * 1024


def chao_shen_entropy(counts: ArrayLike) -> float | None:
    """Chao-Shen (2003) coverage-adjusted Shannon entropy in bits."""
    arr = np.asarray(counts, dtype=np.int64)
    if arr.ndim != 1 or np.any(arr < 0):
        raise ValueError("expected 1D nonnegative integer count vector")
    n = int(arr.sum())
    if n == 0:
        return None
    pos = arr[arr > 0].astype(np.float64)
    f1 = int(np.sum(arr == 1))
    # Prevent zero sample coverage when every observed token is a singleton.
    c_hat = max(1.0 - f1 / n, 1.0 / n) if f1 > 0 else 1.0
    p_tilde = c_hat * (pos / n)
    denom = np.maximum(1.0 - np.power(1.0 - p_tilde, n), 1e-15)
    return float(-np.sum((p_tilde * np.log2(p_tilde)) / denom))


def miller_madow_entropy(counts: ArrayLike) -> float | None:
    """Miller-Madow (1955) bias-corrected MLE Shannon entropy in bits."""
    arr = np.asarray(counts, dtype=np.int64)
    if arr.ndim != 1 or np.any(arr < 0):
        raise ValueError("expected 1D nonnegative integer count vector")
    n = int(arr.sum())
    if n == 0:
        return None
    pos = arr[arr > 0].astype(np.float64)
    probs = pos / n
    h_mle = float(-np.sum(probs * np.log2(probs)))
    m_plus = len(pos)
    return h_mle + (m_plus - 1.0) / (2.0 * n * math.log(2.0))


def evaluate_sparse_entropy(
    counts: ArrayLike,
    *,
    vocab_size: int,
    sample_size: int | None = None,
) -> dict[str, Any]:
    """Emit Chao-Shen, Miller-Madow, and NSB sensitivity brackets with sparsity warnings."""
    if vocab_size <= 0:
        raise ValueError("vocab_size must be positive")
    arr = np.asarray(counts, dtype=np.int64)
    n_obs = int(sample_size) if sample_size is not None else int(arr.sum())
    ratio = n_obs / vocab_size

    warnings: list[str] = []
    if vocab_size > 1024:
        warnings.append("vocab_gt_1024")
    if ratio < 2.0:
        warnings.append("n_per_vocab_lt_2")

    cs_bits = chao_shen_entropy(arr)
    mm_bits = miller_madow_entropy(arr)
    nsb_bits: float | None = None
    if len(arr) <= _MAX_NSB_BINS and n_obs > 0:
        nsb_bits = nsb(arr)

    vals = [v for v in (cs_bits, mm_bits, nsb_bits) if v is not None]
    bracket = [round(min(vals), 6), round(max(vals), 6)] if vals else None

    return {
        "confirmatory_verdict": "not_applicable_structural_only",
        "vocab_size": vocab_size,
        "sample_size": n_obs,
        "n_per_vocab": round(ratio, 4),
        "sparsity_warning": bool(warnings),
        "warning_reasons": warnings,
        "chao_shen_bits": round(cs_bits, 6) if cs_bits is not None else None,
        "miller_madow_bits": round(mm_bits, 6) if mm_bits is not None else None,
        "nsb_bits": round(nsb_bits, 6) if nsb_bits is not None else None,
        "sensitivity_bracket_bits": bracket,
    }
