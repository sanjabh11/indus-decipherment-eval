# ACL 2027 (ALP Workshop) Resource Paper Submission Checklist

Target venue: **ACL 2027 Workshop on Ancient Language Processing (ALP)**  
Submission deadline: **Before `2027-04-01`**  
Manuscript source: `docs/papers/alp2027/alp2027_resource.tex`  
Bibliography: `docs/papers/alp2027/references.bib`

## Pre-Submission Checklist (Double-Blind)

- [x] **Official ACL Style Drop-In:** Official ACL style files (`acl.sty`, SHA-256 `19dfeddc...`, and `acl_natbib.bst`, SHA-256 `6fbb3062...`, from `acl-org/acl-style-files` @ `d5adc823`) placed in `docs/papers/alp2027/` and wired into `alp2027_resource.tex` (`\usepackage[review]{acl}`).
- [x] **4-Page Main Body Verification:** Compiled `alp2027_resource.tex` with `pdflatex` + `bibtex`; verified strict **4-page main body** (`Conclusion` ends on page 4; `Limitations`, `Ethics`, and `References` on page 5; 5 total pages), zero `Overfull \hbox` warnings, zero undefined citations/references, and zero anonymization leaks in extracted PDF text.
- [ ] **OSF View-Only Anonymous Link Insertion:** Generate an anonymized view-only link for the OSF Stage 1 registration (`10.17605/OSF.IO/ZGH5M`) and insert it into `alp2027_resource.tex` (replacing any placeholder or ensuring no author/repo identity is exposed).
- [x] **Double-Blind Anonymization Audit (Automated PDF Scan):** Automated text scan of `alp2027_resource_review.pdf` confirmed zero author names, affiliations, GitHub handles/URLs, Zenodo/OSF identifying IDs, or local home-directory paths (re-verify after OSF anonymous link insertion).
- [ ] **Softconf / OpenReview Submission:** Submit the verified double-blind PDF (and any required anonymized supplementary artifacts) via Softconf/OpenReview before `2027-04-01`.
