# Research Highlights, Clinical Significance, and Graphical Summary

**Manuscript Title:** *A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton: Multi-Database 3D Validation and Human CT Benchmarking*  
**Repository:** <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>  
**Live Interactive 3D Viewer:** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>

---

## Research Highlights / Key Points (Wiley Submission Portal)

- **Multi-database real-anatomy validation:** Cross-validates dimensionless $\mathrm{SMI}/\mathrm{SSI}/\mathrm{HBCSR}$ across 82 entries from BodyParts3D (17 bones), OpenSim NMBL (15 bones), Imperial College 35-adult MR cohort (104 lower-limb meshes), VerSe vertebrae, and 9 verbatim Human CT/pQCT benchmarks ($\max|\mathrm{SMI}\cdot\mathrm{SSI}-1| = 1.11 \times 10^{-16}$).
- **Strong cross-database & Human CT concordance:** BodyParts3D and OpenSim agree at $\rho = 0.9964$ ($r_{\log} = 0.9926$; $\lambda_{\mathrm{ref}}$ within $0.38\%$ despite $77.7\%$ raw $I$ MAPE), while living-human limb/rib CT achieves $\mathrm{MAPE}_{\mathrm{SMI}} = 9.0\%$ and $\mathrm{MAPE}_L = 1.9\%$.
- **Stature variance cancellation across 35 living adults:** Across 155–193 cm human MR cohorts, $\mathrm{SMI}$ collapses inter-individual variance $3.1\times$–$5.0\times$ relative to raw bending moment $I$ ($49.9\%$–$54.1\%$ CV down to $10.1\%$–$16.9\%$ CV) without body-mass regressions.
- **Closed-form Differential Medullary Sensitivity Theorem:** Proves $\mathrm{SMI}$ shifts within a strict $-29.3\%$ envelope when medullary canals are omitted (empirical $-13.52\%$, $\rho = 0.9975$), whereas $\mathrm{HBCSR}$ amplifies by $\ge 4/f_c\times$ ($+129.5\%$ mean, up to $+358.7\%$ in Rib VII)—establishing $\mathrm{SMI}$ for surface scans and $\mathrm{HBCSR}$ for CT endosteal resorption screening.
- **Non-tubular structural insights & live WebGL workbench:** Quantifies the $2.35\times$ neural-arch vs. vertebral-body baseline shift and flat-plate anisotropy (scapula $\mathcal{A}_I = 37.6$), paired with an open browser-based Three.js deformity simulator exporting labeled STL/OBJ/CSV AI datasets.

---

## Clinical and Biomechanical Significance Statement

Raw diaphyseal area ($A$) and bending moment ($I$) exhibit $50\%$ inter-individual variability across healthy adults due to stature and body size. Evaluated across four open human 3D osteological repositories and peer-reviewed Human CT/pQCT cohorts, axial-normalized $\mathrm{SMI}/\mathrm{SSI}$ collapses stature-driven variance up to $5.0$-fold without requiring body-mass regressions and agrees closely across independent 3D atlases ($\rho = 0.9964$) and clinical limb CT ($\mathrm{MAPE} = 9.0\%$). Crucially, our closed-form Medullary Sensitivity Theorem proves that $\mathrm{SMI}$ remains robust on surface-only 3D scans (bounded within $-29.3\%$), whereas $\mathrm{HBCSR}$ is $\ge 4/f_c$ times more sensitive to endosteal resorption—making $\mathrm{HBCSR}$ a high-gain CT biomarker for osteoporotic cortical thinning while underscoring the need to separate vertebral centra from posterior neural arches and flat girdle plates.

---

## Graphical Abstract / Visual Summary (Wiley Online Library)

- **Visual Anchor 1 (`Figure 1` in `paper/main.pdf`):** Two-panel vector morphospace of the 17 real adult human BodyParts3D bones: (a) exact reciprocity locus $\mathrm{SMI}\cdot\mathrm{SSI} = 1$; (b) Buckingham-$\Pi$ decomposition ($\mathrm{HBCSR}_{\mathrm{axial}}$ vs. $\mathrm{HBCSR}$) with iso-$\mathrm{SMI}$ contours.
- **Visual Anchor 2 (`Figure 2` in `paper/main.pdf`):** Full-skeleton ranked $\mathrm{SMI}$ hierarchy from Cervical Vertebra C4 ($0.80$) to Fibula ($16.87$, $21.0\times$ dynamic range).
- **Visual Anchor 3 (`Figure 3` in `paper/main.pdf`):** Empirical cross-validation across OpenSim ($\rho = 0.9964$), Imperial 35-MR ($\pm 1$ SD), and Human CT literature alongside exact $0.00\%$-residual verification of Theorem 2's differential medullary sensitivity curves across 10 real tubular human bones.
- **Interactive Companion Visualization:** Live articulated real-anatomy Three.js 3D human skeleton with multi-database/CT inspector and deformity export at <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>.
