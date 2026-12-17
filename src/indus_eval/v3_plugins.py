"""Descriptive synthetic diagnostics only. No plugin participates in a verdict."""

from functools import cache

import numpy as np
from numpy.typing import NDArray

from indus_eval.v3_data import Rows

# Index is the synthetic token ID. These assignments carry no historical claim.
IPA = tuple("pbtdkɡmnŋfvszʃʒhrljwaeiouəɛɔɪʊθð")  # noqa: RUF001 - IPA symbols
Report = dict[str, object]


@cache
def _features() -> Rows | None:
    try:
        from panphon import FeatureTable  # type: ignore[import-untyped]

        table = FeatureTable()
        if not all(table.seg_known(token) for token in IPA):
            return None
        return np.asarray(
            [table.word_to_vector_list(t, numeric=True)[0] for t in IPA], dtype=np.int64
        )
    except (ImportError, OSError, KeyError, ValueError, IndexError):
        return None


def _ipa(x: Rows) -> Report:
    valid = x[:, 1:] >= 0
    features = _features()
    if features is None or not valid.any():
        return {"status": "abstain", "reason": "missing features or no adjacent pairs"}
    left = features[x[:, :-1][valid]]
    right = features[x[:, 1:][valid]]
    return {
        "status": "diagnostic",
        "feature_set": "spe+",
        "tokens": len(IPA),
        "synthetic_ipa": list(IPA),
        "features": features.shape[1],
        "mean_adjacent_distance": float(np.mean(left != right)),
    }


def _allograph(x: Rows) -> Report:
    """Flip one stroke of a toy five-bit glyph at one sampled position per group."""
    try:
        import networkx as nx  # type: ignore[import-untyped]
    except ImportError:
        return {"status": "abstain", "reason": "networkx unavailable"}

    rng = np.random.default_rng(42)
    base_graph = nx.hypercube_graph(5)
    perturbed = x.copy()
    positions = rng.integers((x >= 0).sum(axis=1))
    perturbed[np.arange(len(x)), positions] ^= 1 << rng.integers(5, size=len(x))
    sweep = []
    for fraction in (0.1, 0.25, 0.5):
        # Split selected occurrences into new variant IDs. Merge adjacent
        # hypercube vertices by erasing their least significant stroke.
        chosen = (x >= 0) & (rng.random(x.shape) < fraction)
        split = np.where(chosen, x + 32, x)
        merge = np.where(chosen, x & ~1, x)
        graph = base_graph.copy()
        for node in list(base_graph.nodes):
            code = sum(bit << idx for idx, bit in enumerate(node))
            if np.any(split == code + 32):
                graph.add_edge(node, (code + 32,))
            if code & 1 and np.any((x == code) & chosen):
                target = tuple(((code & ~1) >> idx) & 1 for idx in range(5))
                if graph.has_node(node) and graph.has_node(target) and node != target:
                    graph = nx.contracted_nodes(graph, target, node, self_loops=False)
        sweep.append(
            {
                "fraction": fraction,
                "split_inventory": len(np.unique(split[split >= 0])),
                "merged_texts_lost": len(x) - len(np.unique(merge, axis=0)),
                "graph_nodes": graph.number_of_nodes(),
                "graph_edges": graph.number_of_edges(),
            }
        )
    return {
        "status": "diagnostic",
        "split_merge_sweep": sweep,
        "graph": "five-bit hypercube",
        "graph_nodes": base_graph.number_of_nodes(),
        "graph_edges": base_graph.number_of_edges(),
        "seed": 42,
        "perturbed_groups": int(np.any(x != perturbed, axis=1).sum()),
        "unique_texts_lost": len(x) - len(np.unique(perturbed, axis=0)),
    }


def conditional_bits(text: Rows, motif: Rows, strata: Rows) -> float:
    """Empirical discrete I(text;motif | stratum) in bits per source group."""

    def counts(*columns: Rows) -> NDArray[np.int64]:
        _, inverse, frequency = np.unique(
            np.column_stack(columns), axis=0, return_inverse=True, return_counts=True
        )
        return np.asarray(frequency[inverse.reshape(-1)], dtype=np.int64)

    numerator = counts(text, motif, strata) * counts(strata)
    denominator = counts(text, strata) * counts(motif, strata)
    return float(np.mean(np.log2(numerator / denominator)))


def _cmi(x: Rows) -> Report:
    """Random synthetic metadata is assigned once per canonical source group."""
    rng = np.random.default_rng(42)
    site, object_type, motif = rng.integers(2, size=(3, len(x)), dtype=np.int64)
    strata = site * 2 + object_type
    text = x[:, 0] % 2
    blocks = [np.flatnonzero(strata == i) for i in range(4)]
    if any(len(b) < 2 or not np.ptp(motif[b]) or not np.ptp(text[b]) for b in blocks):
        return {"status": "abstain", "reason": "insufficient within-stratum variation"}
    observed = conditional_bits(text, motif, strata)
    draws = 255
    exceed = 0
    shuffled = motif.copy()
    for _ in range(draws):
        for block in blocks:
            shuffled[block] = rng.permutation(motif[block])
        exceed += conditional_bits(text, shuffled, strata) >= observed
    return {
        "status": "diagnostic",
        "groups": len(x),
        "seed": 42,
        "draws": draws,
        "text_features": "first token parity",
        "conditioned_on": ["object_type", "site"],
        "target": "synthetic field_motif",
        "bits": observed,
        "permutation_p": (exceed + 1) / (draws + 1),
    }


def diagnostics(x: Rows) -> dict[str, Report]:
    """Input is v3_data evaluation output, one independent mould per source row."""
    if (
        x.ndim != 2
        or x.shape[1] != 8
        or x.dtype.kind != "i"
        or np.any((x < -1) | (x >= 32))
        or np.any(x[:, 0] < 0)
        or np.any((x[:, :-1] < 0) & (x[:, 1:] >= 0))
    ):
        raise ValueError("invalid synthetic evaluation rows")
    groups = np.unique(x, axis=0)
    if len(groups) < 32:
        return {
            k: {"status": "abstain", "reason": "fewer than 32 groups"}
            for k in ("ipa", "allograph", "cmi")
        }
    return {"ipa": _ipa(groups), "allograph": _allograph(groups), "cmi": _cmi(groups)}
