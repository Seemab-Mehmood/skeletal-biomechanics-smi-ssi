# Research Highlights, Clinical Significance, and Graphical Summary

**Manuscript Title:** *A Dimensionless Skeletal Mobility–Stability Index (SMI/SSI) and Comparative Structural Ratios Across the Human Skeleton*  
**Repository:** <https://github.com/Seemab-Mehmood/skeletal-biomechanics-smi-ssi>  
**Live Interactive 3D Viewer:** <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>

---

## Research Highlights / Key Points (Wiley Submission Portal)

- **Scale-free dimensionless framework:** Formulates the Skeletal Mobility Index ($\mathrm{SMI}$), Skeletal Stability Index ($\mathrm{SSI}$), and $\mathrm{HBCSR}$ family via Buckingham-$\Pi$ analysis normalized to load-bearing axial reference bones.
- **Exact algebraic closure invariants:** Proves $\mathrm{SMI}\cdot\mathrm{SSI} \equiv 1$, $\mathrm{HBCSR}_{\mathrm{flexural}} \equiv \mathrm{HBCSR}_{\mathrm{axial}}^2 \cdot \mathrm{HBCSR}$, and $\mathrm{SSI} \equiv \sqrt{\mathrm{HBCSR}\cdot\mathrm{HBCSR}_{\mathrm{axial}}}$, verified to machine precision ($1.11 \times 10^{-16}$) across 17 human skeletal elements.
- **Axial-to-appendicular functional gradient:** Resolves a 20.6-fold mobility range from Lumbar Vertebra L3 ($\mathrm{SMI} = 0.86$, $\mathrm{SSI} = 1.16$) to Fibula ($\mathrm{SMI} = 17.77$, $\mathrm{SSI} = 0.06$), with appendicular limbs averaging $8.89\times$ higher mobility than axial reference bones.
- **Rotation-invariant 3D mesh pipeline:** Automated Python morphometrics (surface-area-weighted PCA, 45%–55% midshaft slicing, Green's theorem moments with medullary hole subtraction) with a zero-code drop-in protocol for empirical CT/micro-CT cohorts.
- **Interactive WebGL deformity workbench:** Browser-based Three.js simulator applying real-time shaft bowing, shortening, and cortical thinning with paired STL/OBJ/CSV export for orthopaedic AI training datasets.

---

## Clinical and Biomechanical Significance Statement

Evaluating skeletal stability across patients, pediatric growth stages, or anatomical regions using dimensional properties ($A$, $I$) is confounded by body size and stature. By normalizing Euler–Bernoulli slenderness and cross-sectional shape efficiency against an organism's own load-bearing axial baseline, the $\mathrm{SMI}/\mathrm{SSI}/\mathrm{HBCSR}$ framework decouples axial compressive stockiness from tubular cortical distribution efficiency in a scale-free, exact algebraic system. Clinically, tracking $(\mathrm{HBCSR}_{\mathrm{axial}}, \mathrm{HBCSR}, \mathrm{SMI})$ distinguishes periosteal adaptation from osteoporotic endosteal thinning and quantifies progressive angular or length deformities without body-mass regression error, while the open-source WebGL deformation workbench generates biomechanically ground-truthed 3D meshes to train orthopaedic fracture-risk and dysplasia AI models.

---

## Graphical Abstract / Visual Summary (Wiley Online Library)

- **Visual Anchor 1 (`Figure 1` in `paper/main.pdf`):** Two-panel vector morphospace generated directly from `data/skeletal_metrics.csv`: (a) log–log reciprocity locus demonstrating all 17 human skeletal elements lying identically on $\mathrm{SMI}\cdot\mathrm{SSI} = 1$ separating stability-dominant axial vertebrae from mobility-dominant appendicular long shafts; (b) Buckingham-$\Pi$ structural morphospace plotting normalized axial robusticity ($\mathrm{HBCSR}_{\mathrm{axial}} \propto A/L^2$) against cross-sectional shape efficiency ($\mathrm{HBCSR} \propto I/A^2$) with diagonal iso-$\mathrm{SMI}$ contours illustrating how tubular hollow shafts and planar girdles elevate $\mathrm{HBCSR}$ to compensate for slenderness.
- **Visual Anchor 2 (`Figure 2` in `paper/main.pdf`):** Full-skeleton ranked hierarchy of $\mathrm{SMI}$ across all 17 elements color-coded by anatomical region relative to the axial baseline ($\mathrm{SMI} = 1$).
- **Interactive Companion Visualization:** Readers and reviewers can inspect all 17 3D bone meshes interactively, toggle $\mathrm{SMI}/\mathrm{SSI}/\mathrm{HBCSR}$ color maps, simulate bowing/shortening/cortical thinning, and export deformed STL/OBJ/CSV datasets directly in the browser at <https://seemab-mehmood.github.io/skeletal-biomechanics-smi-ssi/web/viewer/>.
