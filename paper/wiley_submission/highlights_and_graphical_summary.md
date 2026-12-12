# Research Highlights, Plain-Language Summary, Clinical Significance, and Graphical Abstract

**Manuscript Title:** *A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton: Multi-Database 3D Validation and Human CT Benchmarking*  
**Repository:** <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>  
**Live Interactive 3D Viewer:** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>

---

## Research Highlights / Key Points (Wiley Submission Portal)

- **Multi-database & 602-human real-anatomy validation:** Cross-validates dimensionless SMI/SSI/HBCSR across **602 strictly de-duplicated human individuals** (388 living, 214 cadaveric/skeletal) and **930 evaluated bone scans/3D meshes** spanning 4 open 3D databases (37 humans, 139 meshes: BodyParts3D, OpenSim NMBL, Imperial 35-adult MR, VerSe) and 12 peer-reviewed Human CT/pQCT/HR-pQCT/micro-CT studies (565 de-duplicated humans, 791 scans; max |SMI · SSI − 1| = 1.11 × 10⁻¹⁶).
- **Strong cross-database & Human CT concordance:** BodyParts3D and OpenSim agree at Spearman ρ = 0.9964 (log–log r = 0.9926; axial baseline λ_ref within 0.38% despite 77.7% raw I MAPE), while living-human limb and rib CT achieves MAPE_SMI = 9.0% and MAPE_L = 1.9%.
- **3×–5× height & body-size noise cancellation across 35 living adults:** Across adults spanning 155–193 cm (104 lower-limb MR bones), SMI collapses inter-individual dispersion 3.1×–5.0× relative to raw bending stiffness I (49.9%–54.1% CV down to 10.1%–16.9% CV) without needing patient body-weight regressions.
- **Closed-form Differential Medullary Sensitivity Theorem:** Proves outer 3D surface scans suffice for SMI (strictly bounded within −29.3%; empirical mean −13.52%, ρ = 0.9975), whereas HBCSR carries a ≥ 4/f_c× amplification gain (+129.5% mean, up to +358.7% in Rib VII)—establishing HBCSR as a high-gain CT biomarker of internal cortical thinning.
- **Candid non-tubular insights & live WebGL AI workbench:** Quantifies the 2.35× neural-arch vs. vertebral-body baseline shift and flat-plate anisotropy (scapula I_max/I_min = 37.6×), paired with an open browser-based Three.js deformity simulator exporting deformed STL/OBJ meshes and 27-column CSV datasets for medical AI.

---

## Plain-Language Summary (The Pillar vs. Lever Framework)

Every bone in the human body balances two competing mechanical jobs: **stability** (resisting heavy crushing loads, like a short, thick architectural pillar in the spine) and **mobility** (swinging quickly and far with minimal weight, like a long, slender lever in the arm or leg). Directly comparing raw bone measurements in millimeters (mm, mm², mm⁴) is misleading because a 5.6 cm neck vertebra cannot be judged on the same raw ruler as a 44 cm thigh bone, and raw bending stiffness (I) swings by roughly 50% across healthy adults simply because a 193 cm (6'4") person has larger bones than a 155 cm (5'1") person.

Here we introduce a universal, unit-free ruler anchored to an individual's own spine: the **Skeletal Mobility Index (SMI)** scores lever-like slenderness, the **Skeletal Stability Index (SSI = 1/SMI)** scores pillar-like robustness with an exact balance (SMI · SSI = 1), and the **Comparative Structural Ratio (HBCSR)** measures hollow bicycle-tube or I-beam efficiency—how far bone material is pushed away from the center to resist bending without adding extra mass. Tested across **602 unique human individuals** (565 participants/donors across 12 published hospital CT/pQCT/micro-CT studies plus 37 directly scanned 3D subjects; 930 evaluated bones in total), this scale removes up to 5× of stature noise without needing body weight, proves that outer 3D surface scans are sufficient to measure SMI, and reveals that HBCSR acts as a high-sensitivity CT detector of internal marrow-wall thinning (such as osteoporosis).

---

## Clinical and Biomechanical Significance Statement

Raw diaphyseal area (A) and bending moment (I) exhibit ~50% inter-individual variability across healthy adults due to stature and body size. Evaluated across 602 strictly de-duplicated human individuals (388 living, 214 cadaveric/skeletal; 930 evaluated bone scans/3D meshes spanning 4 open 3D repositories and 12 peer-reviewed Human CT/pQCT/micro-CT studies), axial-normalized SMI/SSI collapses stature-driven variance up to 5.0-fold without requiring body-mass regressions and agrees closely across independent 3D atlases (ρ = 0.9964) and clinical limb CT (MAPE = 9.0%). Crucially, our closed-form Medullary Sensitivity Theorem proves that SMI remains robust on surface-only 3D scans (bounded within −29.3%), whereas HBCSR is ≥ 4/f_c times more sensitive to endosteal resorption—making HBCSR a high-gain CT biomarker for osteoporotic cortical thinning while underscoring the need to separate vertebral centra from posterior neural arches and flat girdle plates.

---

## Why This Work Is Novel & Key Takeaways

1. **Unified Whole-Skeleton Dimensionless Ruler (SMI · SSI = 1):** Places vertebrae, girdles, ribs, and limbs on one mathematically closed, body-weight-free scale spanning a 21.0× functional ladder (C4 vertebra 0.80 to fibula 16.87).
2. **First Closed-Form Medullary Sensitivity Law (Theorem 2):** Proves to 0.00% empirical residual why external surface scans suffice for SMI/SSI while internal CT segmentation is essential for HBCSR.
3. **Open 3D Clinical Deformity Simulator & AI Data Engine:** Zero-backend Three.js workbench applying real-time shaft bowing, shortening, and cortical thinning to real anatomical meshes with one-click STL/OBJ/CSV export.

---

## Graphical Abstract / Visual Summary (Wiley Online Library)

- **Figure 1 (`paper/figures/fig1_tradeoff.png`, 300 DPI):** Two-panel morphospace of the 17 real adult human BodyParts3D bones showing (a) the exact reciprocity locus SMI · SSI = 1 and (b) Buckingham-Π decomposition (HBCSR_axial vs. HBCSR) with iso-SMI contours.
- **Figure 2 (`paper/figures/fig2_bone_ranking.png`, 300 DPI):** Full-skeleton ranked SMI ladder from Cervical Vertebra C4 (0.80) to Fibula (16.87, 21.0× dynamic range).
- **Figure 3 (`paper/figures/fig3_ct_validation.png`, 300 DPI):** Multi-database and Human CT cross-validation (OpenSim ρ = 0.9964, Imperial 35-MR ± 1 SD, Human CT literature) alongside exact 0.00%-residual verification of Theorem 2's differential medullary sensitivity curves across 10 real tubular human bones.
- **Interactive Companion Visualization:** Live articulated real-anatomy Three.js 3D human skeleton at <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>.
