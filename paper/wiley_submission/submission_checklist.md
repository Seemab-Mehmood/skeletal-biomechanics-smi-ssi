# Wiley Research Exchange / ScholarOne Submission Checklist

**Manuscript:** *A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton: Multi-Database 3D Validation and Human CT Benchmarking*  
**Short Running Title:** `Skeletal Mobility-Stability Index (SMI/SSI)` (43 characters; limit $\le 50$)  
**Target Journals:** *Journal of Orthopaedic Research* (JOR) or *International Journal for Numerical Methods in Biomedical Engineering* (IJNMBE) — John Wiley & Sons  
**GitHub Repository:** <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>  
**Live Interactive 3D Viewer:** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>

---

## 1. Pre-Submission Personalization Fields (Complete Before Clicking Submit)

Before uploading to Wiley Research Exchange, update the following bracketed personal details in `paper/wiley_submission/title_page.tex`, `paper/wiley_submission/cover_letter.tex`, and `paper/wiley_submission/cover_letter.md` (then recompile with `pdflatex` and re-zip `wiley_latex_source.zip`):

- [ ] **Verified ORCID iD** (`title_page.tex` — required by Wiley for all corresponding authors)
- [ ] **Department, Institution, City, Postal Code, and Country** (`title_page.tex`, `cover_letter.tex`, `cover_letter.md`)
- [ ] **Institutional Email Address** (`title_page.tex`, `cover_letter.tex`, `cover_letter.md`)
- [ ] **Co-Authors (if any):** Add any additional co-authors to `title_page.tex`, CRediT statement in `main.tex`, and `CITATION.cff`
- [ ] **Target Journal Selection:** Select either *Journal of Orthopaedic Research* or *International Journal for Numerical Methods in Biomedical Engineering* in the cover letter header
- [ ] **Suggested / Opposed Reviewers:** Prepare 3–5 independent computational/orthopaedic biomechanics reviewers with institutional emails for the portal step

---

## 2. File-to-Slot Upload Mapping (Wiley Research Exchange / ScholarOne)

| Submission Portal Slot | Local File Path | Notes |
| --- | --- | --- |
| **Main Document (Manuscript PDF)** | `paper/main.pdf` | 20-page Wiley review manuscript: Structured Abstract ($\le 250$ words), Clinical Significance box, continuous line numbers (`lineno`), 1.5$\times$ spacing, Tables 1–4, Figures 1–3, 36 Crossref-verified references, mandatory Wiley end-matter |
| **LaTeX Source Files (Production)** | `paper/wiley_submission/wiley_latex_source.zip` | Self-contained clean archive (`main.tex`, `title_page.tex`, all 8 `tables/*.tex`); compiles directly via 2-pass `pdflatex` with zero temp clutter |
| **Title Page (Separate File)** | `paper/wiley_submission/title_page.pdf` | 1-page Wiley Title Page with 43-char running title, author/ORCID block, statistics (3 figures, 4 tables, 36 refs), and full disclosures |
| **Cover Letter** | `paper/wiley_submission/cover_letter.pdf` (or `cover_letter.md`) | 1-page editorial cover letter highlighting Theorems 1–2, 5-source human 3D/CT validation, and live GitHub/Pages URLs |
| **Highlights / Key Points & Clinical Significance** | `paper/wiley_submission/highlights_and_graphical_summary.md` | Paste the 5 bulleted Key Points and Clinical Significance statement into the Wiley portal text fields |
| **Open Code, Meshes & Provenance** | <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi> | Includes `data/database_provenance.json` (URLs, SHA-256 checksums, CC-BY-SA-2.1-JP / CC-BY-4.0 / Apache-2.0 attributions) |

---

## 3. Reproducible Rebuild Workflow

```powershell
# 1. Verify morphometrics unit & real-database tests (15/15 passing)
pytest -v src/morphometrics/

# 2. Regenerate all 8 synchronized LaTeX tables, macros, and TikZ figures
python paper/generate_tables.py

# 3. Compile manuscript, title page, and cover letter (2 passes each)
cd paper
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
cd wiley_submission
pdflatex -interaction=nonstopmode -halt-on-error title_page.tex
pdflatex -interaction=nonstopmode -halt-on-error cover_letter.tex
```

---

## 4. Automated Phase 3 Scientific & Formatting Audit (Verified)

- [x] Structured Abstract strictly $\le 250$ words (**Background/Objective**, **Methods**, **Results**, **Conclusions**)
- [x] 6 Keywords + framed **Clinical and Biomechanical Significance** box + continuous line numbers (`lineno`)
- [x] All 4 Tables (including Table 4 Multi-Database & Human CT Cross-Validation) and 3 vector TikZ Figures (including Figure 3 Concordance & Medullary Sensitivity) auto-generated from live `data/` outputs
- [x] Multi-database evidence verified: BodyParts3D (17 bones), OpenSim NMBL (15 bones, $\rho = 0.9964$), Imperial 35-adult MR cohort (104 bones, $3.1\times$–$5.0\times$ CV collapse), VerSe remeshed vertebrae, and 9 verbatim Human CT/pQCT benchmarks (non-axial $\mathrm{MAPE}_{\mathrm{SMI}} = 9.0\%$, $\max|\mathrm{SMI}\cdot\mathrm{SSI}-1| = 1.11 \times 10^{-16}$)
- [x] Analytical & empirical Theorem 2 Differential Medullary Sensitivity ($-13.52\%$ bounded $\mathrm{SMI}$ vs. $+129.5\%$ $\mathrm{HBCSR}$) and candid Discussion of neural-arch ($2.35\times$) and flat-plate ($\mathcal{A}_I = 37.6$) anomalies included
- [x] All 36 references verified via Crossref publisher metadata (exact authors, journals, volumes, issues, pages, DOIs)
- [x] Zero LaTeX errors, zero warnings, zero overfull `\hbox`, zero undefined `??` references across `main.tex`, `title_page.tex`, `cover_letter.tex`, and extracted `wiley_latex_source.zip`
- [x] Zero leftover `.aux`/`.log`/`.out` files inside `paper/` or `paper/wiley_submission/`
