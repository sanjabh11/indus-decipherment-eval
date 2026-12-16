# Isolated Synthetic Milestone Contract

## Scope

This milestone is a closed-world harness smoke test. It proves that the evaluation
pipeline can distinguish a planted synthetic linguistic cipher from three synthetic
negative controls and that adversarial fold leakage stops execution before scoring.

It does **not** ingest real corpora, score published Indus keys, enable external
adapters, or support scientific claims about the Indus script.

## Four scored cases

1. `planted_cipher_positive` — deterministic synthetic language plaintext encrypted
   with a fixed one-to-one substitution cipher and evaluated with the correct key.
2. `synthetic_sigil_negative` — compositional non-linguistic slot system evaluated
   with a frequency-rank decoy linguistic key.
3. `heraldic_negative` — heraldic/emblematic slot sequences evaluated with a decoy key.
4. `within_shuffle_negative` — planted-cipher sign multisets with order destroyed by
   deterministic within-text shuffles, evaluated with the correct key.

## Key-stability metric

The positive fixture uses an injective substitution cipher. Cross-fold key stability
is therefore measured as exact agreement on canonical synthetic readings for signs
observed in both compared folds. It deliberately does not use permutation alignment:
`va` and `sa` are meaningful synthetic readings, not exchangeable cluster labels.
Partition-level ARI/NMI is excluded for this milestone because an injective key makes
every sign a singleton cluster, which renders those partition scores degenerate.

## Fail-closed leakage probe

`leakage_probe` is never a scored Audit Card row. It supplies explicit adversarial
fold assignments in which one mould family appears in two folds. The validator must
raise `LeakageError` before any scoring or audit artifact is written.

## Deterministic output contract

For fixed input code, registry, and seed 42, the JSON/Markdown/HTML card bytes and
`manifest.json` bundle digest are identical across output directories. Runtime
timestamps and host paths are excluded by design.
