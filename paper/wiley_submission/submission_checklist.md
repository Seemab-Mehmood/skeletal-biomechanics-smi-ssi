# Wiley Research Exchange / ScholarOne Submission Checklist

**Manuscript:** *A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton*  
**Short Running Title:** `Skeletal Mobility-Stability Index (SMI/SSI)` (43 characters; limit $\le 50$)  
**Target Journals:** *Journal of Orthopaedic Research* (JOR) or *International Journal for Numerical Methods in Biomedical Engineering* (IJNMBE) — John Wiley & Sons  
**GitHub Repository:** <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>  
**Live Interactive 3D Viewer:** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>

---

## 1. Pre-Submission Personalization Fields (Complete Before Clicking Submit)

Before uploading to Wiley Research Exchange, update the following bracketed personal details in `paper/wiley_submission/title_page.tex`, `paper/wiley_submission/cover_letter.tex`, and `paper/wiley_submission/cover_letter.md` (then re-run `pdflatex` on `title_page.tex` and `cover_letter.tex` and re-zip `wiley_latex_source.zip`):

- [ ] **Verified ORCID iD** (`title_page.tex` — required by Wiley for all corresponding authors)
- [ ] **Department, Institution, City, Postal Code, and Country** (`title_page.tex`, `cover_letter.tex`, `cover_letter.md`, and optionally `\author` in `paper/main.tex` if submitting to a single-blind track)
- [ ] **Institutional Email Address** (`title_page.tex`, `cover_letter.tex`, `cover_letter.md`)
- [ ] **Co-Authors (if any):** Add any additional co-authors to `title_page.tex`, CRediT statement in `main.tex`, and `CITATION.cff`
- [ ] **Target Journal Selection:** Select either *Journal of Orthopaedic Research* or *International Journal for Numerical Methods in Biomedical Engineering* in the cover letter header so only the chosen journal name appears
- [ ] **Suggested / Opposed Reviewers:** Prepare 3–5 independent biomechanical/orthopaedic computational reviewers with institutional emails for the ScholarOne / Research Exchange portal step

---

## 2. File-to-Slot Upload Mapping (Wiley Research Exchange / ScholarOne)

| Submission Portal Slot | Local File Path | Notes |
| --- | --- | --- |
| **Main Document (Manuscript PDF)** | `paper/main.pdf` | Structured abstract ($\le 250$ words), Clinical & Biomechanical Significance box, continuous line numbers (`lineno`), 1.5$\times$ review spacing, embedded Tables 1–3 & Figures 1–2, mandatory Wiley end-matter |
| **LaTeX Source Files (Required for Production)** | `paper/wiley_submission/wiley_latex_source.zip` | Self-contained clean archive (`main.tex`, `title_page.tex`, `tables/*.tex`); compiles directly via 2-pass `pdflatex` with zero temp clutter |
| **Title Page (Separate File)** | `paper/wiley_submission/title_page.pdf` | Full title, 43-char running title, author/ORCID/affiliation block, corresponding author, word/figure/table counts, disclosures |
| **Cover Letter** | `paper/wiley_submission/cover_letter.pdf` (or paste from `cover_letter.md`) | Highlights novelty, exact `SMI * SSI = 1` & `HBCSR` closure invariants, synthetic validation transparency + CT drop-in protocol, and live GitHub/Pages URLs |
| **Highlights / Key Points & Clinical Significance** | `paper/wiley_submission/highlights_and_graphical_summary.md` | Paste the 5 bulleted Key Points and Clinical Significance statement into the corresponding Wiley portal text fields |
| **Supplementary Code & Data Link** | <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi> | Referenced in Data & Code Availability Statement (MIT code, CC-BY-4.0 synthetic meshes/CSV) |

---

## 3. Step-by-Step Upload Workflow

1. **Regenerate & Verify Metrics (if `data/skeletal_metrics.csv` changes):**
   ```powershell
   python paper/generate_tables.py
   ```
   Confirm `17` bones processed and `max |SMI*SSI - 1| <= 1e-12` (currently `1.110e-16`).
2. **Recompile PDFs (after personalizing ORCID/affiliation/email):**
   ```powershell
   cd paper
   pdflatex -interaction=nonstopmode -halt-on-error main.tex
   pdflatex -interaction=nonstopmode -halt-on-error main.tex
   cd wiley_submission
   pdflatex -interaction=nonstopmode -halt-on-error title_page.tex
   pdflatex -interaction=nonstopmode -halt-on-error cover_letter.tex
   ```
3. **Open Wiley Research Exchange:** Navigate to the journal's Author Guidelines / Submit portal (JOR or IJNMBE), sign in with your ORCID-linked Wiley account, and upload `paper/main.pdf` first so Research Exchange auto-parses title, abstract, and keywords.
4. **Upload Separate Files:** Attach `title_page.pdf`, `cover_letter.pdf`, and `wiley_latex_source.zip` in their designated slots.
5. **Paste Portal Metadata:**
   - Copy the 5 bullets from `highlights_and_graphical_summary.md` into the **Key Points / Highlights** field.
   - Copy the **Clinical and Biomechanical Significance** paragraph into the journal's Clinical Significance field (required for *JOR*).
   - Paste the **Data and Code Availability Statement** citing both the GitHub repo URL and live GitHub Pages 3D viewer URL.
6. **Review Compiled Proof:** Inspect the portal's generated submission proof PDF to confirm every equation, Table 1–3, Figure 1–2, line number, and URL renders cleanly before final approval.

---

## 4. Automated Quality & Consistency Checks (Verified)

- [x] Structured Abstract strictly $\le 250$ words (**Background/Objective**, **Methods**, **Results**, **Conclusions**)
- [x] 6 MeSH/biomechanics Keywords + framed **Clinical and Biomechanical Significance** box
- [x] Continuous line numbers (`lineno`) and clean running headers (`fancyhdr`)
- [x] All inline numbers, Tables 1–3, and Figures 1–2 auto-synchronized from `data/skeletal_metrics.csv` (17 bones, 4 axial ref., $\lambda_{\mathrm{ref}} = 5.60$, $\mathrm{SMI} \in [0.86, 17.77]$, $20.6\times$ range, $8.89\times$ appendicular elevation, max reciprocity error $1.11 \times 10^{-16}$)
- [x] Explicit parametric synthetic validation cohort disclosure + 4-step empirical CT/micro-CT drop-in protocol
- [x] All 5 mandatory Wiley end-matter sections present (CRediT, Acknowledgments & Funding, Conflict of Interest, Ethics, Data & Code Availability)
- [x] Live GitHub repository and GitHub Pages URLs embedded consistently across `main.tex`, `title_page.tex`, `cover_letter.tex`, `cover_letter.md`, `highlights_and_graphical_summary.md`, and `submission_checklist.md`
- [x] Zero LaTeX compilation errors, zero warnings, zero overfull `\hbox`, zero undefined `??` references
- [x] `wiley_latex_source.zip` contains clean self-contained sources with zero `.aux`/`.log`/`.out` build artifacts
