# ACL 2027 (ALP Workshop) Resource Paper Submission Checklist

Target venue: **ACL 2027 Workshop on Ancient Language Processing (ALP)**  
Submission deadline: **Before `2027-04-01`**  
Manuscript source: `docs/papers/alp2027/alp2027_resource.tex`  
Bibliography: `docs/papers/alp2027/references.bib`

## Pre-Submission Checklist (Double-Blind)

- [x] **Official ACL Style Drop-In:** Official ACL style files (`acl.sty`, SHA-256 `19dfeddc...`, and `acl_natbib.bst`, SHA-256 `6fbb3062...`, from `acl-org/acl-style-files` @ `d5adc823`) placed in `docs/papers/alp2027/` and wired into `alp2027_resource.tex` (`\usepackage[review]{acl}`).
- [x] **4-Page Main Body Verification:** Compiled `alp2027_resource.tex` with `pdflatex` + `bibtex`; verified strict **4-page main body** (`Conclusion` ends on page 4; `Limitations`, `Ethics`, and `References` on page 5; 5 total pages), zero `Overfull \hbox` warnings, zero undefined citations/references, and zero anonymization leaks in extracted PDF text.
- [x] **OSF View-Only Anonymous Link Insertion:** Created anonymized OSF view-only link `"ALP 2027 Double-Blind Review"` (`https://osf.io/zgh5m/overview?view_only=e8e5850a537a45f392384a0edcd6eb83`) and inserted it into the `\ifreviewmode` footnote of `alp2027_resource.tex`.
- [x] **Double-Blind Anonymization & Audit Consistency Check (Phase 4E/5A):** Re-verified after OSF anonymous link insertion and Phase 4E/5A claim-bound updates (`160` tests, `92.21%` branch coverage, `ud_akkadian_riao` 5/6 preflight, held-out Tier-2 and reference-sequence random-token corruption wording) — zero author names, affiliations, GitHub handles/URLs, Zenodo IDs, or local home-directory paths in `alp2027_resource_review.pdf`.
- [ ] **Softconf / OpenReview Submission:** Submit the verified double-blind PDF (and any required anonymized supplementary artifacts) via Softconf/OpenReview before `2027-04-01`.
