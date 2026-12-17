# Phase 3 Empirical-Control Feasibility Packet

## Scope and evidence boundary

This packet is metadata-only. No corpus zip, Text-Fabric feature file, DĀMOS record,
EpiDoc export, or other inscription content was downloaded, ingested, redistributed,
or scored. No external adapter was enabled and no corpus owner was contacted. The
purpose is to decide whether either candidate source is ready for a future gated
empirical positive control, not to execute that control.

Public metadata was checked on 2026-12-16. Because web pages and rolling database
interfaces can change, every future ingestion run must re-check the exact pinned
artifact, license text, file-level notices, and content hash at that time.

## Bottom-line feasibility decision

**Neither source is ready for a rights-cleared, adequately powered empirical-control
ingestion as specified.**

- The pinned Copenhagen Ugaritic release has a material license conflict and, in its
  pinned KTU 1.1–1.6 scope, does not establish enough independent source groups for a
  meaningful holdout. Later Ugaritic releases must not be silently substituted for
  the pinned record.
- DĀMOS has much greater potential statistical power, but it is a rolling online
  database rather than an immutable pinned corpus release; its content license is
  CC BY-NC-SA 4.0 rather than CC BY, upstream rights notices require review, and
  answer-key circularity must be designed around explicitly.

This is not a judgment that either resource is unusable in all circumstances. It is a
conclusion that neither satisfies this benchmark's current gate without further
rights, versioning, alignment, and power evidence.

## Pinned Copenhagen Ugaritic release

### Exact pinned artifact and attribution

| Field | Metadata observed |
|---|---|
| Zenodo record | `10695312` |
| DOI | `10.5281/zenodo.10695312` |
| Title | `DT-UCPH/cuc: First release of Ugaritic data` |
| Version | `v0.1.7` |
| Publication date | 2024-02-23 |
| Resource type | Dataset |
| Listed file | `DT-UCPH/cuc-v0.1.7.zip` |
| Listed file size | 400,335 bytes |
| Listed checksum | `md5:9b440d70e304eb1bed8bcd90159cb1f1` |
| Creators | Christian Canu Højgaard (Fjellhaug International University College); Martijn Naaijer (`https://github.com/etcbc`); Tania Notarius (University of the Free State) |
| Zenodo license metadata | `cc-by-4.0` |
| GitHub relation | `https://github.com/DT-UCPH/cuc/tree/v0.1.7` |

The repository tree metadata at tag `v0.1.7` shows versioned Text-Fabric feature
files under `tf/0.1.7/`, including `tablet`, `column`, `line`, `sign`, `usign`,
`g_cons`, `trailer`, `emen`, `cert`, `cont`, and `alt`. Only filenames and public
metadata were inspected; feature contents were not read.

### Rights and upstream notices

There is a material license inconsistency:

- the Zenodo record metadata for pinned record `10695312` says **CC BY 4.0**;
- the GitHub license API for the repository reports `Other` / `NOASSERTION`;
- the README at tag `v0.1.7` displays a **CC BY-NC 4.0** badge;
- the version list shows later release `v0.2.8` as **CC BY-NC 4.0**, while several
  other later releases are marked **CC BY 4.0**. Those later releases are not the
  pinned artifact and cannot be conflated with it.

Because the actual zip was not opened, file-level license/readme notices inside the
pinned release remain unverified. Before any ingestion or redistribution, the rights
gate must reconcile the Zenodo license metadata with the tagged README badge and any
file-level notices. If they cannot be reconciled conservatively, the pinned release
must not be used.

### Alignment and damaged-text feasibility

Potentially useful metadata fields exist:

- `tablet`, `column`, and `line` may provide source-group hierarchy;
- `sign` is described as a Latin-script letter and `usign` is present in the file
  tree, suggesting a possible sign-level representation;
- `g_cons` provides a consonantal representation of each word in Latin script;
- `trailer` represents spacing or word-divider information;
- `emen` marks emendations such as reconstructed, missing, excised, or redundant
  signs;
- `cert` marks sign-level certainty corresponding to KTU italics;
- `cont` marks continuation across lines;
- `alt` marks alternative readings.

This is a promising metadata surface, but exact semantics, node types, alignment
between signs and words, and the treatment of missing or alternative readings are
unverified because the corpus files were not opened. No adapter design should be
accepted until a small schema-only fixture audit demonstrates exact sign-to-reading
alignment and damaged-sign handling.

### Independent groups and power

The pinned release is described as covering KTU 1.1–1.6. Six text identifiers are not
six adequately powered independent test groups. Lines within a composition, column,
and tablet are dependent; they cannot be treated as independent inscriptions merely
because they are separate rows. Exact counts of tablets, columns, lines, complete
lines, damaged lines, and usable distinct sign sequences remain unverified.

A holdout built by random line rows would be invalid. A grouped holdout by text or
tablet would have very few independent groups and would risk high variance and
structural leakage. Therefore the pinned release does **not** currently establish
adequate holdout power.

## DĀMOS

### Exact source identity and attribution

| Field | Metadata observed |
|---|---|
| Resource | DĀMOS — Database of Mycenaean at Oslo |
| URL | `https://damos.hf.uio.no/` |
| Maintainer/contact shown | Federico Aurora |
| Content license | CC BY-NC-SA 4.0 |
| Software license | GPL-3.0 |
| Requested citation | Aurora 2015, `DAMOS (Database of Mycenaean at Oslo). Annotating a fragmentarily attested language`, DOI `10.1016/j.sbspro.2015.07.415` |
| Versioning | rolling “current online version”; no immutable corpus release hash or versioned data artifact was established from the reviewed metadata |

The official content page says the corpus contains “something less than 6000”
documents, many brief or fragmentary. A third-party project page claims roughly
5,900 API-accessible tablets, but that count was not treated as authoritative. The
official news page shows continuing updates, including edition incorporation and new
tablet additions, confirming that the online resource is rolling rather than frozen.

### Rights and upstream notices

DĀMOS content is **CC BY-NC-SA 4.0**, not CC BY. That has two consequences:

1. NonCommercial use may be possible in a research-only local setting, but it is not
   automatically compatible with every benchmark distribution model.
2. ShareAlike and attribution obligations must be propagated, and redistribution of
   derived corpus artifacts requires a separate rights review.

The database documentation also identifies upstream/provenance dependencies that need
review before reuse, including TITUS draft files, Richard Firth find-spot data,
José L. Melena/KT6 material, museum inventory data, and the specific editions listed
for each document. Document-level notes may carry different provenance. File-level or
record-level rights cannot be assumed uniform.

A 2025 paper by Aurora, Nedić, Nesøen, and Haug,
`Exporting Mycenaean: From a Relational Database to EpiDoc XML files (and back again?)`,
DOI `10.5617/dhnbpub.12295`, documents an EpiDoc-TEI export function. The paper
itself is CC BY 4.0, but that paper license must not be confused with the DĀMOS
content license, which remains CC BY-NC-SA 4.0. Bulk export availability, export
scope, rate limits, exact XML field semantics, and per-record licenses were not
verified.

### Alignment and damaged-text feasibility

DĀMOS is an annotated corpus of published Mycenaean Linear B texts. Metadata pages
state that:

- transliterations follow CIPEM conventions;
- epigraphical and contextual information is tagged;
- morphology and syntax are manually annotated;
- multiple competing analyses and uncertainty can be represented;
- joins, changed document numbers, lost tablets, and revised readings are tracked;
- text, notes, metadata, and basic bibliography are exposed in the online interface.

This is rich provenance metadata, but it is not yet a verified sign-to-reading
alignment contract for this benchmark. A future schema-only audit must determine
whether syllabogram sequences can be reconstructed without silently using modern
word segmentation, translations, morphological analyses, or the gold reading key as
input features.

Damaged and uncertain text handling is potentially feasible through CIPEM markup and
recorded competing analyses, but exact machine-readable conventions and coverage are
unverified. Incomplete/uncertain signs must be quarantined or represented explicitly,
never silently corrected using the answer key.

### Independent groups and power

DĀMOS is the only one of the two sources with plausible tablet-level statistical
power: thousands of documents across multiple sites, scribal hands, series, and
chronological contexts. However, many tablets are brief or fragmentary, joins and
quasi-joins create dependence, and administrative formulae create exact or near
duplicates. Usable independent group counts after grouping by tablet/join/series,
exact text, site, and damage completeness are unknown.

Therefore DĀMOS has potential power but not yet demonstrated usable holdout power.
A future metadata-only pilot must count complete independent tablets and groups after
deduplication before any ingestion is authorized.

## Required design if a future gate is opened

These requirements apply to either source and are not authorization to ingest data:

1. **Pin an immutable artifact.** Record exact version, URL, content hash, license
   text, file-level notices, attribution, and access date. A rolling interface is not
   a pinned corpus.
2. **Split before truncation.** Assign source groups using artifact/tablet, join,
   exact normalized text, provenance, and site metadata before any cropping to Indus
   lengths. Fragments or lines from the same source group must never cross train,
   tuning, and evaluation partitions.
3. **Deduplicate after grouping.** Preserve witness counts, but use one canonical
   sequence for primary scoring. Do not let moulded, copied, joined, or duplicate
   witnesses inflate independence.
4. **Quarantine damage.** Use explicit damage/emendation/certainty flags to exclude
   or separately report incomplete rows. Do not reconstruct missing signs with the
   gold key.
5. **Report full-length and short-length evaluation separately.** Full-length lines
   or tablets establish whether the control works at all; degraded short-length rows
   test power under the target regime. Truncation must happen only after splitting.
6. **Avoid answer-key leakage.** Train the scoring language model only on reference
   material. Pseudonymize sign identities so transliteration labels do not encode
   their own readings. Use the gold key only for final recovery scoring, never for
   model fitting, truncation, row selection, or wrong-key construction.
7. **Match comparator freedom.** Wrong keys must use the same sign inventory,
   vocabulary, coverage, structural information, and scoring budget as the correct
   key. Report what is not matched.
8. **Pre-register insufficiency.** If independent group counts, complete rows, or
   sign denominators fall below frozen thresholds, the result is `inconclusive`, not
   a forced pass/fail.

## Recommendation

Neither pinned source is ready now. The smallest responsible next step is **not
ingestion**: perform a rights-and-power clearance pilot consisting only of license
texts, schema documentation, record counts, and grouped completeness counts. For
Ugaritic, that pilot must first resolve the pinned-release license conflict and prove
whether KTU 1.1–1.6 contain enough independent tablet-level groups; if they do not,
a later rights-clear release would need to be explicitly re-pinned rather than
silently substituted. For DĀMOS, the pilot must establish an immutable export or
snapshot path, record-level rights/provenance, usable complete-tablet counts, and a
non-circular pseudonymized sign-to-reading alignment before any corpus content is
downloaded.
