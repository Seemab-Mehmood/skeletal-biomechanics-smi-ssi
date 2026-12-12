# Wiley Research Exchange / ScholarOne Submission Checklist

**Manuscript:** *A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton: Multi-Database 3D Validation and Human CT Benchmarking*  
**Short Running Title:** `Skeletal Mobility-Stability Index (SMI/SSI)` (43 characters; limit ≤ 50)  
**Target Journals:** *Journal of Orthopaedic Research* (JOR) or *International Journal for Numerical Methods in Biomedical Engineering* (IJNMBE) — John Wiley & Sons  
**GitHub Repository:** <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>  
**Live Interactive 3D Viewer:** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>

---

## 1. Pre-Submission Personalization Fields (2-Minute Checklist Before Uploading Today)

Open `paper/wiley_submission/title_page.docx` and `paper/wiley_submission/cover_letter.docx` in Microsoft Word (or the matching `.tex` files if using Track B) and replace the yellow-highlighted / bracketed personal fields:

- [ ] **Verified 16-digit ORCID iD** (`title_page.docx` / `title_page.tex` — required by Wiley for all corresponding authors)
- [ ] **Department, Institution, Street Address, City, Postal Code, and Country** (`title_page.docx`, `cover_letter.docx`)
- [ ] **Institutional Email Address** (`title_page.docx`, `cover_letter.docx`)
- [ ] **Co-Authors (if any):** Add any additional co-authors to `title_page.docx`, CRediT statement in `main_manuscript.docx` / `main.tex`, and `CITATION.cff`
- [ ] **Target Journal Selection:** Keep either *Journal of Orthopaedic Research* or *International Journal for Numerical Methods in Biomedical Engineering* in the Cover Letter header
- [ ] **Suggested / Opposed Reviewers:** Prepare 3–5 independent computational or orthopaedic biomechanics reviewers with institutional emails for the portal step

---

## 2. Track A: Microsoft Word (`.docx`) Upload — Recommended for Fastest Submission Today

Wiley Research Exchange natively accepts `.docx` manuscripts alongside standalone 300-DPI figure PNGs. All files below are also pre-bundled inside **`paper/wiley_submission/wiley_docx_submission_bundle.zip`**:

| Submission Portal Slot | Local File Path | Notes |
| --- | --- | --- |
| **Main Document (Word Manuscript)** | `paper/wiley_submission/main_manuscript.docx` (exact mirror of `paper/main.docx`) | Complete Wiley-formatted Word manuscript (Times New Roman 11 pt, 1.5× spacing, 1-inch margins, running header & page numbers): Structured Abstract (≤ 250 words), Clinical & Biomechanical Significance box, Plain-Language Summary box, Theorems 1–2, **5 native booktabs-style Word Tables (Tables 1–5 including De-Duplicated Human Sample Inventory across 602 humans / 930 bones)**, 3 embedded 300-DPI Figures (Figures 1–3), Plain-Language 4-Finding Synthesis, Novelty & Key Takeaways, all 5 mandatory Wiley end-matter sections, and 40 Crossref-verified references |
| **Title Page (Separate Editable Word File)** | `paper/wiley_submission/title_page.docx` | Ready-to-edit 1-page Wiley Title Page with highlighted ORCID, affiliation, and email fields, 43-char running title, manuscript statistics, and full disclosure statements |
| **Cover Letter (Editable Word File)** | `paper/wiley_submission/cover_letter.docx` | Formal 1-page editorial cover letter highlighting the Pillar-vs-Lever clinical overview, Theorems 1–2, 139 real 3D meshes + 12 hospital CT/pQCT studies, and live GitHub/Pages URLs |
| **Standalone High-Res Figures (300 DPI)** | `paper/figures/fig1_tradeoff.png`, `paper/figures/fig2_bone_ranking.png`, `paper/figures/fig3_ct_validation.png` | Crisp 300-DPI PNG figures rendered directly from the vector TikZ sources for Wiley production/figure upload slots |
| **Highlights, Plain-Language Summary & Graphical Abstract** | `paper/wiley_submission/highlights_and_graphical_summary.docx` (or `.md`) | Copy-paste ready 5 Research Highlights, Plain-Language Summary, Clinical Significance, Novelty & Key Takeaways, and Graphical Abstract guide |
| **Complete Word Bundle (One-Click Download)** | `paper/wiley_submission/wiley_docx_submission_bundle.zip` | Contains all 5 `.docx` files plus all 3 standalone 300-DPI PNG figures |

---

## 3. Track B: LaTeX (`.pdf` + Source `.zip`) Upload — Synchronized Companion Track

| Submission Portal Slot | Local File Path | Notes |
| --- | --- | --- |
| **Main Document (PDF)** | `paper/main.pdf` | Synchronized Wiley review PDF: Structured Abstract (≤ 250 words), Clinical Significance box, Plain-Language Summary box, continuous line numbers (`lineno`), 1.5× spacing, **Tables 1–5** (including Table 5 De-Duplicated Human Sample Inventory), vector TikZ Figures 1–3, 40 Crossref-verified references, mandatory Wiley end-matter |
| **LaTeX Source Files (Production)** | `paper/wiley_submission/wiley_latex_source.zip` | Self-contained clean archive (`main.tex`, `title_page.tex`, all 9 `tables/*.tex`); compiles cleanly via 2-pass `pdflatex` with zero temp clutter |
| **Title Page (PDF)** | `paper/wiley_submission/title_page.pdf` | 1-page Wiley Title Page synchronized with all live data macros |
| **Cover Letter (PDF / MD)** | `paper/wiley_submission/cover_letter.pdf` (or `cover_letter.md`) | 1-page editorial cover letter synchronized with `.docx` |
| **Open Code, Meshes & Provenance** | <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi> | Includes `data/database_provenance.json` (URLs, SHA-256 checksums, CC-BY-SA-2.1-JP / CC-BY-4.0 / Apache-2.0 attributions) |

---

## 4. Reproducible Rebuild Workflow (LaTeX + Word + 300-DPI Figures)

```powershell
# 1. Verify morphometrics unit, real-database & human sample inventory tests (16/16 passing)
pytest -v src/morphometrics/

# 2. Regenerate all 9 synchronized LaTeX tables, macros, and TikZ figures
python paper/generate_tables.py

# 3. Compile manuscript, title page, and cover letter PDFs (2 passes each)
cd paper
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
cd wiley_submission
pdflatex -interaction=nonstopmode -halt-on-error title_page.tex
pdflatex -interaction=nonstopmode -halt-on-error cover_letter.tex

# 4. Regenerate all 300-DPI PNG figures, all 5 Word (.docx) deliverables, and ZIP bundles
cd ..
python paper/generate_docx.py
```

---

## 5. Automated Phase 5 Scientific, Human Sample, Word & LaTeX Audit (Verified)

- [x] Structured Abstract strictly ≤ 250 words (**Background/Objective**, **Methods**, **Results**, **Conclusions**) with exact de-duplicated human sample counts
- [x] 6 Keywords + framed **Clinical and Biomechanical Significance** box + framed **Plain-Language Summary (The Pillar vs. Lever Framework)** box
- [x] Accessible 4-Finding Plain-Language Synthesis + explicit **"Why This Work Is Novel and Key Practical Takeaways"** subsection integrated identically into both LaTeX/PDF and Word (`.docx`) editions
- [x] All **5 Tables (Tables 1–5, including Table 5 De-Duplicated Human Sample Inventory)** and 3 Figures (Figures 1–3, vector TikZ in PDF + 300-DPI PNG in `.docx`) synchronized directly from live `data/skeletal_metrics.csv`, `data/multi_database_validation.csv`, `data/human_sample_inventory.csv`, and `data/validation_summary_stats.json`
- [x] Strictly de-duplicated human sample totals verified across all 16 cohorts: **602 unique human individuals** (388 living, 214 cadaveric/skeletal) and **930 evaluated bone scans/3D meshes** = **565 unique humans / 791 scans** across 12 published CT/pQCT/HR-pQCT/micro-CT studies + **37 unique humans / 139 meshes** across 4 direct open 3D databases (zero double-counting; max |SMI · SSI − 1| = 1.11 × 10⁻¹⁶)
- [x] Programmatic `.docx` audit verified: all 6 Word files open cleanly in `python-docx`, manuscript contains **5** native data tables + 3 embedded 300-DPI figures + 40 Crossref-verified references, and **0** raw LaTeX command leaks
- [x] Zero LaTeX errors, zero warnings, zero overfull `\hbox`, zero undefined `??` references across `main.tex`, `title_page.tex`, `cover_letter.tex`, and extracted `wiley_latex_source.zip`, and zero leftover `.aux`/`.log`/`.out`/`~$*.docx` files
