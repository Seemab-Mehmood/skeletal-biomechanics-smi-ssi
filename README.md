# A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton

[![Live 3D Viewer](https://img.shields.io/badge/Live_3D_Viewer-GitHub_Pages-0284c7?logo=webgl&logoColor=white)](https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab?logo=python&logoColor=white)](./src/morphometrics/)
[![Unit Tests](https://img.shields.io/badge/pytest-11%2F11_passing-16a34a)](./src/morphometrics/test_morphometrics.py)
[![Algebraic Invariant](https://img.shields.io/badge/SMI_%C2%B7_SSI-1.0000000000000000-7c3aed)](./data/skeletal_metrics.csv)
[![Code License: MIT](https://img.shields.io/badge/Code_License-MIT-0f172a)](./LICENSE)
[![Data License: CC-BY-4.0](https://img.shields.io/badge/Data_%26_Meshes-CC--BY--4.0-b45309)](./LICENSE)

An end-to-end computational skeletal biomechanics framework combining **Buckingham-$\Pi$ dimensional analysis**, **3D surface-mesh cross-sectional morphometrics** (`.stl` and `.obj`), an **interactive zero-CDN Three.js osteological deformation workbench**, and a **100% CSV-driven LaTeX manuscript & Wiley submission package**.

---

## Live Interactive 3D Biomechanics Workbench

- **Direct 3D Viewer (GitHub Pages):** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>
- **Root Pages Entry (auto-redirects to viewer):** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/>

The browser workbench loads all **17 watertight 3D human skeletal meshes** (`data/meshes/*.stl`) alongside `data/skeletal_metrics.csv`, colors elements by log-scale $\mathrm{SMI}$, $\mathrm{SSI}$, or linear $\mathrm{HBCSR}$, supports **Anatomical View** and **Comparative Lineup** modes, and applies real-time **shaft bowing**, **longitudinal shortening**, and **cortical thinning** deformations while preserving $\mathrm{SMI} \cdot \mathrm{SSI} \equiv 1$ to IEEE-754 machine precision and exporting deformed `.stl`, `.obj`, and `.csv` cohorts for downstream clinical AI training.

---

## Mathematical Summary: SMI, SSI, and HBCSR

Given a 3D bone surface mesh aligned to its principal anatomical axis $\mathbf{e}_1$ via surface-area-weighted Principal Component Analysis (PCA), the pipeline extracts:

- **Anatomical length** $L > 0$ ($\mathrm{mm}$) along $\mathbf{e}_1$.
- **Midshaft cortical cross-sectional area** $A > 0$ ($\mathrm{mm}^2$) via orthogonal slicing across $45\%\text{--}55\%$ of $L$, subtracting endosteal medullary cavities via Green's theorem contour integration (`cortical_ratio` $f_c = A_{\mathrm{cortical}} / A_{\mathrm{outer}}$).
- **Effective bending second moment of area** $I = \tfrac{1}{2}(I_{\min} + I_{\max}) > 0$ ($\mathrm{mm}^4$), **radius of gyration** $r_g = \sqrt{I / A}$ ($\mathrm{mm}$), and **intrinsic slenderness** $\lambda = L / r_g = L \sqrt{A / I}$.

Let $(L_{\mathrm{ref}}, A_{\mathrm{ref}}, I_{\mathrm{ref}})$ denote the mean observables across the load-bearing axial reference set (`is_axial_ref == True`: `cervical_c4`, `thoracic_t7`, `lumbar_l3`, `sacrum`; $L_{\mathrm{ref}} = 53.00\text{ mm}$, $A_{\mathrm{ref}} = 791.04\text{ mm}^2$, $I_{\mathrm{ref}} = 7.083 \times 10^4\text{ mm}^4$, $\lambda_{\mathrm{ref}} = L_{\mathrm{ref}}\sqrt{A_{\mathrm{ref}}/I_{\mathrm{ref}}} = 5.6011$).

### Dimensionless Indices

| Index | Definition | Biomechanical Meaning |
| :--- | :--- | :--- |
| **$\mathrm{SMI}$** | $\dfrac{\lambda}{\lambda_{\mathrm{ref}}}$ | **Skeletal Mobility Index** — normalized kinematic lever reach per unit gyration radius |
| **$\mathrm{SSI}$** | $\dfrac{\lambda_{\mathrm{ref}}}{\lambda} = \dfrac{1}{\mathrm{SMI}}$ | **Skeletal Stability Index** — normalized Euler buckling & axial compressive stability |
| **$\mathrm{HBCSR}$** | $\dfrac{I / A^2}{I_{\mathrm{ref}} / A_{\mathrm{ref}}^2}$ | **Human Bone Comparative Structural Ratio** — scale-free cross-sectional tubular shape efficiency ($\Pi_2$) |
| **$\mathrm{HBCSR}_{\mathrm{axial}}$** | $\dfrac{A / L^2}{A_{\mathrm{ref}} / L_{\mathrm{ref}}^2}$ | Normalized gross axial tissue robusticity ($\Pi_1$) |
| **$\mathrm{HBCSR}_{\mathrm{flexural}}$** | $\dfrac{I / L^4}{I_{\mathrm{ref}} / L_{\mathrm{ref}}^4}$ | Normalized whole-bone flexural rigidity scaling |

### Exact Algebraic Closure Invariants

Across every skeletal element and under arbitrary parametric deformations:

1. **Exact Mobility–Stability Reciprocity:**
   $$\mathrm{SMI} \cdot \mathrm{SSI} \equiv 1 \qquad \left(\max_{i} |\mathrm{SMI}_i \cdot \mathrm{SSI}_i - 1| = 1.11 \times 10^{-16}\right)$$
2. **Flexural–Axial–Shape Closure:**
   $$\mathrm{HBCSR}_{\mathrm{flexural}} \equiv \mathrm{HBCSR}_{\mathrm{axial}}^2 \cdot \mathrm{HBCSR}$$
3. **Buckingham-$\Pi$ Stability Factorization:**
   $$\mathrm{SSI} \equiv \sqrt{\mathrm{HBCSR} \cdot \mathrm{HBCSR}_{\mathrm{axial}}}$$

Across the 17-bone validation cohort, $\mathrm{SMI}$ spans a **$20.6\times$ functional dynamic range** from **Lumbar Vertebra L3** ($\mathrm{SMI} = 0.864$, $\mathrm{SSI} = 1.157$) to **Fibula** ($\mathrm{SMI} = 17.765$, $\mathrm{SSI} = 0.056$), with appendicular limbs exhibiting **$8.89\times$** higher mean mobility than the axial reference column while hollow diaphyseal cortices achieve elevated $\mathrm{HBCSR}$ ($1.37\text{--}1.41$ mean in limbs vs. $0.77$ in axial reference centra).

---

## Repository Architecture

```text
skeletal-biomechanics-smi-ssi/
├── index.html                        # Root instant redirect to ./web/viewer/index.html (GitHub Pages entry)
├── .nojekyll                         # Ensures verbatim static ES-module & mesh serving on GitHub Pages
├── CITATION.cff                      # Citation File Format 1.2.0 metadata
├── LICENSE                           # MIT (code) + CC-BY-4.0 (3D meshes, CSV dataset, figures/tables)
├── README.md                         # Repository documentation & reproduction guide
├── src/
│   └── morphometrics/
│       ├── __init__.py               # Package exports
│       ├── analyzer.py               # STL/OBJ loader, surface-area PCA alignment, midshaft Green's theorem slicer
│       ├── indices.py                # SMI, SSI, HBCSR, HBCSR_axial, HBCSR_flexural & invariant validators
│       ├── synthetic_bones.py        # 17 watertight human bone builders + analytical test primitives
│       ├── pipeline.py               # CLI pipeline generating meshes & data/skeletal_metrics.csv
│       ├── run_pipeline.py           # Direct script entry point
│       ├── test_morphometrics.py     # 11 pytest unit & analytical invariance tests (SO(3), STL/OBJ, cavities)
│       └── requirements.txt          # Python dependencies (numpy, pandas, scipy, trimesh, shapely, rtree, pytest)
├── data/
│   ├── skeletal_metrics.csv          # 17-bone, 18-column morphometric & dimensionless index dataset
│   └── meshes/                       # 17 watertight anatomical .stl meshes + femur_sample.obj
├── web/
│   └── viewer/
│       ├── index.html                # Self-contained Three.js UI (zero external CDNs)
│       ├── styles.css                # High-contrast osteological workbench layout
│       ├── biomechanics.js           # Client-side PCA, real-time bowing/shortening/thinning & exact SMI*SSI=1
│       ├── app.js                    # WebGL scene, raycasting, custom STL/OBJ/CSV drop & deformed cohort export
│       ├── serve.py                  # Local zero-dependency Python HTTP server
│       └── vendor/                   # Bundled local Three.js r187 ES modules, loaders, and exporters
└── paper/
    ├── generate_tables.py            # Zero-dependency stdlib generator for LaTeX booktabs tables, macros & TikZ plots
    ├── main.tex                      # Wiley Biomechanics manuscript (100% driven by data/skeletal_metrics.csv)
    ├── main.pdf                      # Compiled publication-ready manuscript PDF
    ├── tables/                       # Auto-generated LaTeX tables, synchronized numeric macros & vector TikZ figures
    └── wiley_submission/             # Complete Wiley Research Exchange bundle (title page, cover letter, highlights, checklist, source zip)
```

---

## Quickstart & Reproducibility

### 1. Run the 3D Morphometrics Pipeline & Unit Tests

```bash
# Install Python dependencies (Python 3.9+)
pip install -r src/morphometrics/requirements.txt

# Regenerate all 17 watertight 3D bone meshes and data/skeletal_metrics.csv
python -m src.morphometrics.pipeline

# Run the analytical & rotation-invariance unit test suite (11/11 tests)
pytest -v src/morphometrics/
```

To analyze empirical clinical CT or micro-CT surface meshes (`.stl` or `.obj`), pass any watertight triangulated bone mesh directly to `analyze_bone_mesh(path)` in `src/morphometrics/analyzer.py` or drag-and-drop `.stl` / `.obj` files straight into the browser workbench.

### 2. Launch the Interactive 3D Viewer Locally

```bash
python web/viewer/serve.py --port 8000
```

Then open **`http://127.0.0.1:8000/`** (or `http://127.0.0.1:8000/web/viewer/index.html`) in any WebGL-capable browser.

### 3. Reproduce Manuscript Tables, Figures, and Wiley PDF Bundle

All quantitative tables, inline summary macros, and vector TikZ morphospace plots in `paper/` are generated deterministically from `data/skeletal_metrics.csv` using only the Python standard library:

```bash
# Regenerate paper/tables/*.tex from data/skeletal_metrics.csv
python paper/generate_tables.py

# Compile the manuscript PDF (2-pass pdflatex)
cd paper
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

The `paper/wiley_submission/` directory contains the separate Wiley Title Page (`title_page.pdf`), Editor-in-Chief Cover Letter (`cover_letter.pdf`), Research Highlights (`highlights_and_graphical_summary.md`), Wiley Research Exchange upload guide (`submission_checklist.md`), and clean LaTeX upload archive (`wiley_latex_source.zip`).

---

## License & Citation

- **Code (`src/`, `web/`, `paper/*.py`, `index.html`):** [MIT License](./LICENSE)
- **3D Meshes, Morphometric Dataset & Figures (`data/`, `paper/tables/`):** [CC-BY-4.0](./LICENSE)

If you build upon this framework or dataset, please cite the accompanying manuscript and repository metadata in [`CITATION.cff`](./CITATION.cff).
