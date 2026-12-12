# A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton

[![Live 3D Viewer](https://img.shields.io/badge/Live_3D_Viewer-GitHub_Pages-0284c7?logo=webgl&logoColor=white)](https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab?logo=python&logoColor=white)](./src/morphometrics/)
[![Unit Tests](https://img.shields.io/badge/pytest-16%2F16_passing-16a34a)](./src/morphometrics/test_morphometrics.py)
[![Human Samples](https://img.shields.io/badge/Human_Cohort-602_Unique_Humans_%7C_930_Bones-0d9488)](./data/human_sample_inventory.csv)
[![Algebraic Invariant](https://img.shields.io/badge/SMI_%C2%B7_SSI-1.0000000000000000-7c3aed)](./data/skeletal_metrics.csv)
[![Code License: MIT](https://img.shields.io/badge/Code-MIT-0f172a)](./LICENSE)
[![3D Meshes: CC-BY-SA-2.1-JP](https://img.shields.io/badge/BodyParts3D_Meshes-CC--BY--SA--2.1--JP-b45309)](./LICENSE)

An end-to-end computational skeletal biomechanics framework uniting **Buckingham-$\Pi$ dimensional analysis**, **dual-mode (`ct_cortical` & `subperiosteal`) 3D surface-mesh cross-sectional morphometrics**, **multi-database cross-validation against official open 3D osteological archives and published Human CT/pQCT literature**, an **interactive zero-CDN Three.js medical osteology & deformity workbench**, and a **100% CSV-driven Wiley Biomechanics manuscript & submission bundle**.

---

## Live Interactive 3D Human Osteology Workbench

- **Direct 3D Viewer (GitHub Pages):** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>
- **Root Pages Entry (auto-redirects to viewer):** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/>

The live browser workbench renders **17 real anatomical adult human MRI bone meshes** from **BodyParts3D / Anatomography** (`202,166` triangles across `10.09 MB` in `data/meshes/*.stl`, articulated in exact MRI anatomical coordinates), colors elements by log-scale $\mathrm{SMI}$, $\mathrm{SSI}$, or linear $\mathrm{HBCSR}$, toggles live between **CT-Cortical** and **Subperiosteal** cross-sectional physics, displays per-bone **FMA IDs**, principal bending anisotropy ($I_{\max}/I_{\min}$), and **Multi-Database & Human CT Benchmark** comparisons, and performs real-time PCA-basis **shaft bowing**, **longitudinal shortening**, and **cortical thinning** with `.stl`, `.obj`, and `.csv` cohort export.

---

## Plain-Language Key Findings (Pillars vs. Levers)

Every human bone balances two competing mechanical jobs: acting as a **short, thick load-bearing pillar** (like spinal vertebrae supporting body weight without buckling) or a **long, lightweight kinematic lever** (like arm and leg bones swinging rapidly through space). Raw millimeter measurements ($L$ in $\mathrm{mm}$, area $A$ in $\mathrm{mm}^2$, bending stiffness $I$ in $\mathrm{mm}^4$) mix **intrinsic bone design** with **overall body or bone size**, making it difficult to compare a $3\text{ cm}$ neck vertebra against a $44\text{ cm}$ thigh bone—or a $155\text{ cm}$ ($5'1"$) adult against a $193\text{ cm}$ ($6'4"$) adult.

Anchoring every bone to the load-bearing spinal column puts the entire skeleton on one unit-free, reciprocal scale ($\mathrm{SMI} \cdot \mathrm{SSI} = 1$) without requiring patient body weight:

- **The $21\times$ Human Stability-to-Mobility Ladder ($95\%\text{--}99.6\%$ agreement across 602 unique humans & 930 evaluated bones):** Replicated across **139** real human 3D bone meshes from **37** directly meshed subjects (4 open 3D databases) and **12** published hospital CT/pQCT/HR-pQCT/micro-CT studies recruiting **565** strictly de-duplicated human participants/donors (**791** bone scans), spinal pillars cluster near $\mathrm{SMI} \approx 0.8\text{--}1.4$, major weight-bearing limb shafts around $\mathrm{SMI} \approx 8.5\text{--}10.5$, forearm levers at $\mathrm{SMI} \approx 10.8\text{--}11.7$, and the slender fibula at $\mathrm{SMI} = 16.9$ ($21\times$ more mobility-specialized than a neck vertebra).
- **$3\times\text{--}5\times$ Height & Body-Size Noise Cancellation:** Across 35 real adults ($155\text{--}193\text{ cm}$ tall, 104 lower-limb bones), raw bending stiffness $I$ varies by $\sim 50\%$ simply because taller people have larger bones. Dimensionless $\mathrm{SMI}$ cuts person-to-person variation by **$3\times$ to $5\times$** (down to $10.1\%$ CV in the femur), giving clinicians a stature-independent structural baseline.
- **Outer 3D Surface Scans Suffice for $\mathrm{SMI}$, Whereas $\mathrm{HBCSR}$ Detects Internal Marrow-Wall Thinning:** Ignoring the internal marrow canal shifts $\mathrm{SMI}$ by only $\sim 12\text{--}13.5\%$ ($99.8\%$ rank preservation)—explaining why radiation-free outer laser/museum 3D scans work reliably for slenderness—whereas $\mathrm{HBCSR}$ jumps **$+129.5\%$** on average (and $+318\%\text{--}359\%$ in metatarsal I and rib VII) when the hollow cavity is included, separating outer lever shape ($\mathrm{SMI}$) from internal osteopenic wall thinning ($\mathrm{HBCSR}$).
- **Flat & Winged Bones vs. Round Hollow Tubes:** Long limb shafts behave like round hollow bicycle tubes ($I_{\max}/I_{\min} \approx 1.1\text{--}2.2\times$), whereas whole 3D vertebrae (with posterior neural arches) and flat blades like the scapula ($37.6\times$ stiffer edge-on than flat-wise) achieve high $\mathrm{HBCSR}$ through **I-beam / flat-plate geometry**, motivating directional bounds ($\mathrm{SMI}_{\min,\max}$) for non-tubular bones.

---

## Mathematical Summary: SMI, SSI, and HBCSR

For any 3D bone surface mesh aligned to its principal anatomical axis $\mathbf{e}_1$ via surface-area-weighted Principal Component Analysis (PCA), the morphometrics engine extracts:

- **Anatomical length** $L > 0$ ($\mathrm{mm}$) along $\mathbf{e}_1$.
- **Midshaft cross-sectional area** $A > 0$ ($\mathrm{mm}^2$) across orthogonal midshaft slices ($45\%\text{--}55\%$ of $L$) in two physical modes:
  - **`subperiosteal` mode:** Direct 2D Green's theorem contour integration of the external periosteal boundary ($TA, I_{\mathrm{peri}}$).
  - **`ct_cortical` mode (primary physiological baseline):** Load-bearing cortical cross-section subtracting the endosteal medullary canal via explicit dual-surface contours or empirical bone-specific Human CT cortical area fractions (`cortical_ratio` $f_c = CA / TA$).
- **Effective bending second moment of area** $I = \tfrac{1}{2}(I_{\min} + I_{\max}) > 0$ ($\mathrm{mm}^4$), **principal bending anisotropy** $I_{\max}/I_{\min}$, **radius of gyration** $r_g = \sqrt{I / A}$ ($\mathrm{mm}$), and **intrinsic slenderness** $\lambda = L / r_g = L \sqrt{A / I}$.

Let $(L_{\mathrm{ref}}, A_{\mathrm{ref}}, I_{\mathrm{ref}})$ denote the mean observables of the load-bearing axial reference column (`is_axial_ref == True`: `cervical_c4`, `thoracic_t7`, `lumbar_l3`, `sacrum`; in primary `BodyParts3D_CT_Cortical`: $L_{\mathrm{ref}} = 89.42\text{ mm}$, $A_{\mathrm{ref}} = 538.60\text{ mm}^2$, $I_{\mathrm{ref}} = 1.198 \times 10^5\text{ mm}^4$, $\lambda_{\mathrm{ref}} = 5.9958$).

### Dimensionless Indices & Exact Closure Invariants

| Index | Definition | Biomechanical Meaning |
| :--- | :--- | :--- |
| **$\mathrm{SMI}$** | $\dfrac{\lambda}{\lambda_{\mathrm{ref}}}$ | **Skeletal Mobility Index** — normalized kinematic lever reach per unit gyration radius |
| **$\mathrm{SSI}$** | $\dfrac{\lambda_{\mathrm{ref}}}{\lambda} = \dfrac{1}{\mathrm{SMI}}$ | **Skeletal Stability Index** — normalized Euler buckling & axial compressive stability |
| **$\mathrm{HBCSR}$** | $\dfrac{I / A^2}{I_{\mathrm{ref}} / A_{\mathrm{ref}}^2}$ | **Human Bone Comparative Structural Ratio** — scale-free cross-sectional shape efficiency ($\Pi_2$) |
| **$\mathrm{HBCSR}_{\mathrm{axial}}$** | $\dfrac{A / L^2}{A_{\mathrm{ref}} / L_{\mathrm{ref}}^2}$ | Normalized gross axial tissue robusticity ($\Pi_1$) |
| **$\mathrm{HBCSR}_{\mathrm{flexural}}$** | $\dfrac{I / L^4}{I_{\mathrm{ref}} / L_{\mathrm{ref}}^4}$ | Normalized whole-bone flexural rigidity scaling |

Three exact algebraic invariants hold identically across all 17 primary bones, all **82 multi-database validation rows**, and arbitrary interactive deformations:

1. **Exact Mobility–Stability Reciprocity:** $\mathrm{SMI} \cdot \mathrm{SSI} \equiv 1$ ($\max |\mathrm{SMI}\cdot\mathrm{SSI} - 1| = 0.0$ on `data/skeletal_metrics.csv`; $1.11 \times 10^{-16}$ across all 82 multi-database rows).
2. **Flexural–Axial–Shape Closure:** $\mathrm{HBCSR}_{\mathrm{flexural}} \equiv \mathrm{HBCSR}_{\mathrm{axial}}^2 \cdot \mathrm{HBCSR}$.
3. **Buckingham-$\Pi$ Stability Factorization:** $\mathrm{SSI} \equiv \sqrt{\mathrm{HBCSR} \cdot \mathrm{HBCSR}_{\mathrm{axial}}}$.

---

## Official 3D Osteological Databases & Human CT Validation

All ingested databases, download URLs, FMA IDs, SHA-256 checksums, and open licenses are logged in [`data/database_provenance.json`](./data/database_provenance.json), with full quantitative metrics in [`data/multi_database_validation.csv`](./data/multi_database_validation.csv) and [`data/validation_summary_stats.json`](./data/validation_summary_stats.json).

| Cohort / Database | Source & Reference | Open License | Coverage | Role in Study |
| :--- | :--- | :--- | :--- | :--- |
| **BodyParts3D / Anatomography** | DBCLS, Japan; Mitsuhashi et al. (2009) `doi:10.1093/nar/gkn613` | `CC-BY-SA-2.1-JP` | **17** adult human MRI bones (`FMA` STL meshes) | Primary articulated 3D display & `ct_cortical` / `subperiosteal` baseline |
| **OpenSim / SimTK NMBL** | Stanford NMBL; Delp et al. (2007), Rajagopal et al. (2016) `doi:10.1109/TBME.2016.2586891` | `Apache-2.0` / SimTK | **15** CT/laser musculoskeletal `.vtp` bones | Cross-database mesh-source & scale invariance validation |
| **Imperial College London 35-MR** | Zenodo `167808`; Nolte et al. (2016) `doi:10.1016/j.jbiomech.2016.09.005` | `CC-BY-4.0` | **104** lower-limb bones across **35** adults (155–193 cm) | Population stature/allometric variance cancellation |
| **VerSe Remeshed Templates** | Zenodo `22940731`; Bigo-Balland, Feydy & Boeken | `CC-BY-4.0` | **3** Loop-subdivided vertebrae (`C4`, `T7`, `L3`) | Surface triangulation & remeshing invariance |
| **Published Human CT / pQCT Lit.** | 12 peer-reviewed CT/pQCT/HR-pQCT/micro-CT studies (`data/literature_ct_benchmarks.csv`) | Open bibliographic data | **9** elements (`565` unique humans / `791` bone scans) | Empirical clinical & cadaveric Human CT ground-truth benchmark |

### Recruited Human Sample Inventory (Strictly De-Duplicated — Table 5 & `data/human_sample_inventory.csv`)

Every recruited human participant and cadaveric donor across all **16 cohorts** (4 direct 3D mesh databases + 12 published Human CT/pQCT/HR-pQCT/micro-CT studies) is audited and strictly de-duplicated in [`data/human_sample_inventory.csv`](./data/human_sample_inventory.csv), [`data/validation_summary_stats.json`](./data/validation_summary_stats.json) (`human_sample_totals`), and manuscript **Table 5** (`paper/tables/human_sample_inventory_table.tex` & `paper/main.docx`):

| Cohort Category | Cohorts | Unique Humans (`N`) | Living / Cadaveric Split | Evaluated Bones / Scans | De-Duplication Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Direct Open 3D Mesh Databases** | **4** | **37** | `36` living / `1` cadaveric | **139** 3D meshes | BodyParts3D (`1` / `17`), OpenSim NMBL (`1` / `15`), Imperial MR (`35` / `104`), VerSe (`0` incr. / `3` remeshed) |
| **Published CT — Primary 9-Bone Benchmarks** | **7** | **308** | `214` living / `94` cadaveric | **427** CT/pQCT scans | Multi-bone spines/limbs counted once per donor (e.g., Panjabi 1991a,b `n=12` shared Yale spines; Macintosh & Stock 2019 `n=26` across 3 bones) |
| **Published CT — Cortical Calibration & Corroboration** | **5** | **257** | `138` living / `119` cadaveric | **364** CT/micro-CT scans | Overlapping `n=26` NHS `15/EE/0017` controls subtracted from Macintosh et al. 2017 (`57 -> 31` incremental); bilateral scans counted once per patient |
| **12-Study Published Human CT Subtotal** | **12** | **565** | `352` living / `213` cadaveric | **791** bone scans | Sum of all 12 peer-reviewed CT/pQCT/HR-pQCT/micro-CT cohorts with zero double-counting |
| **Grand Total (All 16 Cohorts)** | **16** | **602** | **`388` living / `214` cadaveric** | **930** bones/meshes | **602 unique human individuals** and **930 evaluated bone scans/3D meshes** |

### Key Empirical & Theoretical Findings

1. **High Cross-Database & Human CT Concordance:**
   - **BodyParts3D vs. OpenSim NMBL ($n = 15$):** Spearman rank $\rho_{\mathrm{SMI}} = 0.9964$ ($p = 2.42 \times 10^{-15}$), log-log Pearson $r = 0.9926$. Axial reference slenderness converges to $\lambda_{\mathrm{ref}} = 5.9958$ vs. $5.9728$ (**$0.38\%$ difference** despite $40\%$ raw $A_{\mathrm{ref}}$ and $46\%$ raw $I_{\mathrm{ref}}$ subject-size offsets), compressing $\mathrm{MAPE}_{\mathrm{SMI}}$ to **$13.8\%$** versus **$77.7\%$** on raw dimensional $I$.
   - **BodyParts3D vs. Published Human CT Literature ($n = 9$):** Spearman $\rho_{\mathrm{SMI}} = 0.9500$ ($p = 8.76 \times 10^{-5}$), log-log Pearson $r = 0.9902$, and **$9.0\%$ $\mathrm{MAPE}_{\mathrm{SMI}}$** across non-axial limb/thoracic elements. Across primary `BodyParts3D_CT_Cortical`, $\mathrm{SMI}$ spans a **$21.0\times$ dynamic range** from `cervical_c4` ($\mathrm{SMI} = 0.805, \mathrm{SSI} = 1.243$) to `fibula` ($\mathrm{SMI} = 16.874, \mathrm{SSI} = 0.059$).
2. **Inter-Individual Stature Variance Cancellation (`Imperial_ICL_35_MR`, $N = 35$ adults, 155–193 cm):**
   - Raw dimensional $I_{\mathrm{cort}}$ varies by **$49.9\%\text{--}54.1\%$ CV** across adults, whereas dimensionless $\mathrm{SMI}$ collapses population coefficient of variation **$3.1\times\text{--}5.0\times$** down to **$10.1\%$ CV** (femur), **$16.9\%$ CV** (tibia), and **$12.0\%$ CV** (fibula).
3. **Differential Medullary Canal Sensitivity ($\mathrm{SMI}$ Robustness vs. $\mathrm{HBCSR}$ Amplification):**
   - Analytically and empirically across 10 tubular bones, transitioning from external-only `subperiosteal` contours to `ct_cortical` medullary subtraction shifts $\mathrm{SMI}$ by only **$-13.52\%$ mean** ($-11.50\%$ in major limb shafts; rank $\rho = 0.9975$, matching $1/\sqrt{1+\kappa^2}-1$), explaining why external laser/photogrammetric scans reliably preserve slenderness rankings (Stock & Shaw, 2007). Conversely, $\mathrm{HBCSR}$ shifts by **$+129.5\%$ mean** ($+77.3\%$ major limbs, $+318\%$ MT1, $+359\%$ Rib VII, matching $\frac{1+\kappa^2}{1-\kappa^2}-1$), proving that $\mathrm{HBCSR}$ specifically requires CT endosteal imaging to quantify cortical hollowing and osteopenic resorption.
4. **Non-Tubular Principal Anisotropy & Whole-Vertebra vs. Centrum Reference Frame:**
   - Complete 3D vertebrae include posterior neural arches and processes ($I_{\max}/I_{\min} = 16.5\text{--}23.4$), yielding whole-vertebra $\lambda_{\mathrm{ref}} = 5.996$ versus isolated vertebral-centrum clinical CT ($\lambda_{\mathrm{ref}} = 2.555$, $2.35\times$ baseline shift), while thin flat plates such as `scapula` ($I_{\max}/I_{\min} = 37.6$) achieve high $\mathrm{HBCSR} = 2.60$ via blade aspect ratio rather than medullary hollowing.

---

## Repository Architecture

```text
skeletal-biomechanics-smi-ssi/
├── index.html                        # Root instant redirect to ./web/viewer/index.html (GitHub Pages entry)
├── .nojekyll                         # Verbatim static ES-module & STL mesh serving on GitHub Pages
├── CITATION.cff                      # Citation File Format 1.2.0 metadata & upstream dataset citations
├── LICENSE                           # MIT (code) + CC-BY-4.0 (derived data/text) + upstream database attributions
├── README.md                         # Scientific overview, validation summary & reproduction guide
├── src/
│   └── morphometrics/
│       ├── __init__.py               # Package exports
│       ├── analyzer.py               # STL/OBJ loader, surface-area PCA alignment & dual subperiosteal/ct_cortical slicer
│       ├── database_loader.py        # Reproducible HTTPS ingester (BodyParts3D, OpenSim VTP, Imperial MR, VerSe, pyfqmr QEM)
│       ├── indices.py                # SMI, SSI, HBCSR, HBCSR_axial, HBCSR_flexural & algebraic invariant validators
│       ├── literature_benchmarks.py  # Verified published Human CT / pQCT / micro-CT reference benchmarks
│       ├── validation.py             # Cross-database Spearman/Pearson/MAPE & medullary sensitivity statistics
│       ├── synthetic_bones.py        # Analytical geometric primitives (cylinders, hollow/elliptical tubes) for unit tests
│       ├── pipeline.py               # CLI pipeline (--full-validation, --refresh-inventory) generating CSVs & JSONs
│       ├── run_pipeline.py           # Direct script entry point
│       ├── test_morphometrics.py     # 16 pytest analytical, SO(3), real-mesh, CT concordance & sample-inventory tests
│       └── requirements.txt          # Python dependencies (numpy, pandas, scipy, trimesh, shapely, rtree, pyfqmr, pytest)
├── data/
│   ├── skeletal_metrics.csv          # Primary 17-bone BodyParts3D CT-Cortical morphometric & index dataset (18 cols)
│   ├── multi_database_validation.csv # 82-row cross-database & dual-mode validation dataset across 8 cohorts
│   ├── literature_ct_benchmarks.csv  # Peer-reviewed Human CT / pQCT benchmark table with PMCIDs & DOIs
│   ├── human_sample_inventory.csv    # 16-cohort strictly de-duplicated human sample audit (602 humans / 930 bones)
│   ├── validation_summary_stats.json # Pairwise Spearman rho, Pearson r, MAPE, 35-MR CV & human_sample_totals stats
│   ├── database_provenance.json      # Per-bone FMA IDs, SHA-256 checksums, URLs, licenses & MRI world poses
│   └── meshes/                       # 17 real anatomical BodyParts3D human bone .stl meshes + femur_sample.obj (10.09 MB)
├── web/
│   └── viewer/
│       ├── index.html                # Self-contained Three.js medical osteology UI (zero external CDNs)
│       ├── styles.css                # High-contrast osteological workbench layout
│       ├── biomechanics.js           # Client-side PCA, CT-Cortical/Subperiosteal physics & exact SMI*SSI=1
│       ├── app.js                    # Smooth-welded MRI skeleton, CT benchmark inspector, deformity sliders & exports
│       ├── serve.py                  # Local zero-dependency Python HTTP server
│       └── vendor/                   # Bundled local Three.js r187 ES modules, loaders, and exporters
└── paper/
    ├── generate_tables.py            # Zero-dependency stdlib generator for all LaTeX tables, macros & vector TikZ figures
    ├── generate_docx.py              # Deterministic Word (.docx) & 300-DPI figure generator (zero raw LaTeX tokens)
    ├── main.tex                      # Wiley Biomechanics LaTeX manuscript (100% auto-synchronized with data/*.csv & *.json)
    ├── main.pdf                      # Compiled publication-ready 24-page Wiley manuscript PDF
    ├── main.docx                     # Full-length editable Microsoft Word (.docx) Wiley manuscript (5 tables + 3 300-DPI figures)
    ├── figures/                      # Standalone 300-DPI high-resolution journal figures (fig1..fig3 PNGs)
    ├── tables/                       # Auto-generated booktabs tables (Tables 1–5 incl. human sample inventory) & TikZ plots
    └── wiley_submission/             # Dual-track Wiley Research Exchange bundle:
                                      #   Track A (Word): main_manuscript.docx, title_page.docx, cover_letter.docx,
                                      #     highlights_and_graphical_summary.docx, submission_checklist.docx,
                                      #     wiley_docx_submission_bundle.zip
                                      #   Track B (LaTeX/PDF): title_page.pdf, cover_letter.pdf, wiley_latex_source.zip
```

---

## Quickstart & Reproducibility

### 1. Run the Morphometrics Pipeline & 16-Test Verification Suite

```bash
# Install Python dependencies (Python 3.9+)
pip install -r src/morphometrics/requirements.txt

# Recompute primary metrics from local real BodyParts3D meshes (offline-ready)
python -m src.morphometrics.pipeline

# Refresh de-duplicated human sample inventory (data/human_sample_inventory.csv) or run full validation
python -m src.morphometrics.pipeline --refresh-inventory
python -m src.morphometrics.pipeline --full-validation

# Run all analytical ground-truth, SO(3), real-mesh, CT concordance & sample-inventory tests (16/16 passing)
pytest -v src/morphometrics/
```

### 2. Launch the Interactive 3D Osteology Workbench Locally

```bash
python web/viewer/serve.py --port 8000
```

Open **`http://127.0.0.1:8000/`** (or `http://127.0.0.1:8000/web/viewer/index.html`) in any WebGL-capable browser. Drag-and-drop custom clinical CT `.stl` or `.obj` surface meshes directly onto the viewport for instant PCA alignment, metric extraction, parametric deformation, and cohort export.

### 3. Reproduce Wiley Manuscript (Microsoft Word `.docx` & LaTeX `.pdf` Editions)

```bash
# Regenerate all LaTeX tables, synchronized numeric macros, and TikZ plots in paper/tables/
python paper/generate_tables.py

# Compile the Wiley manuscript PDF (2-pass pdflatex)
cd paper
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
cd ..

# Generate publication-grade Microsoft Word (.docx) manuscript, 300-DPI figures, and Wiley Word bundle
python paper/generate_docx.py
```

The `paper/wiley_submission/` folder provides two complete upload tracks for Wiley Research Exchange / ScholarOne:
- **Track A — Microsoft Word (`.docx`) Submission:** `main_manuscript.docx` (also at `paper/main.docx`), `title_page.docx`, `cover_letter.docx`, `highlights_and_graphical_summary.docx`, `submission_checklist.docx`, standalone 300-DPI figures (`paper/figures/*.png`), and the all-in-one `wiley_docx_submission_bundle.zip`.
- **Track B — LaTeX & PDF Submission:** `paper/main.pdf`, `title_page.pdf`, `cover_letter.pdf`, `highlights_and_graphical_summary.md`, `submission_checklist.md`, and `wiley_latex_source.zip`.

---

## License, Data Provenance & Citation

- **Software Source Code (`src/`, `web/`, `paper/*.py`, `index.html`):** [MIT License](./LICENSE)
- **Derived Morphometric Datasets & Manuscript Figures/Tables (`data/*.csv`, `data/*.json`, `paper/tables/`):** [CC-BY-4.0](./LICENSE)
- **Primary 3D Anatomical Bone Meshes (`data/meshes/*`):** BodyParts3D / Anatomography, © DBCLS, Japan — [CC-BY-SA-2.1-JP](./LICENSE) (Mitsuhashi et al., 2009, `doi:10.1093/nar/gkn613`).
- **Cross-Validation Cohorts:** OpenSim/SimTK NMBL (`Apache-2.0`), Imperial College London 35-Volunteer Lower-Limb MR Cohort (`CC-BY-4.0`, `doi:10.5281/zenodo.167808`), and VerSe Remeshed Vertebra Templates (`CC-BY-4.0`, `doi:10.5281/zenodo.22940731`).

See [`CITATION.cff`](./CITATION.cff) and [`data/database_provenance.json`](./data/database_provenance.json) for full citation metadata.
