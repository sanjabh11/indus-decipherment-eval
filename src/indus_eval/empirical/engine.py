"""Blind multi-database empirical calibration engine (Ratchet 3B).

Preserves all frozen Ratchet 3A v3 thresholds without post-hoc tuning, fits
vocabularies strictly on reference partitions (no top-31 OOV collapse),
enforces transitive source-group splitting before truncation/noise, and
evaluates UD_Japanese-PUD strictly as a cross-language unrelated decoy.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from ..v3_data import IDENTITY as V3_IDENTITY
from ..v3_data import WRONG_KEY as V3_WRONG_KEY
from ..v3_data import sample as v3_sample
from ..v3_power import decision as v3_decision
from ..v3_power import evaluate as v3_evaluate
from ..v3_stats import online
from .parsers import EmpiricalRecord

_TARGET_WEIGHTS = np.array([6, 17, 27, 20, 15, 9, 4, 2], dtype=np.float64) / 100.0
_M = math.log2(1e6)


@dataclass(frozen=True)
class PartitionedCorpus:
    corpus_id: str
    reference: tuple[EmpiricalRecord, ...]
    tuning: tuple[EmpiricalRecord, ...]
    evaluation: tuple[EmpiricalRecord, ...]
    component_count: int
    largest_component: int


def transitive_split(
    records: tuple[EmpiricalRecord, ...],
    seed: int = 42,
) -> PartitionedCorpus:
    """Group by doc_id and exact full-sequence text strictly before truncation."""
    n = len(records)
    if n == 0:
        raise ValueError("empty empirical corpus")
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    by_doc: dict[str, int] = {}
    doc_tokens: dict[str, list[str]] = {}
    for idx, rec in enumerate(records):
        if rec.doc_id in by_doc:
            union(idx, by_doc[rec.doc_id])
        else:
            by_doc[rec.doc_id] = idx
        doc_tokens.setdefault(rec.doc_id, []).extend(rec.tokens)

    # Also merge distinct doc_ids that have identical full-document text
    by_full_doc: dict[tuple[str, ...], int] = {}
    for doc_id, toks in doc_tokens.items():
        key = tuple(toks)
        idx = by_doc[doc_id]
        if key in by_full_doc:
            union(idx, by_full_doc[key])
        else:
            by_full_doc[key] = idx

    comps: dict[int, list[int]] = {}
    for idx in range(n):
        comps.setdefault(find(idx), []).append(idx)

    ordered_comps = sorted(
        comps.values(),
        key=lambda idxs: (records[idxs[0]].doc_id, records[idxs[0]].line_id),
    )
    rng = np.random.default_rng(seed)
    perm = rng.permutation(len(ordered_comps))
    n_comp = len(ordered_comps)
    n_ref = max(1, round(0.65 * n_comp))
    n_tune = max(1, round(0.10 * n_comp))
    if n_ref + n_tune >= n_comp:
        n_ref = max(1, n_comp - 2)
        n_tune = 1

    ref_recs: list[EmpiricalRecord] = []
    tune_recs: list[EmpiricalRecord] = []
    eval_recs: list[EmpiricalRecord] = []
    for pos, comp_idx in enumerate(perm):
        group = ordered_comps[int(comp_idx)]
        if pos < n_ref:
            ref_recs.extend(records[i] for i in group)
        elif pos < n_ref + n_tune:
            tune_recs.extend(records[i] for i in group)
        else:
            # One canonical representative per independent evaluation component
            eval_recs.append(records[group[0]])

    ref_docs = {r.doc_id for r in ref_recs}
    tune_docs = {r.doc_id for r in tune_recs}
    eval_docs = {r.doc_id for r in eval_recs}
    if (ref_docs & tune_docs) or (ref_docs & eval_docs) or (tune_docs & eval_docs):
        raise ValueError("doc_id overlap across partitions")
    # Drop any tuning/eval line whose exact text collides with reference (or tuning vs eval)
    ref_texts = {r.tokens for r in ref_recs}
    tune_recs = [r for r in tune_recs if r.tokens not in ref_texts]
    tune_texts = {r.tokens for r in tune_recs}
    eval_recs = [r for r in eval_recs if r.tokens not in ref_texts and r.tokens not in tune_texts]

    return PartitionedCorpus(
        corpus_id=records[0].corpus_id,
        reference=tuple(ref_recs),
        tuning=tuple(tune_recs),
        evaluation=tuple(eval_recs),
        component_count=n_comp,
        largest_component=max(len(c) for c in ordered_comps),
    )


def fit_reference_vocabulary(
    reference: tuple[EmpiricalRecord, ...],
) -> dict[str, int]:
    """Fit full vocabulary strictly on the reference partition (no top-31 collapse)."""
    tokens = sorted({tok for rec in reference for tok in rec.tokens})
    return {tok: idx for idx, tok in enumerate(tokens)}


def encode_sequences(
    records: tuple[EmpiricalRecord, ...],
    vocab: dict[str, int],
    *,
    max_len: int | None = None,
) -> tuple[list[NDArray[np.int64]], int, int]:
    """Encode records using reference-fitted vocab + explicit OOV bucket."""
    oov_id = len(vocab)
    encoded: list[NDArray[np.int64]] = []
    total_toks = 0
    oov_toks = 0
    for rec in records:
        toks = rec.tokens[:max_len] if max_len is not None else rec.tokens
        if not toks:
            continue
        ids = np.array([vocab.get(t, oov_id) for t in toks], dtype=np.int64)
        total_toks += len(ids)
        oov_toks += int(np.sum(ids == oov_id))
        encoded.append(ids)
    return encoded, total_toks, oov_toks


def apply_target_truncation(
    records: tuple[EmpiricalRecord, ...],
    seed: int = 42,
) -> tuple[tuple[EmpiricalRecord, ...], float]:
    """Apply frozen v3 target length distribution (mean 3.74) deterministically."""
    n = len(records)
    if n == 0:
        return (), 0.0
    rng = np.random.default_rng(seed)
    lengths = rng.choice(np.arange(1, 9), size=n, p=_TARGET_WEIGHTS)
    truncated = tuple(
        EmpiricalRecord(
            corpus_id=rec.corpus_id,
            doc_id=rec.doc_id,
            line_id=rec.line_id,
            tokens=rec.tokens[: int(cap)],
        )
        for rec, cap in zip(records, lengths, strict=True)
    )
    realized_mean = float(np.mean([len(r.tokens) for r in truncated]))
    return truncated, realized_mean


def _fit_bigram_model(
    ref_seqs: list[NDArray[np.int64]],
    v_total: int,
    alpha: float = 0.1,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Fit initial and transition base-2 NLL tables on reference sequences."""
    first = np.full(v_total, alpha, dtype=np.float64)
    counts = np.full((v_total, v_total), alpha, dtype=np.float64)
    for seq in ref_seqs:
        first[seq[0]] += 1.0
        if len(seq) > 1:
            np.add.at(counts, (seq[:-1], seq[1:]), 1.0)
    start_costs = -np.log2(np.maximum(first / first.sum(), 1e-6))
    row_sums = counts.sum(axis=1, keepdims=True)
    trans_costs = -np.log2(np.maximum(counts / row_sums, 1e-6))
    return start_costs, trans_costs


def _sequence_losses(
    eval_seqs: list[NDArray[np.int64]],
    key: NDArray[np.int64],
    start_costs: NDArray[np.float64],
    trans_costs: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Compute observed NLL and exact expected within-line shuffle NLL per group."""
    obs = np.zeros(len(eval_seqs), dtype=np.float64)
    shuf = np.zeros(len(eval_seqs), dtype=np.float64)
    for i, seq in enumerate(eval_seqs):
        mapped = key[seq]
        length = len(mapped)
        cost = float(start_costs[mapped[0]])
        if length > 1:
            cost += float(trans_costs[mapped[:-1], mapped[1:]].sum())
        obs[i] = cost / length

        # Exact expectation under uniform within-line shuffle (matches v3_power.evaluate)
        s_sum = float(start_costs[mapped].sum())
        if length > 1:
            pair_mat = trans_costs[mapped[:, None], mapped[None, :]]
            pair_sum = float(pair_mat.sum() - np.trace(pair_mat))
        else:
            pair_sum = 0.0
        shuf[i] = (s_sum + pair_sum) / (length**2)
    return obs, shuf


def _comparator_key(vocab_size: int) -> NDArray[np.int64]:
    """Deterministic block-8 rotation over reference vocab, leaving OOV fixed."""
    key = np.arange(vocab_size + 1, dtype=np.int64)
    if vocab_size <= 1:
        return key
    idx = np.arange(vocab_size, dtype=np.int64)
    # Rotate within blocks of 8; handle trailing partial block cleanly
    full_blocks = (vocab_size // 8) * 8
    if full_blocks > 0:
        b = idx[:full_blocks]
        key[:full_blocks] = (b // 8) * 8 + (b + 1) % 8
    rem = vocab_size - full_blocks
    if rem > 1:
        key[full_blocks:vocab_size] = full_blocks + (np.arange(rem) + 1) % rem
    elif rem == 1 and full_blocks >= 8:
        # Swap last element with previous block element so no fixed point remains
        key[vocab_size - 1], key[vocab_size - 2] = key[vocab_size - 2], key[vocab_size - 1]
    return key


def _inject_noise(
    ref_seqs: list[NDArray[np.int64]],
    vocab_size: int,
    noise_pct: int,
    seed: int,
) -> list[NDArray[np.int64]]:
    if noise_pct == 0 or not ref_seqs or vocab_size <= 1:
        return ref_seqs
    rng = np.random.default_rng(seed + noise_pct)
    n_replace = len(ref_seqs) * noise_pct // 100
    chosen = set(rng.permutation(len(ref_seqs))[:n_replace].tolist())
    noisy: list[NDArray[np.int64]] = []
    for idx, seq in enumerate(ref_seqs):
        if idx in chosen:
            noisy.append(rng.integers(0, vocab_size, size=len(seq), dtype=np.int64))
        else:
            noisy.append(seq)
    return noisy


def evaluate_empirical_corpus(
    part: PartitionedCorpus,
    *,
    noise_pct: int = 0,
    truncate_target: bool = True,
    seed: int = 42,
    override_reference: tuple[EmpiricalRecord, ...] | None = None,
    cross_language_decoy: bool = False,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Run blind confirmatory evaluation on a partitioned empirical corpus."""
    ref_source = override_reference if override_reference is not None else part.reference
    vocab = fit_reference_vocabulary(ref_source)
    vocab_size = len(vocab)
    v_total = vocab_size + 1

    ref_seqs, _, _ = encode_sequences(ref_source, vocab)
    ref_seqs = _inject_noise(ref_seqs, vocab_size, noise_pct, seed)
    start_costs, trans_costs = _fit_bigram_model(ref_seqs, v_total, alpha=0.1)

    eval_recs = part.evaluation
    realized_mean_len = float(np.mean([len(r.tokens) for r in eval_recs])) if eval_recs else 0.0
    if truncate_target:
        eval_recs, realized_mean_len = apply_target_truncation(eval_recs, seed=seed)

    if cross_language_decoy:
        # Map unrelated Japanese surface tokens deterministically onto Ur III vocab
        rng = np.random.default_rng(seed + 999)
        decoy_tokens = sorted({tok for r in eval_recs for tok in r.tokens})
        perm_targets = rng.integers(0, max(1, vocab_size), size=len(decoy_tokens), dtype=np.int64)
        decoy_map = {tok: int(perm_targets[i]) for i, tok in enumerate(decoy_tokens)}
        eval_seqs = [
            np.array([decoy_map[t] for t in r.tokens], dtype=np.int64)
            for r in eval_recs
            if r.tokens
        ]
        total_eval_toks = sum(len(s) for s in eval_seqs)
        oov_eval_toks = 0
        cand_key = np.arange(v_total, dtype=np.int64)
        rng_perm = np.random.default_rng(seed + 1001)
        cand_key[:vocab_size] = rng_perm.permutation(vocab_size)
        comp_key = _comparator_key(vocab_size)
    else:
        eval_seqs, total_eval_toks, oov_eval_toks = encode_sequences(eval_recs, vocab)
        cand_key = np.arange(v_total, dtype=np.int64)
        comp_key = _comparator_key(vocab_size)

    obs, shuf = _sequence_losses(eval_seqs, cand_key, start_costs, trans_costs)
    comp_obs, _ = _sequence_losses(eval_seqs, comp_key, start_costs, trans_costs)
    diffs = np.clip(comp_obs - obs, -_M, _M)
    dec = v3_decision(diffs, seed=seed)
    order_adv = float(np.mean(shuf - obs)) if len(obs) else None
    if dec["status"] == "supported" and (order_adv is None or order_adv < 0.35):
        dec["status"] = "unsupported"
    dec["order_advantage"] = order_adv
    dec["vocab_size"] = vocab_size
    dec["oov_rate"] = round(oov_eval_toks / total_eval_toks, 6) if total_eval_toks else 0.0
    dec["realized_mean_length"] = round(realized_mean_len, 4)
    dec["components"] = part.component_count
    dec["largest_component"] = part.largest_component
    dec["noise_pct"] = noise_pct
    dec["truncated"] = truncate_target
    dec["calibration_role"] = (
        "cross_language_unrelated_decoy"
        if cross_language_decoy
        else "oracle_gold_known_positive"
    )

    # Emit compact per-sign/token evidence for top 32 reference tokens (for sign_evidence.jsonl)
    inv_vocab = {idx: tok for tok, idx in vocab.items()}
    token_groups: dict[int, list[int]] = {}
    for g_idx, seq in enumerate(eval_seqs):
        for tok_id in set(seq.tolist()):
            token_groups.setdefault(tok_id, []).append(g_idx)
    top_ids = sorted(token_groups, key=lambda tid: (-len(token_groups[tid]), tid))[:32]
    sign_rows: list[dict[str, Any]] = []
    for tid in top_ids:
        g_list = token_groups[tid]
        label = inv_vocab.get(tid, "<OOV>")
        sign_rows.append(
            {
                "case": f"{part.corpus_id}_n{noise_pct}",
                "corpus_id": part.corpus_id,
                "sign": label,
                "groups": len(g_list),
                "mean_group_advantage": round(float(np.mean(diffs[g_list])), 6),
                "abstention_reason": None if len(g_list) >= 5 else "low_support",
            }
        )
    return dec, sign_rows


def run_empirical_search_overfit(
    part: PartitionedCorpus,
    vocab: dict[str, int],
    *,
    seed: int = 42,
    cross_language_decoy: bool = False,
) -> dict[str, Any]:
    """Bounded B=[10, 100, 1000] tuning-only swap attack under online e-BH."""
    vocab_size = len(vocab)
    v_total = vocab_size + 1
    ref_seqs, _, _ = encode_sequences(part.reference, vocab)
    start_costs, trans_costs = _fit_bigram_model(ref_seqs, v_total, alpha=0.1)

    if cross_language_decoy:
        rng_map = np.random.default_rng(seed + 999)
        all_recs = part.tuning + part.evaluation
        decoy_toks = sorted({t for r in all_recs for t in r.tokens})
        targets = rng_map.integers(0, max(1, vocab_size), size=len(decoy_toks), dtype=np.int64)
        dmap = {t: int(targets[i]) for i, t in enumerate(decoy_toks)}
        tune_seqs = [np.array([dmap[t] for t in r.tokens], dtype=np.int64) for r in part.tuning]
        eval_seqs = [np.array([dmap[t] for t in r.tokens], dtype=np.int64) for r in part.evaluation]
    else:
        tune_seqs, _, _ = encode_sequences(part.tuning, vocab)
        eval_seqs, _, _ = encode_sequences(part.evaluation, vocab)

    rng = np.random.default_rng(seed)
    best = np.arange(v_total, dtype=np.int64)
    if cross_language_decoy and vocab_size > 1:
        best[:vocab_size] = rng.permutation(vocab_size)
    base_tune = float(_sequence_losses(tune_seqs, best, start_costs, trans_costs)[0].mean())
    best_score = base_tune
    winners: list[tuple[int, NDArray[np.int64], float]] = []
    seen = {hashlib.sha256(best.tobytes()).digest()}

    for b in range(1, 1001):
        proposal = best.copy()
        if vocab_size >= 2:
            i, j = rng.choice(vocab_size, 2, replace=False)
            proposal[i], proposal[j] = proposal[j], proposal[i]
        h = hashlib.sha256(proposal.tobytes()).digest()
        if h not in seen:
            seen.add(h)
            val = float(_sequence_losses(tune_seqs, proposal, start_costs, trans_costs)[0].mean())
            if val < best_score:
                best_score = val
                best = proposal
        if b in (10, 100, 1000):
            winners.append((b, best.copy(), base_tune - best_score))

    comp_key = _comparator_key(vocab_size)
    comp_eval, _ = _sequence_losses(eval_seqs, comp_key, start_costs, trans_costs)
    curve: list[dict[str, Any]] = []
    evidence: list[float] = []
    for sub_idx, (budget, key, tune_gain) in enumerate(winners, 1):
        obs, shuf = _sequence_losses(eval_seqs, key, start_costs, trans_costs)
        diffs = np.clip(comp_eval - obs, -_M, _M)
        dec = v3_decision(diffs, seed=seed)
        order_adv = float(np.mean(shuf - obs)) if len(obs) else None
        if dec["status"] == "supported" and (order_adv is None or order_adv < 0.35):
            dec["status"] = "unsupported"
        dec["order_advantage"] = order_adv
        dec["budget"] = budget
        dec["submission"] = sub_idx
        dec["tuning_gain"] = round(tune_gain, 6)
        curve.append(dec)
        passed_gate = dec["bca"] and dec["bca"][0] > 0.25 and (order_adv or 0) >= 0.35
        e_val = dec["e"] if passed_gate else 0.0
        evidence.append(float(e_val or 0.0))

    rejected = online(evidence)
    for idx, row in enumerate(curve):
        row["online_rejected"] = idx in rejected
    return {
        "curve": curve,
        "false_positives": len(rejected),
    }


def run_synthetic_controls(seed: int = 42) -> tuple[dict[str, Any], bool]:
    """Run frozen v3 synthetic controls, sparse boundary, and mutation receipt."""
    controls: dict[str, Any] = {}
    for name in ("positive", "matched_wrong", "sigil", "heraldic", "shuffle", "decoy"):
        ref, _, x, _ = v3_sample(
            seed, 256, 0, 0, "positive" if name == "matched_wrong" else name
        )
        key, other = (
            (V3_WRONG_KEY, V3_IDENTITY) if name == "matched_wrong" else (V3_IDENTITY, V3_WRONG_KEY)
        )
        controls[name] = v3_evaluate(ref, x, key, other, seed=seed)
    ref_sp, _, x_sp, _ = v3_sample(seed, 256, 1, 75, "positive")
    controls["sparse_boundary"] = v3_evaluate(ref_sp, x_sp, V3_IDENTITY, V3_WRONG_KEY, seed=seed)
    breaks_result = (
        controls["positive"]["status"] == "supported"
        and controls["matched_wrong"]["status"] == "unsupported"
    )
    return controls, breaks_result
