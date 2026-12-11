# Cover Letter — Wiley Biomechanics Submission

**Date:** December 11, 2026  
**To:** Editor-in-Chief, *Journal of Orthopaedic Research* / *International Journal for Numerical Methods in Biomedical Engineering* (John Wiley & Sons, Inc.)  
**Re:** Submission of Original Research Manuscript — *"A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton"*

---

Dear Editor-in-Chief,

We are pleased to submit our original research manuscript entitled **"A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton"** for consideration as an Original Research Article in Wiley's musculoskeletal and computational biomechanics portfolio.

Comparing structural biomechanics across anatomically disparate human bones, pediatric growth stages, or osteological collections remains hindered by geometric scaling: raw cross-sectional area $A$ ($\mathrm{mm}^2$) and second moments of area $I$ ($\mathrm{mm}^4$) vary by orders of magnitude with linear size and typically require external body-mass regression equations. Furthermore, geometric deep learning models for orthopaedic fracture-risk assessment and skeletal dysplasia screening face severe shortages of quantitatively labeled 3D bone meshes spanning controlled pathological deformities.

In this manuscript, we present a mathematically closed, scale-free biomechanical framework paired with an open-source computational and interactive visualization ecosystem:

- **Exact Dimensionless Theory (Theorem 1):** Using Buckingham-$\Pi$ dimensional analysis anchored to the load-bearing axial reference skeleton ($\lambda_{\mathrm{ref}} = 5.60$), we formulate the Skeletal Mobility Index ($\mathrm{SMI} = \lambda/\lambda_{\mathrm{ref}}$), Skeletal Stability Index ($\mathrm{SSI} = \lambda_{\mathrm{ref}}/\lambda$), and Human Bone Comparative Structural Ratio family ($\mathrm{HBCSR}$, $\mathrm{HBCSR}_{\mathrm{axial}}$, $\mathrm{HBCSR}_{\mathrm{flexural}}$), proving three exact closure invariants: $\mathrm{SMI}\cdot\mathrm{SSI} \equiv 1$, $\mathrm{HBCSR}_{\mathrm{flexural}} \equiv \mathrm{HBCSR}_{\mathrm{axial}}^2 \cdot \mathrm{HBCSR}$, and $\mathrm{SSI} \equiv \sqrt{\mathrm{HBCSR}\cdot\mathrm{HBCSR}_{\mathrm{axial}}}$.
- **Automated 3D Morphometrics & Methodological Transparency:** We implement a deterministic, rotation-invariant Python pipeline (surface-area-weighted PCA alignment, midshaft orthogonal slicing, and Green's theorem polygon moments with medullary cavity subtraction) verified by automated unit tests (11/11 passing) and benchmarked across 17 watertight parametric synthetic skeletal meshes (4 load-bearing axial reference elements). Across this validation cohort, $\mathrm{SMI}$ spans a 20.6-fold functional dynamic range from Lumbar Vertebra L3 ($\mathrm{SMI} = 0.86$, $\mathrm{SSI} = 1.16$) to Fibula ($\mathrm{SMI} = 17.77$, $\mathrm{SSI} = 0.06$), with appendicular limbs showing $8.89\times$ higher mean mobility than axial references and reciprocity error $1.11 \times 10^{-16}$. We explicitly document the synthetic validation design and include a four-step zero-code drop-in protocol for empirical clinical CT and micro-CT osteological cohorts.
- **Open Reproducibility & Live WebGL Workbench:** All Python morphometrics source code, synthetic meshes, CSV-driven LaTeX manuscript tables/figures, and a zero-CDN Three.js deformation simulator (real-time shaft bowing, shortening, cortical thinning, and paired STL/OBJ/CSV export for AI training) are openly archived at <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>, with the live interactive 3D viewer accessible without installation at <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>.

We confirm that this manuscript is original, has not been published previously, and is not under simultaneous consideration by any other journal. All authors have reviewed and approved the final manuscript and agree to its submission. The author declares no conflicts of interest or competing financial interests. Because this study utilizes exclusively analytical primitives and programmatically generated synthetic 3D bone meshes with no human participants, cadaveric specimens, or animal subjects, institutional ethics review was not required.

Thank you for your time and editorial consideration. We look forward to your feedback and the peer-review process.

Sincerely,

**Seemab Mehmood** (Corresponding Author)  
Computational Skeletal Biomechanics Laboratory  
*[Insert Department, Institution, City, Country]*  
Email: *[Insert institutional email]* | GitHub: `@Seemab-Mehmood`
