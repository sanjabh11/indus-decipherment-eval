# ACL 2027 (ALP Workshop) Resource Paper Submission Checklist

Target venue: **ACL 2027 Workshop on Ancient Language Processing (ALP)**  
Submission deadline: **Before `2027-04-01`**  
Manuscript source: `docs/papers/alp2027/alp2027_resource.tex`  
Bibliography: `docs/papers/alp2027/references.bib`

## Pre-Submission Checklist (Double-Blind)

- [ ] **Official ACL Style Drop-In:** Obtain the official ACL 2027 LaTeX style files (`acl.sty` and `acl_natbib.bst`) and place them in `docs/papers/alp2027/`. Update `\documentclass` / `\usepackage[review]{acl}` and `\bibliographystyle{acl_natbib}` in `alp2027_resource.tex` for double-blind review mode.
- [ ] **4-Page Main Body Verification:** Recompile `alp2027_resource.tex` with `pdflatex` + `bibtex` after the `acl.sty` swap and verify that the main body fits strictly within **4 pages** (with Limitations, Ethics Statement, and References on subsequent pages), with zero `Overfull \hbox` warnings and zero citation/cross-reference errors.
- [ ] **OSF View-Only Anonymous Link Insertion:** Generate an anonymized view-only link for the OSF Stage 1 registration (`10.17605/OSF.IO/ZGH5M`) and insert it into `alp2027_resource.tex` (replacing any placeholder or ensuring no author/repo identity is exposed).
- [ ] **Double-Blind Anonymization Audit:** Confirm zero author names, affiliations, acknowledgments, GitHub handles/URLs, Zenodo/OSF identifying metadata, or local home-directory paths appear in `alp2027_resource.tex`, `references.bib`, or the compiled PDF.
- [ ] **Softconf / OpenReview Submission:** Submit the verified double-blind PDF (and any required anonymized supplementary artifacts) via Softconf/OpenReview before `2027-04-01`.
