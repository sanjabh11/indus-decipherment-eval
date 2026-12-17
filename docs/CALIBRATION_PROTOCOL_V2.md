# Calibration Protocol v2 Candidate

## Scope and proof boundary

Protocol v2 is a closed, offline, synthetic calibration harness. It does not ingest
real corpora, score published Indus keys, enable external adapters, use the network,
or support any claim about the actual Indus script. The registry and protocol-manifest
hashes are local integrity receipts for a frozen candidate protocol; they are not
independent external preregistration.

`registry/registry_v1.yaml` and the legacy `audit-synthetic` command are preserved
as the Phase 0 baseline. Revised acceptance uses `registry/registry_v2.yaml` and the
separate `audit-calibration` command.

## Freeze and conformance mechanism

`registry/registry_v2.yaml` is the human-readable protocol contract. Its SHA-256
sidecar is verified before the registry is loaded. `registry/protocol_manifest_v2.json`
is the machine-checkable implementation receipt. Before any v2 scoring, the runner:

1. verifies the protocol manifest sidecar;
2. rebuilds the canonical manifest from live source, locked dependencies, plaintext
   partitions, serialized keys, language-model constants, case order, and artifact rows;
3. requires byte equality with `registry/protocol_manifest_v2.json`;
4. verifies registry/fixture conformance and zero exact plaintext-partition overlap.

The manifest includes the SHA-256 of `registry/registry_v2.yaml`, `uv.lock`,
`.python-version`, `pyproject.toml`, the implementation and acceptance-test source
files, both frozen key mappings, every
plaintext form plus its partition and frequency weight, language-model
hyperparameters, case order, artifact row counts, and canonical artifact digests.
Including test source is intentional: the acceptance evidence and implementation are
frozen as one local review bundle. This is tamper evidence, not independent
preregistration.

## Frozen protocol

The v2 registry freezes:

- seed `42` and the Python 3.11 local execution contract;
- deterministic reference/tuning/evaluation plaintext partitioning over 162
  compatibility-constrained forms: 66 reference, 32 tuning, and 64 evaluation forms.
  Assignment is round-robin over sorted forms, not stratification. The holdout is an
  exact-form holdout, not a template-family or edit-neighborhood holdout; near-neighbor
  overlap diagnostics are reported rather than hidden;
- zero exact overlap across reference, tuning, and evaluation wherever those partitions
  are used. The tuning partition is reserved and is not used for fixed-key acceptance
  scoring;
- a correct injective substitution key and a matched wrong key using the same sign
  inventory, token vocabulary, full coverage, broad positional-class information,
  and scoring budget. The matched wrong key is a fixed no-fixed-point rotation inside
  each positional class; it is a matched control, not a hardest adversarial wrong key;
- compatibility-constrained positional plaintext templates. The enumeration is not a
  Cartesian product of all positional classes: if every within-class permutation
  remained valid, correct-key identification would reduce to small frequency accidents.
  Optional bridges may occur before, after, or on both sides of the core, allowing
  forms of length 3–5;
- all 64 distinct evaluation forms in the positive control. Each form is triplicated
  inside one independent mould family, producing 192 clean witness rows and 64
  independent mould/source groups. Frequency weights affect reference replication only;
  they do not select or weight evaluation rows. Two additional damaged rows are
  quarantined and their exact-text witness relations are preserved;
- transitive source groups formed from artifact identity, known mould family, and
  exact normalized text before deduplication, cropping, shuffling, or scoring
  transformations. Exact-text canonicalization occurs only after those grouping edges
  exist, and duplicate witness counts remain explicit;
- explicit-fold validation: mixed assignments, out-of-range IDs, partial assignments,
  artifact/mould/exact-text overlap, and connected-group overlap fail closed before
  scoring or artifact creation. Valid explicit assignments are honored rather than
  silently replaced. Audit-wide preflight constructs transitive source groups and
  strict fold assignments for every case, including implicit-only cases, before any
  case is scored;
- sequence order scored with the smoothed positional/bigram mixture model. Each row
  first receives a mean bits-per-token value; corpus-level order and comparative scores
  are unweighted means of those per-row means across canonical deduplicated rows;
- a within-text shuffle null with 1,000 draws and plus-one correction, so the minimum
  resolvable p-value is 1/1001. Monte-Carlo binomial standard error is reported;
- a 512-draw source-group clustered percentile bootstrap for comparator-minus-candidate
  uncertainty. Positive values therefore favor the candidate. It is diagnostic only and
  is not a frozen verdict gate;
- deterministic simulated-annealing key induction with 4,800 iterations as a
  diagnostic identifiability probe. Exact sign-token agreement is reported without
  permutation alignment because the synthetic token labels are canonical. The report
  also includes frequency-seeded initialization agreement, the optimizer's delta over
  that initialization, and induced-fold-key recovery against gold where a gold key
  exists. These are diagnostics only, not correctness gates and not evidence of
  practical decipherment;
- thresholds, insufficiency criteria, comparator reporting, structured-negative
  construction rules, and Markdown/HTML/JSON audit-card formats.

Missing mould or site metadata is never invented. A blank site is valid missing
metadata end-to-end rather than being replaced with a fallback label. Object type and
field motif must be consistently nonblank in both the hierarchical and flattened
schemas. Unknown mould labels do not create grouping evidence. Site slicing is
descriptive only, is not a mould fallback, and is not a verdict gate. Mixed-site source
groups and missing-site rows are excluded from the relevant site slice and counted.

## Decision semantics

Reported evidence is split into structural predictability, mapping recovery,
comparative evidence, and evidence sufficiency. Coverage, exact gold sign-to-token
recovery, comparator identity/effect, source-group counts, duplicate witnesses,
quarantine counts, seed, null resolution, and uncertainty diagnostics are separate
fields rather than a single opaque score.

The decision is deliberately ternary:

- `fixed_key_positive_control_passed` — all frozen fixed-key evidence gates pass;
- `fixed_key_positive_control_not_supported` — evidence is sufficient but at least one
  required dimension fails, or a valid gold mapping/named comparator is absent by
  construction;
- `inconclusive` — effective groups, canonical rows, mapping denominator, cross-fold
  overlap, or decisive comparator separation are inadequate to distinguish the candidate
  honestly. A fold pair has sufficient overlap only when at least two observed signs are
  shared; when no fold pair meets that rule, cross-fold agreement is an explicit null
  rather than a fake zero and the case is inconclusive. Induced-key gold recovery is
  likewise null rather than zero when no induced fold key overlaps the gold mapping.

The comparator reporting floor has an explicit signed, decisive-only rule. A
nonnegative candidate-versus-comparator effect below 0.10 bits/token causes abstention
only when every non-comparator gate passes; in that situation the comparative dimension
is the reason support cannot be decided. A negative effect is evidence against the
candidate and never triggers comparator-floor abstention. If any non-comparator gate
fails, the case is not-supported rather than being masked by comparator ambiguity.
Zero separation is nonnegative for this rule. The card reports both the signed and
absolute magnitude diagnostics plus whether this rule actually triggered abstention.

Gold recovery in oracle-fixed correct-key cases is a vacuous self-comparison when the
candidate and gold keys are identical. It remains part of the frozen fixed-key control
contract, but the card marks it as non-independent mapping evidence. Induced-fold-key
recovery against gold is separately diagnostic and is not a gate.

If every witness row is quarantined, no clean primary rows exist. Structural, comparative,
and key-induction statistics are then explicitly non-computable null fields rather than
fake zero scores, and the case returns `inconclusive` through the ordinary row/group
insufficiency rules.

For structured negatives, absent gold mappings and absent named comparators are
construction gates, not hidden zero scores. Their control keys are frequency-fitted
to the canonical deduplicated rows being scored; this deliberately makes them strong
fixed decoys, not independent key-induction evidence. Within-shuffle rows preserve row sign multisets
but must be deranged position-by-position when a derangement exists. Structured negatives
therefore cannot pass by construction and are not population false-positive-rate probes;
their useful information is the reported structural and key-stability behavior. Their
effective source-group counts are lower than raw row counts because rows are deliberately
linked in mould/source groups; the SIGIL-like case additionally has substantial exact-text
duplication. The machine-readable card reports canonical-row and effective-group
denominators separately. Raw witness row lengths are matched before deduplication, but
canonical deduplicated length distributions are not exactly matched in duplicate-heavy
controls; that residual mismatch is a disclosed matching limitation.

A structurally stable wrong mapping remains wrong. Shuffle significance or entropy-like
structure alone cannot establish a correct reading. No population false-positive rate
is claimed from these few synthetic controls.

## Mutation receipt

The mutation receipt is single-variable: replace the positive case's correct candidate
key with the matched wrong key while holding the same artifact rows and the same
comparator identity fixed. The receipt reports artifact-row equality, comparator
identity, coverage equality, sign-inventory equality, token-vocabulary equality,
no-fixed-point mutation status, the correct verdict, the mutated verdict, and the
separate paired comparator-reversed ladder-case verdict. Because the positive case already uses
the matched wrong key as its comparator, this mutation makes candidate and comparator
identical. The mutated run also loses gold-key recovery, so the controlled ternary verdict
is `fixed_key_positive_control_not_supported`; this is not an affirmative negative reading
about any real claim. `breaks_result` means only that the mutated run no longer passes the
positive-control gate. Artifact/comparator/coverage equality fields are construction
checks created by the mutation itself, not independent pipeline-sensitivity evidence.
The paired matched-wrong case is the more informative specificity control because it
reverses candidate and comparator identities rather than making them identical.

## Comparator-effect decomposition diagnostic

The matched wrong key is positional-class-matched, but the raw comparative NLL effect is
not pure grammar evidence. Compatibility constraints and frequency weights make some
tokens intrinsically more frequent within a class, so correct-versus-wrong separation can
arise from frequency or positional fit even when sequential order is destroyed. The audit
card therefore reports the within-shuffle correct-key comparative effect as a
non-sequential reference alongside the positive-case raw effect and their heuristic
difference. This subtraction is not an exact additive causal decomposition and is not a
gate; it is a scale check that prevents the raw comparator number from being over-read as
pure order/grammar discrimination.

## Freeze and inference limitations

The registry statements `immutable_after_preregistration` and
`threshold_tuning_after_acceptance_allowed` are unenforced process commitments. Local
hashes can detect drift in this checkout, but they cannot prove that the operator did not
edit and regenerate the receipt, and they cannot substitute for external anchoring before
acceptance execution. The manifest is generated by the same implementation it constrains;
it is strong tamper evidence for review, not independent validation.

The smoothed bigram component gives unseen closer-initial bigrams uniform smoothing
probability because closers are word-final in training data. This can leniently score
some impossible shuffled or wrong-key continuations. It is a known second-order smoothing
artifact, not a threshold input that should be retuned post hoc.

## Exploratory-run disclosure

The following pre-freeze development evidence is exploratory and must not be described
as independent validation:

- prior v1 optimizer and threshold exploration, including the preserved 4,800-iteration
  v1 budget;
- v2 generator probes that compared frequency-ordered selection of 48 evaluation forms
  with the final all-64-form design;
- grouped-replication probes comparing 32 mould groups with the final one-form-per-
  independent-mould design;
- bootstrap probes showing a positive comparative point effect near the frozen 0.25-bit
  threshold with a diagnostic interval extending below that threshold;
- optimizer probes at 2,400, 4,800, and 9,600 iterations. The frozen 4,800 budget was
  retained because it matched the prior v1 budget and separated positive from structured
  negative identifiability better than 2,400; 9,600 did not improve positive agreement
  in the probe;
- a post-4,800-iteration/1,000-shuffle smoke run predating the canonical-row control-key
  fitting correction and witness-input coverage diagnostics. That smoke run was used only
  to detect implementation defects, not to tune any threshold;
- the structured-negative control-key fitting correction from witness rows to canonical
  exact-text rows and the later addition of witness-input coverage diagnostics;
- repeated implementation-development CLI runs before the final freeze;
- adversarial-review corrections to mutation-receipt semantics, comparator-floor
  precedence/sign handling, all-quarantined-input abstention, uncertainty reporting,
  oracle-gold vacuity disclosure, and induced-key diagnostics before the final freeze;
- split/provenance-review corrections to audit-wide implicit-group preflight,
  hierarchical/flattened schema closure, the implementation freeze boundary, v1 golden
  receipt coverage, and no-gold-overlap null regression coverage. These corrections
  occurred after an intermediate freeze receipt; the final freeze chain was therefore
  formally re-baselined once after edits were serialized. Intermediate review hashes are
  superseded development receipts, not acceptance evidence.

Because these design probes were outcome-informed, the local hash freeze is a review
receipt only. No v2 threshold may be tuned after the frozen acceptance run and then
represented as an untouched holdout. Any later exploratory seed or code change must be
labeled exploratory rather than acceptance evidence.
