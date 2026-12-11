# Cover Letter — Wiley Biomechanics Submission

**Date:** December 11, 2026  
**To:** Editor-in-Chief, *Journal of Orthopaedic Research* / *International Journal for Numerical Methods in Biomedical Engineering* (John Wiley & Sons, Inc.)  
**Re:** Original Research Submission — *"A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton: Multi-Database 3D Validation and Human CT Benchmarking"*

---

Dear Editor-in-Chief,

We are pleased to submit our original research manuscript for consideration as an Original Research Article in Wiley's musculoskeletal and computational biomechanics portfolio.

Comparing cross-sectional bone mechanics across disparate skeletal regions, living adults of varied stature, and independent 3D anatomical databases remains hindered by geometric scaling: raw bending second moment $I$ varies by $\sim 50\%$ across healthy adults and spans orders of magnitude across bones. Moreover, whether external subperiosteal 3D surface meshes can validly substitute for endosteal CT segmentation lacks a closed-form mechanical law across the whole skeleton.

In this manuscript, we establish and empirically cross-validate a mathematically closed dimensionless framework across four open human 3D repositories and verbatim peer-reviewed Human CT/pQCT literature:

- **Exact Closure & Differential Medullary Sensitivity (Theorems 1–2):** Anchored to axial reference bones via Buckingham-$\Pi$ analysis, we prove exact closure ($\mathrm{SMI}\cdot\mathrm{SSI} \equiv 1$, $\mathrm{SSI} \equiv \sqrt{\mathrm{HBCSR}\cdot\mathrm{HBCSR}_{\mathrm{axial}}}$) and a closed-form Medullary Sensitivity Theorem proving that omitting medullary cavities shifts $\mathrm{SMI}$ within a strict $-29.3\%$ bound (empirical mean $-13.52\%$ across 10 tubular human bones, $\rho = 0.9975$) whereas $\mathrm{HBCSR}$ amplifies by $\ge 4/f_c\times$ (empirical mean $+129.5\%$, up to $+358.7\%$ in thin-walled Rib VII).
- **Multi-Database & Human CT Cross-Validation (82 entries, 8 cohorts):** Evaluated across 17 real adult human BodyParts3D meshes, 15 OpenSim NMBL meshes, 104 Imperial College London MR lower-limb meshes (35 living adults, 155–193 cm), 3 VerSe remeshed vertebrae, and 9 verbatim peer-reviewed Human CT/pQCT benchmarks, exact reciprocity holds to $1.11 \times 10^{-16}$. BodyParts3D and OpenSim agree at $\rho = 0.9964$ ($r_{\log} = 0.9926$; $\lambda_{\mathrm{ref}}$ within $0.38\%$ despite $77.7\%$ raw $I$ MAPE); living-human non-axial CT achieves $\mathrm{MAPE}_{\mathrm{SMI}} = 9.0\%$ ($\mathrm{MAPE}_L = 1.9\%$); and across 35 adults, $\mathrm{SMI}$ collapses stature-driven variance $3.1\times$–$5.0\times$ relative to raw $I$.
- **Candid Non-Tubular Findings & Open Live Workbench:** We explicitly report where complete 3D vertebrae with posterior neural arches diverge $2.35\times$ from clinical vertebral-body-only CT and how flat girdle plates (scapula $\mathcal{A}_I = 37.6$) motivate directional principal bounds $(\mathrm{SMI}_{\min}, \mathrm{SMI}_{\max})$. All Python code (15/15 `pytest` passing), curated real anatomical meshes, SHA-256 provenance logs, CSV-driven LaTeX scripts, and an interactive Three.js deformity workbench are openly available at <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>, with the live 3D viewer deployed at <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>.

We confirm that this manuscript is original, unpublished, and not under simultaneous consideration elsewhere. All authors approve this submission and declare no conflicts of interest. Because all human meshes and CT summaries derive exclusively from de-identified open-access repositories and published aggregate tables, IRB approval was not required.

Sincerely,

**Seemab Mehmood** (Corresponding Author)  
Computational Skeletal Biomechanics Laboratory, *[Insert Department, Institution, City, Country]*  
Email: *[Insert institutional email]* · GitHub: `@Seemab-Mehmood`
