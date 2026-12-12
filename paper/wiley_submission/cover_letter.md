# Cover Letter — Wiley Biomechanics Submission

**Date:** December 12, 2026  
**To:** Editor-in-Chief, *Journal of Orthopaedic Research* / *International Journal for Numerical Methods in Biomedical Engineering* (John Wiley & Sons, Inc.)  
**Re:** Original Research Submission — *"A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton: Multi-Database 3D Validation and Human CT Benchmarking"*

---

Dear Editor-in-Chief,

We are pleased to submit our original research manuscript for consideration as an Original Research Article in Wiley's musculoskeletal and computational biomechanics portfolio. Both a publication-ready Microsoft Word (`.docx`) submission package (with embedded 300-DPI figures and standalone high-resolution figure files) and a synchronized LaTeX source bundle are provided for editorial and production convenience.

Every bone in the human skeleton balances two competing mechanical roles: pillar-like load stability in the spine versus lever-like kinematic mobility in the limbs. Yet comparing bone mechanics across disparate skeletal regions, adults of varying stature, and independent 3D anatomical archives remains confounded by geometric scaling: raw bending stiffness (I) varies by roughly 50% across healthy adults simply due to height and spans orders of magnitude across bones. Moreover, whether external 3D surface scans can validly substitute for endosteal CT segmentation has lacked a closed-form mechanical law across the whole skeleton.

In this manuscript, we establish and empirically cross-validate a mathematically closed dimensionless framework across **602 strictly de-duplicated human individuals** (388 living adults/patients and 214 cadaveric/skeletal donors; **930 evaluated bone scans and 3D meshes** spanning 4 open 3D repositories [37 humans, 139 meshes] and 12 peer-reviewed Human CT/pQCT/HR-pQCT/micro-CT studies [565 de-duplicated humans, 791 scans]), paired with a Plain-Language Summary and clinical takeaways for multidisciplinary readership:

- **Unified Whole-Skeleton Scale & Differential Medullary Sensitivity (Theorems 1–2):** Anchored to an individual's own axial skeleton via Buckingham-Π analysis without requiring body weight, our framework obeys exact reciprocity (SMI · SSI = 1, max residual 1.11 × 10⁻¹⁶ across 82 database–element entries) and proves a closed-form Medullary Sensitivity Law: omitting the internal marrow cavity shifts SMI within a strict −29.3% envelope (empirical mean −13.52%, ρ = 0.9975, validating external 3D surface scans for SMI/SSI), whereas HBCSR amplifies by ≥ 4/f_c× (empirical mean +129.5%, up to +358.7% in Rib VII)—establishing HBCSR as a high-gain CT biomarker for osteoporotic endosteal resorption.
- **Multi-Database & Hospital CT Cross-Validation (602 unique humans, 930 evaluated bones):** Evaluated across BodyParts3D (1 adult male MRI, 17 bones), Stanford OpenSim NMBL (1 adult skeleton, 15 bones), Imperial College London's 35-adult MR cohort (35 volunteers, 104 lower-limb meshes, 155–193 cm), VerSe remeshed vertebrae (0 new humans, 3 meshes), and 12 published Human CT/pQCT/micro-CT studies (565 strictly de-duplicated humans: 352 living + 213 cadaveric/skeletal, 791 bone scans), BodyParts3D and OpenSim agree at ρ = 0.9964 (log–log r = 0.9926; axial baseline λ_ref within 0.38% despite 77.7% raw I MAPE); living-human limb/rib CT achieves MAPE_SMI = 9.0% (MAPE_L = 1.9%); and across 35 adults, SMI collapses stature-driven variance 3.1×–5.0× relative to raw I (femur CV 49.9% down to 10.1%).
- **Candid Non-Tubular Insights & Open Live 3D Workbench:** We transparently report where complete 3D vertebrae with posterior neural arches diverge 2.35× from vertebral-body-only clinical CT and how flat blades (scapula anisotropy 37.6×) motivate directional bounds (SMI_min, SMI_max). All Python code (16/16 `pytest` passing), real anatomical meshes, SHA-256 provenance and human sample inventory logs, automated LaTeX/Word generators, and an interactive browser-based Three.js deformity simulator (exporting STL/OBJ/CSV AI training data) are openly available at <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>, with the live 3D viewer deployed at <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>.

We confirm that this manuscript is original, unpublished, and not under simultaneous consideration elsewhere. All authors approve this submission and declare no conflicts of interest. Because all human meshes and CT summaries derive exclusively from de-identified open-access repositories and published aggregate tables, IRB approval was not required.

Sincerely,

**Seemab Mehmood** (Corresponding Author)  
Computational Skeletal Biomechanics Laboratory, *[Insert Department, Institution, City, Country]*  
Email: *[Insert institutional email]* · GitHub: `@Seemab-Mehmood`
