"""Offline synthetic group sampling and frozen bigram scoring."""

import hashlib

import numpy as np
from numpy.typing import NDArray

Rows = NDArray[np.int64]
IDENTITY = np.arange(32, dtype=np.int64)
WRONG_KEY = IDENTITY // 8 * 8 + (IDENTITY + 1) % 8
_WEIGHTS = np.array([6, 17, 27, 20, 15, 9, 4, 2]) / 100
_POS = np.arange(8)
_BASE = 33**_POS


def _draw(rng: np.random.Generator, count: int, case: str, sizes: Rows) -> Rows:
    rows = rng.integers(32, size=(count, 8), dtype=np.int64)
    if case == "sigil":
        rows = rows % 8 + ((_POS + rows[:, :1] // 8) % 4) * 8
    elif case == "heraldic":
        rows[:, 2::2] = rows[:, :1]
    elif case in ("positive", "shuffle"):
        linked = rng.random((count, 7)) < 0.75
        for i in range(7):
            rows[:, i + 1] = np.where(linked[:, i], (3 * rows[:, i] + 1) % 32, rows[:, i + 1])

    return rows


def preflight(origins: list[Rows]) -> None:
    """Reject parent, crop or transformed overlap before any model fit."""
    for column in range(origins[0].shape[1]):
        seen: set[int] = set()
        for i, partition in enumerate(origins):
            ids = set(partition[:, column].tolist())
            if seen & ids or (i == 2 and len(ids) != len(partition)):
                raise ValueError("source or crop overlap")
            seen.update(ids)


def sample(
    seed: int, n: int, length: int, noise: int, case: str = "positive", alpha: float = 0.1
) -> tuple[Rows, Rows, Rows, dict[str, object]]:
    """Draw reference first. Every attempt is an independent full-length source group."""
    if n <= 0 or length not in range(9) or noise not in (0, 25, 50, 75):
        raise ValueError("invalid sample dimensions or noise")
    if case not in ("positive", "sigil", "heraldic", "shuffle", "decoy") or alpha <= 0:
        raise ValueError("invalid case or smoothing")
    rng = np.random.default_rng(seed)
    decoys = 2048 * noise // 100
    seen_full = np.empty(0, dtype=np.int64)
    seen_crop = np.empty(0, dtype=np.int64)
    rejected: dict[str, int] = {}
    lineage: dict[str, str] = {}
    offset = int(rng.integers(32))
    partitions: list[Rows] = []
    origins: list[Rows] = []
    lengths: dict[str, list[int]] = {}
    quota = np.floor(n * _WEIGHTS).astype(np.int64)
    order = np.argsort(quota - n * _WEIGHTS, kind="stable")
    quota[order[: n - int(quota.sum())]] += 1
    stratify = length == 0 and quota[0] <= 16
    for part, target in enumerate((2048, 256, n)):
        name = ("reference", "tuning", "evaluation")[part]
        chunks: list[Rows] = []
        full_ids: list[Rows] = []
        crop_ids: list[Rows] = []
        remaining = target
        rejected[name] = 0
        for _ in range(32):
            if remaining == 0:
                break
            count = max(64, remaining * 2)
            sizes = (
                np.full(count, length, dtype=np.int64)
                if length
                else rng.choice(_POS + 1, count, p=_WEIGHTS)
            )
            kind = "positive" if part == 0 else case
            if stratify and part == 2:
                sizes = np.repeat(_POS + 1, np.where(quota > 0, quota * 3 + 64, 0))
                count = len(sizes)
            needed = remaining
            full = _draw(rng, count, kind, sizes)
            fid = (full + 1) @ _BASE
            if kind == "shuffle":
                order = np.argsort(rng.random(full.shape) + (sizes[:, None] <= _POS), axis=1)
                full = np.take_along_axis(full, order, axis=1)
            crop = np.where(sizes[:, None] > _POS, full, -1)
            cid = (crop + 1) @ _BASE
            valid = ~np.isin(fid, seen_full) & ~np.isin(cid, seen_crop)
            if stratify:
                bucket = (cid + offset) % 4
                valid &= (sizes != 1) | ((bucket == part) if part < 2 else (bucket >= 2))
            if length in (1, 2):
                # Reserve disjoint support before drawing when the alphabet is scarce.
                bucket = (cid + offset) % 4
                valid &= (bucket < 2) if part == 0 else (bucket == part + 1)
            if part == 2:
                for ids in (fid, cid):
                    candidates = np.flatnonzero(valid)
                    first = np.unique(ids[candidates], return_index=True)[1]
                    valid[:] = False
                    valid[candidates[first]] = True
            take = np.flatnonzero(valid)[:needed]
            if stratify and part == 2:
                take = np.concatenate(
                    [np.flatnonzero(valid & (sizes == i + 1))[:q] for i, q in enumerate(quota)]
                )
                quota -= np.bincount(sizes[take], minlength=9)[1:]
            attempted = int(take.max()) + 1 if len(take) == needed and len(take) else count
            rejected[name] += attempted - len(take)
            chunks.append(crop[take])
            full_ids.append(fid[take])
            crop_ids.append(cid[take])
            remaining -= len(take)
            if part == 2:
                seen_full = np.concatenate((seen_full, fid[take]))
                seen_crop = np.concatenate((seen_crop, cid[take]))
        if remaining and part != 2:
            raise ValueError("insufficient training support")
        source = np.concatenate(full_ids)
        texts = np.concatenate(crop_ids)
        if part != 2:
            seen_full = np.concatenate((seen_full, source))
            seen_crop = np.concatenate((seen_crop, texts))
        pairs = np.column_stack((source, texts)).astype("<i8")
        origins.append(pairs)
        lineage[name] = hashlib.sha256(pairs.tobytes()).hexdigest()
        partitions.append(np.concatenate(chunks))
        if stratify and part == 2:
            permutation = rng.permutation(len(partitions[-1]))
            partitions[-1] = partitions[-1][permutation]
            origins[-1] = origins[-1][permutation]
            lineage[name] = hashlib.sha256(origins[-1].tobytes()).hexdigest()
        sizes = (partitions[-1] >= 0).sum(axis=1)
        lengths[name] = np.bincount(sizes, minlength=9)[1:].tolist()
    if decoys:
        held = np.concatenate(origins[1:])
        pending = rng.permutation(2048)[:decoys]
        rejected["decoy"] = 0
        for _ in range(128):
            replacement = rng.integers(32, size=(len(pending), 8), dtype=np.int64)
            masked = np.where(partitions[0][pending] >= 0, replacement, -1)
            fid = (replacement + 1) @ _BASE
            cid = (masked + 1) @ _BASE
            ok = ~np.isin(fid, held[:, 0]) & ~np.isin(cid, held[:, 1])
            partitions[0][pending[ok]] = masked[ok]
            origins[0][pending[ok]] = np.column_stack((fid[ok], cid[ok]))
            pending = pending[~ok]
            rejected["decoy"] += len(pending)
            if not len(pending):
                break
        else:
            raise ValueError("insufficient length-matched decoy support")
        lineage["reference"] = hashlib.sha256(origins[0].tobytes()).hexdigest()
    preflight(origins)
    return (
        partitions[0],
        partitions[1],
        partitions[2],
        {
            "seed": seed,
            "case": case,
            "length": length,
            "noise": noise,
            "alpha": alpha,
            "decoys": decoys,
            "rejected": rejected,
            "lineage_sha256": lineage,
            "length_counts": lengths,
            "shortfall": n - len(partitions[2]),
            "effective_n": len(partitions[2]),
        },
    )


def losses(reference: Rows, evaluation: Rows, key: Rows, alpha: float = 0.1) -> NDArray[np.float64]:
    """Mean token loss for each group, including the initial token."""
    if not np.isfinite(alpha) or alpha <= 0 or not np.array_equal(np.sort(key), IDENTITY):
        raise ValueError("expected positive smoothing and a permutation")
    for rows in (reference, evaluation):
        if rows.ndim != 2 or rows.shape[1] != 8 or np.any((rows < -1) | (rows >= 32)):
            raise ValueError("expected eight columns of tokens or padding")
        if np.any(rows[:, 0] < 0) or np.any((rows[:, :-1] < 0) & (rows[:, 1:] >= 0)):
            raise ValueError("invalid padding")
    first = np.bincount(reference[:, 0], minlength=32) + alpha
    pairs = reference[:, :-1] * 32 + reference[:, 1:]
    counts = np.bincount(pairs[reference[:, 1:] >= 0], minlength=1024).reshape(32, 32) + alpha
    costs = -np.log2(np.maximum(counts / counts.sum(axis=1, keepdims=True), 1e-6))
    tokens = key[evaluation]
    starts = -np.log2(np.maximum(first[tokens[:, 0]] / first.sum(), 1e-6))
    edges = costs[tokens[:, :-1], tokens[:, 1:]]
    mask = evaluation[:, 1:] >= 0
    result: NDArray[np.float64] = (starts + (edges * mask).sum(1)) / (1 + mask.sum(1))
    return result
