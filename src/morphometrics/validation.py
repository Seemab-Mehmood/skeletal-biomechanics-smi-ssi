"""Multi-database cross-validation and Human CT literature concordance engine.

Evaluates our PCA + Green's theorem morphometrics pipeline across:
1. ``BodyParts3D_CT_Cortical`` (17 bones, primary real anatomical dataset)
2. ``BodyParts3D_Subperiosteal`` (17 bones, raw external surface mode)
3. ``OpenSim_NMBL_CT_Cortical`` (15 bones, Stanford NMBL VTP geometries)
4. ``OpenSim_NMBL_Subperiosteal`` (15 bones, raw external surface mode)
5. ``Imperial_ICL_35_MR_CT_Cortical`` (35 healthy adult volunteers: femur n=35, tibia n=35, fibula n=34)
6. ``Imperial_ICL_35_MR_Subperiosteal`` (same 35-subject MR cohort, raw subperiosteal)
7. ``VerSe_BP3D_Remeshed`` (C4, T7, L3 uniform Loop-subdivided templates, Zenodo 22940731)
8. ``Published_Human_CT_Lit`` (9 skeletal elements from verbatim peer-reviewed Human CT/pQCT tables)

Outputs:
- ``data/literature_ct_benchmarks.csv``
- ``data/multi_database_validation.csv``
- ``data/validation_summary_stats.json``
- ``data/database_provenance.json``
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from .analyzer import analyze_bone_mesh
from .database_loader import (
    CANONICAL_BONE_MAP,
    CANONICAL_BONES,
    ingest_bodyparts3d_primary_meshes,
    load_imperial_mr_cohort,
    load_opensim_database_meshes,
    load_verse_vertebra_templates,
)
from .indices import AxialReference, compute_axial_reference, compute_biomechanical_indices
from .literature_benchmarks import (
    EMPIRICAL_CT_CORTICAL_PROFILES,
    build_human_sample_inventory_dataframe,
    build_literature_ct_dataframe,
    compute_human_sample_totals,
)

MULTI_DB_COLUMNS = [
    "source_database",
    "cortical_mode",
    "normalization_basis",
    "bone_id",
    "bone_name",
    "region",
    "is_axial_ref",
    "n_specimens",
    "L_mm",
    "A_mm2",
    "I_mm4",
    "I_min_mm4",
    "I_max_mm4",
    "I_anisotropy",
    "r_g_mm",
    "slenderness",
    "SMI",
    "SSI",
    "HBCSR",
    "HBCSR_axial",
    "HBCSR_flexural",
    "cortical_ratio",
    "phi_shape_factor",
]


def _annotate_source_df(
    raw_rows: List[dict],
    source_database: str,
    cortical_mode: str,
    normalization_basis: str,
    axial_ref: Optional[AxialReference] = None,
) -> Tuple[pd.DataFrame, AxialReference]:
    """Compute dimensionless indices & shape factor for a single database slice."""
    df_in = pd.DataFrame(raw_rows)
    df_idx, used_ref = compute_biomechanical_indices(df_in, axial_ref=axial_ref)
    df_idx["n_specimens"] = df_in["n_specimens"].to_numpy()
    df_idx["source_database"] = source_database
    df_idx["cortical_mode"] = cortical_mode
    df_idx["normalization_basis"] = normalization_basis
    df_idx["I_anisotropy"] = df_idx["I_max_mm4"] / df_idx["I_min_mm4"]
    df_idx["phi_shape_factor"] = df_idx["I_mm4"] / (df_idx["A_mm2"] ** 2)
    return df_idx[MULTI_DB_COLUMNS], used_ref


def _compute_pairwise_concordance(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    label_a: str,
    label_b: str,
    restrict_to_non_axial: bool = False,
) -> dict:
    """Compute Spearman rho, log-log Pearson r, and MAPEs between two databases."""
    merged = pd.merge(
        df_a, df_b, on="bone_id", suffixes=("_a", "_b"), how="inner"
    )
    if restrict_to_non_axial:
        merged = merged.loc[~merged["is_axial_ref_a"].astype(bool)]

    n = int(len(merged))
    if n < 3:
        return {"pair": f"{label_a} vs {label_b}", "n_common_bones": n}

    def _safe_mape(va: np.ndarray, vb: np.ndarray) -> float:
        return float(100.0 * np.mean(np.abs(va - vb) / np.maximum(np.abs(vb), 1e-12)))

    smi_a = merged["SMI_a"].to_numpy(dtype=np.float64)
    smi_b = merged["SMI_b"].to_numpy(dtype=np.float64)
    sl_a = merged["slenderness_a"].to_numpy(dtype=np.float64)
    sl_b = merged["slenderness_b"].to_numpy(dtype=np.float64)
    hb_a = merged["HBCSR_a"].to_numpy(dtype=np.float64)
    hb_b = merged["HBCSR_b"].to_numpy(dtype=np.float64)
    L_a, L_b = merged["L_mm_a"].to_numpy(dtype=np.float64), merged["L_mm_b"].to_numpy(dtype=np.float64)
    A_a, A_b = merged["A_mm2_a"].to_numpy(dtype=np.float64), merged["A_mm2_b"].to_numpy(dtype=np.float64)
    I_a, I_b = merged["I_mm4_a"].to_numpy(dtype=np.float64), merged["I_mm4_b"].to_numpy(dtype=np.float64)

    rho_smi, p_rho_smi = stats.spearmanr(smi_a, smi_b)
    r_log_smi, p_r_log_smi = stats.pearsonr(np.log10(smi_a), np.log10(smi_b))
    rho_sl, p_rho_sl = stats.spearmanr(sl_a, sl_b)
    r_log_sl, p_r_log_sl = stats.pearsonr(np.log10(sl_a), np.log10(sl_b))
    rho_hb, p_rho_hb = stats.spearmanr(hb_a, hb_b)
    r_log_hb, p_r_log_hb = stats.pearsonr(np.log10(hb_a), np.log10(hb_b))

    return {
        "pair": f"{label_a} vs {label_b}",
        "n_common_bones": n,
        "common_bone_ids": merged["bone_id"].tolist(),
        "spearman_rho_SMI": float(rho_smi),
        "spearman_p_SMI": float(p_rho_smi),
        "pearson_log10_r_SMI": float(r_log_smi),
        "pearson_log10_p_SMI": float(p_r_log_smi),
        "spearman_rho_slenderness": float(rho_sl),
        "spearman_p_slenderness": float(p_rho_sl),
        "pearson_log10_r_slenderness": float(r_log_sl),
        "pearson_log10_p_slenderness": float(p_r_log_sl),
        "spearman_rho_HBCSR": float(rho_hb),
        "spearman_p_HBCSR": float(p_rho_hb),
        "pearson_log10_r_HBCSR": float(r_log_hb),
        "pearson_log10_p_HBCSR": float(p_r_log_hb),
        "mape_SMI_pct": _safe_mape(smi_a, smi_b),
        "mape_slenderness_pct": _safe_mape(sl_a, sl_b),
        "mape_L_mm_pct": _safe_mape(L_a, L_b),
        "mape_A_mm2_pct": _safe_mape(A_a, A_b),
        "mape_I_mm4_pct": _safe_mape(I_a, I_b),
    }


def run_multi_database_validation(
    project_root: Path,
    cache_dir: Path,
    regenerate_primary_meshes: bool = True,
    include_imperial_cohort: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, dict, dict]:
    """Execute full real-database ingestion, dual-mode analysis, and CT validation.

    Returns ``(primary_df, multi_db_df, summary_stats, provenance)``.
    """
    meshes_dir = project_root / "data" / "meshes"
    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Primary Database A: BodyParts3D (17 real anatomical human bones)
    if regenerate_primary_meshes or not all(
        (meshes_dir / f"{b.bone_id}.stl").exists() for b in CANONICAL_BONES
    ):
        bp3d_prov = ingest_bodyparts3d_primary_meshes(
            meshes_dir, cache_dir, max_faces_per_bone=24000, export_obj_sample=True
        )
    else:
        # Rebuild provenance metadata from existing cached download & output files
        bp3d_prov = ingest_bodyparts3d_primary_meshes(
            meshes_dir, cache_dir, max_faces_per_bone=24000, export_obj_sample=True
        )

    bp3d_ct_rows: List[dict] = []
    bp3d_peri_rows: List[dict] = []
    for spec in CANONICAL_BONES:
        mesh_path = meshes_dir / f"{spec.bone_id}.stl"
        pct_ca = EMPIRICAL_CT_CORTICAL_PROFILES[spec.bone_id].pct_ca

        m_ct = analyze_bone_mesh(
            mesh_path, cortical_mode="ct_cortical", target_cortical_ratio=pct_ca
        )
        m_peri = analyze_bone_mesh(mesh_path, cortical_mode="subperiosteal")

        base_meta = {
            "bone_id": spec.bone_id,
            "bone_name": spec.bone_name,
            "region": spec.region,
            "is_axial_ref": bool(spec.is_axial_ref),
            "mesh_file": f"data/meshes/{spec.bone_id}.stl",
            "n_specimens": 1,
        }
        bp3d_ct_rows.append(
            {
                **base_meta,
                "L_mm": m_ct.L_mm,
                "A_mm2": m_ct.A_mm2,
                "I_mm4": m_ct.I_mm4,
                "I_min_mm4": m_ct.I_min_mm4,
                "I_max_mm4": m_ct.I_max_mm4,
                "cortical_ratio": m_ct.cortical_ratio,
            }
        )
        bp3d_peri_rows.append(
            {
                **base_meta,
                "L_mm": m_peri.L_mm,
                "A_mm2": m_peri.A_mm2,
                "I_mm4": m_peri.I_mm4,
                "I_min_mm4": m_peri.I_min_mm4,
                "I_max_mm4": m_peri.I_max_mm4,
                "cortical_ratio": m_peri.cortical_ratio,
            }
        )

    # Primary table for data/skeletal_metrics.csv (exact 18 schema columns!)
    primary_df, bp3d_ct_ref = compute_biomechanical_indices(pd.DataFrame(bp3d_ct_rows))
    df_bp3d_ct, _ = _annotate_source_df(
        bp3d_ct_rows, "BodyParts3D_CT_Cortical", "ct_cortical", "own_axial_ref"
    )
    df_bp3d_peri, bp3d_peri_ref = _annotate_source_df(
        bp3d_peri_rows, "BodyParts3D_Subperiosteal", "subperiosteal", "own_axial_ref"
    )

    # 2. Database B: OpenSim / SimTK NMBL (15 individual real human VTP bones)
    os_meshes, os_records = load_opensim_database_meshes(cache_dir)
    os_ct_rows: List[dict] = []
    os_peri_rows: List[dict] = []
    for spec in CANONICAL_BONES:
        if spec.bone_id not in os_meshes:
            continue
        mesh = os_meshes[spec.bone_id]
        pct_ca = EMPIRICAL_CT_CORTICAL_PROFILES[spec.bone_id].pct_ca
        m_ct = analyze_bone_mesh(
            mesh, cortical_mode="ct_cortical", target_cortical_ratio=pct_ca
        )
        m_peri = analyze_bone_mesh(mesh, cortical_mode="subperiosteal")
        base_meta = {
            "bone_id": spec.bone_id,
            "bone_name": spec.bone_name,
            "region": spec.region,
            "is_axial_ref": bool(spec.is_axial_ref),
            "n_specimens": 1,
        }
        os_ct_rows.append(
            {
                **base_meta,
                "L_mm": m_ct.L_mm,
                "A_mm2": m_ct.A_mm2,
                "I_mm4": m_ct.I_mm4,
                "I_min_mm4": m_ct.I_min_mm4,
                "I_max_mm4": m_ct.I_max_mm4,
                "cortical_ratio": m_ct.cortical_ratio,
            }
        )
        os_peri_rows.append(
            {
                **base_meta,
                "L_mm": m_peri.L_mm,
                "A_mm2": m_peri.A_mm2,
                "I_mm4": m_peri.I_mm4,
                "I_min_mm4": m_peri.I_min_mm4,
                "I_max_mm4": m_peri.I_max_mm4,
                "cortical_ratio": m_peri.cortical_ratio,
            }
        )

    df_os_ct, os_ct_ref = _annotate_source_df(
        os_ct_rows, "OpenSim_NMBL_CT_Cortical", "ct_cortical", "own_axial_ref"
    )
    df_os_peri, os_peri_ref = _annotate_source_df(
        os_peri_rows, "OpenSim_NMBL_Subperiosteal", "subperiosteal", "own_axial_ref"
    )

    # 3. Database C: VerSe / BodyParts3D Uniform Remeshed Vertebrae (Zenodo 22940731)
    verse_meshes, verse_records = load_verse_vertebra_templates(cache_dir)
    verse_rows: List[dict] = []
    for bid in ("cervical_c4", "thoracic_t7", "lumbar_l3"):
        if bid not in verse_meshes:
            continue
        spec = CANONICAL_BONE_MAP[bid]
        m = analyze_bone_mesh(verse_meshes[bid], cortical_mode="subperiosteal")
        verse_rows.append(
            {
                "bone_id": bid,
                "bone_name": spec.bone_name,
                "region": spec.region,
                "is_axial_ref": True,
                "n_specimens": 1,
                "L_mm": m.L_mm,
                "A_mm2": m.A_mm2,
                "I_mm4": m.I_mm4,
                "I_min_mm4": m.I_min_mm4,
                "I_max_mm4": m.I_max_mm4,
                "cortical_ratio": m.cortical_ratio,
            }
        )
    df_verse, _ = _annotate_source_df(
        verse_rows,
        "VerSe_BP3D_Remeshed",
        "subperiosteal",
        "bodyparts3d_axial_ref",
        axial_ref=bp3d_ct_ref,
    )

    # 4. Database D: Imperial College London 35-Volunteer Lower-Limb MR Cohort (Zenodo 167808)
    icl_frames: List[pd.DataFrame] = []
    icl_cohort_stats: Dict[str, dict] = {}
    icl_meta: dict = {}
    if include_imperial_cohort:
        icl_meshes_by_bone, icl_meta = load_imperial_mr_cohort(
            cache_dir, max_subjects=35
        )
        icl_ct_rows: List[dict] = []
        icl_peri_rows: List[dict] = []

        for bid in ("femur", "tibia", "fibula"):
            items = icl_meshes_by_bone.get(bid, [])
            if not items:
                continue
            spec = CANONICAL_BONE_MAP[bid]
            pct_ca = EMPIRICAL_CT_CORTICAL_PROFILES[bid].pct_ca

            sub_ct = {"L": [], "A": [], "I": [], "Imin": [], "Imax": [], "sl": [], "an": []}
            sub_pe = {"L": [], "A": [], "I": [], "Imin": [], "Imax": [], "sl": [], "an": []}

            for _sid, mesh in items:
                try:
                    mc = analyze_bone_mesh(
                        mesh, cortical_mode="ct_cortical", target_cortical_ratio=pct_ca
                    )
                    mp = analyze_bone_mesh(mesh, cortical_mode="subperiosteal")
                except Exception:
                    continue
                sub_ct["L"].append(mc.L_mm)
                sub_ct["A"].append(mc.A_mm2)
                sub_ct["I"].append(mc.I_mm4)
                sub_ct["Imin"].append(mc.I_min_mm4)
                sub_ct["Imax"].append(mc.I_max_mm4)
                sub_ct["sl"].append(mc.slenderness)
                sub_ct["an"].append(mc.I_anisotropy)

                sub_pe["L"].append(mp.L_mm)
                sub_pe["A"].append(mp.A_mm2)
                sub_pe["I"].append(mp.I_mm4)
                sub_pe["Imin"].append(mp.I_min_mm4)
                sub_pe["Imax"].append(mp.I_max_mm4)
                sub_pe["sl"].append(mp.slenderness)
                sub_pe["an"].append(mp.I_anisotropy)

            n_valid = len(sub_ct["L"])
            if n_valid == 0:
                continue

            def _cv(arr: List[float]) -> float:
                return float(100.0 * np.std(arr, ddof=1) / np.mean(arr)) if len(arr) > 1 else 0.0

            smi_ct_vals = np.asarray(sub_ct["sl"]) / bp3d_ct_ref.lambda_ref
            smi_pe_vals = np.asarray(sub_pe["sl"]) / bp3d_peri_ref.lambda_ref
            icl_cohort_stats[bid] = {
                "n_subjects": n_valid,
                "L_mm_mean": float(np.mean(sub_ct["L"])),
                "L_mm_sd": float(np.std(sub_ct["L"], ddof=1)),
                "L_mm_cv_pct": _cv(sub_ct["L"]),
                "TA_mm2_mean": float(np.mean(sub_pe["A"])),
                "TA_mm2_sd": float(np.std(sub_pe["A"], ddof=1)),
                "TA_mm2_cv_pct": _cv(sub_pe["A"]),
                "CA_mm2_mean": float(np.mean(sub_ct["A"])),
                "CA_mm2_sd": float(np.std(sub_ct["A"], ddof=1)),
                "CA_mm2_cv_pct": _cv(sub_ct["A"]),
                "I_peri_mm4_mean": float(np.mean(sub_pe["I"])),
                "I_peri_mm4_sd": float(np.std(sub_pe["I"], ddof=1)),
                "I_peri_mm4_cv_pct": _cv(sub_pe["I"]),
                "I_cort_mm4_mean": float(np.mean(sub_ct["I"])),
                "I_cort_mm4_sd": float(np.std(sub_ct["I"], ddof=1)),
                "I_cort_mm4_cv_pct": _cv(sub_ct["I"]),
                "slenderness_peri_mean": float(np.mean(sub_pe["sl"])),
                "slenderness_peri_sd": float(np.std(sub_pe["sl"], ddof=1)),
                "slenderness_peri_cv_pct": _cv(sub_pe["sl"]),
                "slenderness_cort_mean": float(np.mean(sub_ct["sl"])),
                "slenderness_cort_sd": float(np.std(sub_ct["sl"], ddof=1)),
                "slenderness_cort_cv_pct": _cv(sub_ct["sl"]),
                "SMI_cort_mean": float(np.mean(smi_ct_vals)),
                "SMI_cort_sd": float(np.std(smi_ct_vals, ddof=1)),
                "SMI_cort_cv_pct": _cv(smi_ct_vals.tolist()),
                "SMI_peri_mean": float(np.mean(smi_pe_vals)),
                "I_anisotropy_mean": float(np.mean(sub_ct["an"])),
                "I_anisotropy_sd": float(np.std(sub_ct["an"], ddof=1)),
                "cv_reduction_I_to_SMI_factor": float(
                    _cv(sub_ct["I"]) / max(_cv(smi_ct_vals.tolist()), 1e-9)
                ),
            }

            # Mean cohort entry (using consistent mean L, mean A, mean I_min, mean I_max)
            icl_ct_rows.append(
                {
                    "bone_id": bid,
                    "bone_name": spec.bone_name,
                    "region": spec.region,
                    "is_axial_ref": False,
                    "n_specimens": n_valid,
                    "L_mm": float(np.mean(sub_ct["L"])),
                    "A_mm2": float(np.mean(sub_ct["A"])),
                    "I_mm4": float(0.5 * (np.mean(sub_ct["Imin"]) + np.mean(sub_ct["Imax"]))),
                    "I_min_mm4": float(np.mean(sub_ct["Imin"])),
                    "I_max_mm4": float(np.mean(sub_ct["Imax"])),
                    "cortical_ratio": pct_ca,
                }
            )
            icl_peri_rows.append(
                {
                    "bone_id": bid,
                    "bone_name": spec.bone_name,
                    "region": spec.region,
                    "is_axial_ref": False,
                    "n_specimens": n_valid,
                    "L_mm": float(np.mean(sub_pe["L"])),
                    "A_mm2": float(np.mean(sub_pe["A"])),
                    "I_mm4": float(0.5 * (np.mean(sub_pe["Imin"]) + np.mean(sub_pe["Imax"]))),
                    "I_min_mm4": float(np.mean(sub_pe["Imin"])),
                    "I_max_mm4": float(np.mean(sub_pe["Imax"])),
                    "cortical_ratio": 1.0,
                }
            )

        if icl_ct_rows:
            df_icl_ct, _ = _annotate_source_df(
                icl_ct_rows,
                "Imperial_ICL_35_MR_CT_Cortical",
                "ct_cortical",
                "bodyparts3d_axial_ref",
                axial_ref=bp3d_ct_ref,
            )
            df_icl_peri, _ = _annotate_source_df(
                icl_peri_rows,
                "Imperial_ICL_35_MR_Subperiosteal",
                "subperiosteal",
                "bodyparts3d_axial_ref",
                axial_ref=bp3d_peri_ref,
            )
            icl_frames.extend([df_icl_ct, df_icl_peri])

    # 5. Database E: Published Human CT / pQCT Literature Benchmarks
    lit_df = build_literature_ct_dataframe()
    lit_rows_in = [
        {
            "bone_id": row["bone_id"],
            "bone_name": row["bone_name"],
            "region": row["region"],
            "is_axial_ref": bool(row["is_axial_ref"]),
            "n_specimens": int(row["sample_n"]),
            "L_mm": float(row["L_mm"]),
            "A_mm2": float(row["CA_mm2"]),
            "I_mm4": float(row["I_mm4"]),
            "I_min_mm4": float(row["I_min_mm4"]),
            "I_max_mm4": float(row["I_max_mm4"]),
            "cortical_ratio": float(row["cortical_ratio"]),
        }
        for _, row in lit_df.iterrows()
    ]
    # Compute BOTH:
    # (a) Normalized to shared whole-skeleton BodyParts3D axial reference (for apples-to-apples SMI comparison)
    # (b) Own vertebral-body-only axial reference (to quantify the neural-arch baseline offset!)
    lit_own_body_ref = compute_axial_reference(pd.DataFrame(lit_rows_in))
    df_lit_shared, _ = _annotate_source_df(
        lit_rows_in,
        "Published_Human_CT_Lit",
        "ct_cortical",
        "bodyparts3d_axial_ref",
        axial_ref=bp3d_ct_ref,
    )

    # Assemble complete multi_database_validation.csv
    all_frames = [
        df_bp3d_ct,
        df_bp3d_peri,
        df_os_ct,
        df_os_peri,
        df_verse,
        *icl_frames,
        df_lit_shared,
    ]
    multi_db_df = pd.concat(all_frames, ignore_index=True)

    # Verify exact SMI * SSI == 1.0 across EVERY SINGLE ROW of EVERY database!
    max_multi_recip_err = float(
        np.max(np.abs(multi_db_df["SMI"].to_numpy(dtype=np.float64) * multi_db_df["SSI"].to_numpy(dtype=np.float64) - 1.0))
    )
    if max_multi_recip_err > 1e-12:
        raise RuntimeError(
            f"Reciprocity violated in multi_database_validation.csv: max_err={max_multi_recip_err}"
        )

    # 6. Compute Periosteal-vs-Endosteal Empirical & Theoretical Sensitivity Analysis
    tubular_ids = [
        bid
        for bid, prof in EMPIRICAL_CT_CORTICAL_PROFILES.items()
        if prof.is_tubular_diaphysis
    ]
    peri_vs_cort = pd.merge(
        df_bp3d_ct.loc[df_bp3d_ct["bone_id"].isin(tubular_ids)],
        df_bp3d_peri.loc[df_bp3d_peri["bone_id"].isin(tubular_ids)],
        on="bone_id",
        suffixes=("_cort", "_peri"),
    )
    peri_vs_cort_records = []
    for _, r in peri_vs_cort.iterrows():
        pct_ca = float(r["cortical_ratio_cort"])
        kappa = float(np.sqrt(max(0.0, 1.0 - pct_ca)))
        emp_smi_shift_pct = float(100.0 * (r["SMI_cort"] - r["SMI_peri"]) / r["SMI_peri"])
        theo_smi_shift_pct = float(100.0 * (1.0 / np.sqrt(1.0 + kappa ** 2) - 1.0))
        emp_hbcsr_shift_pct = float(
            100.0 * (r["HBCSR_cort"] - r["HBCSR_peri"]) / r["HBCSR_peri"]
        )
        theo_hbcsr_shift_pct = float(
            100.0 * (((1.0 + kappa ** 2) / (1.0 - kappa ** 2)) - 1.0)
        )
        peri_vs_cort_records.append(
            {
                "bone_id": r["bone_id"],
                "cortical_ratio_pct_ca": round(pct_ca, 4),
                "medullary_kappa": round(kappa, 4),
                "SMI_peri": round(float(r["SMI_peri"]), 4),
                "SMI_cort": round(float(r["SMI_cort"]), 4),
                "SMI_shift_pct_empirical": round(emp_smi_shift_pct, 2),
                "SMI_shift_pct_theoretical": round(theo_smi_shift_pct, 2),
                "HBCSR_peri": round(float(r["HBCSR_peri"]), 4),
                "HBCSR_cort": round(float(r["HBCSR_cort"]), 4),
                "HBCSR_shift_pct_empirical": round(emp_hbcsr_shift_pct, 2),
                "HBCSR_shift_pct_theoretical": round(theo_hbcsr_shift_pct, 2),
                "phi_peri": round(float(r["phi_shape_factor_peri"]), 5),
                "phi_cort": round(float(r["phi_shape_factor_cort"]), 5),
            }
        )

    # 7. Flat/Girdle/Arch Anisotropy & Non-Tubular Shape-Factor Anomalies
    aniso_summary = []
    for _, r in df_bp3d_ct.sort_values("I_anisotropy", ascending=False).iterrows():
        aniso_summary.append(
            {
                "bone_id": r["bone_id"],
                "region": r["region"],
                "is_tubular_diaphysis": EMPIRICAL_CT_CORTICAL_PROFILES[r["bone_id"]].is_tubular_diaphysis,
                "I_anisotropy": round(float(r["I_anisotropy"]), 3),
                "phi_shape_factor": round(float(r["phi_shape_factor"]), 4),
                "phi_vs_solid_disk_ratio": round(float(r["phi_shape_factor"] * 4.0 * np.pi), 3),
                "SMI": round(float(r["SMI"]), 3),
                "HBCSR": round(float(r["HBCSR"]), 3),
            }
        )

    # 8. Pairwise Statistical Concordance Matrix
    concordance = {
        "BodyParts3D_CT_vs_OpenSim_CT": _compute_pairwise_concordance(
            df_bp3d_ct, df_os_ct, "BodyParts3D_CT_Cortical", "OpenSim_NMBL_CT_Cortical"
        ),
        "BodyParts3D_Subperi_vs_OpenSim_Subperi": _compute_pairwise_concordance(
            df_bp3d_peri, df_os_peri, "BodyParts3D_Subperiosteal", "OpenSim_NMBL_Subperiosteal"
        ),
        "BodyParts3D_CT_vs_Published_Human_CT_All9": _compute_pairwise_concordance(
            df_bp3d_ct, df_lit_shared, "BodyParts3D_CT_Cortical", "Published_Human_CT_Lit"
        ),
        "BodyParts3D_CT_vs_Published_Human_CT_NonAxial6": _compute_pairwise_concordance(
            df_bp3d_ct,
            df_lit_shared,
            "BodyParts3D_CT_Cortical",
            "Published_Human_CT_Lit",
            restrict_to_non_axial=True,
        ),
        "OpenSim_CT_vs_Published_Human_CT": _compute_pairwise_concordance(
            df_os_ct, df_lit_shared, "OpenSim_NMBL_CT_Cortical", "Published_Human_CT_Lit"
        ),
        "BodyParts3D_CT_vs_BodyParts3D_Subperi": _compute_pairwise_concordance(
            df_bp3d_ct, df_bp3d_peri, "BodyParts3D_CT_Cortical", "BodyParts3D_Subperiosteal"
        ),
    }

    # Add VerSe remeshing invariance check
    verse_merge = pd.merge(
        df_bp3d_ct[["bone_id", "L_mm", "A_mm2", "I_mm4", "slenderness", "SMI"]],
        df_verse[["bone_id", "L_mm", "A_mm2", "I_mm4", "slenderness", "SMI"]],
        on="bone_id",
        suffixes=("_bp3d", "_verse"),
    )
    verse_invariance = [
        {
            "bone_id": r["bone_id"],
            "L_diff_pct": round(100.0 * abs(r["L_mm_verse"] - r["L_mm_bp3d"]) / r["L_mm_bp3d"], 2),
            "slenderness_diff_pct": round(
                100.0 * abs(r["slenderness_verse"] - r["slenderness_bp3d"]) / r["slenderness_bp3d"], 2
            ),
            "SMI_bp3d": round(float(r["SMI_bp3d"]), 4),
            "SMI_verse": round(float(r["SMI_verse"]), 4),
        }
        for _, r in verse_merge.iterrows()
    ]

    # Assemble human sample inventory and de-duplicated totals
    human_inv_df = build_human_sample_inventory_dataframe()
    human_sample_totals = compute_human_sample_totals(human_inv_df)

    # Assemble validation_summary_stats.json
    summary_stats = {
        "n_primary_bones": int(len(primary_df)),
        "n_databases_evaluated": int(multi_db_df["source_database"].nunique()),
        "n_total_validation_rows": int(len(multi_db_df)),
        "max_reciprocity_error_primary": float(
            np.max(np.abs(primary_df["SMI"].to_numpy(dtype=np.float64) * primary_df["SSI"].to_numpy(dtype=np.float64) - 1.0))
        ),
        "max_reciprocity_error_all_databases": max_multi_recip_err,
        "human_sample_totals": human_sample_totals,
        "axial_references": {
            "BodyParts3D_CT_Cortical": bp3d_ct_ref.as_dict(),
            "OpenSim_NMBL_CT_Cortical": os_ct_ref.as_dict(),
            "Published_Human_CT_VertebralBodyOnly": lit_own_body_ref.as_dict(),
            "whole_vertebra_vs_vertebral_body_lambda_ratio": round(
                float(bp3d_ct_ref.lambda_ref / lit_own_body_ref.lambda_ref), 3
            ),
            "BodyParts3D_axial_phi_ref": round(
                float(bp3d_ct_ref.I_ref / (bp3d_ct_ref.A_ref ** 2)), 4
            ),
            "OpenSim_axial_phi_ref": round(
                float(os_ct_ref.I_ref / (os_ct_ref.A_ref ** 2)), 4
            ),
            "solid_circular_disk_phi": round(float(1.0 / (4.0 * np.pi)), 5),
        },
        "pairwise_concordance": concordance,
        "periosteal_vs_endosteal_sensitivity": {
            "n_tubular_bones": len(peri_vs_cort_records),
            "mean_SMI_shift_pct": round(
                float(np.mean([x["SMI_shift_pct_empirical"] for x in peri_vs_cort_records])), 2
            ),
            "range_SMI_shift_pct": [
                min(x["SMI_shift_pct_empirical"] for x in peri_vs_cort_records),
                max(x["SMI_shift_pct_empirical"] for x in peri_vs_cort_records),
            ],
            "mean_HBCSR_shift_pct": round(
                float(np.mean([x["HBCSR_shift_pct_empirical"] for x in peri_vs_cort_records])), 2
            ),
            "range_HBCSR_shift_pct": [
                min(x["HBCSR_shift_pct_empirical"] for x in peri_vs_cort_records),
                max(x["HBCSR_shift_pct_empirical"] for x in peri_vs_cort_records),
            ],
            "mean_limb_HBCSR_shift_pct_excluding_rib_mt1": round(
                float(
                    np.mean(
                        [
                            x["HBCSR_shift_pct_empirical"]
                            for x in peri_vs_cort_records
                            if x["bone_id"] not in {"rib_vii", "metatarsal_i"}
                        ]
                    )
                ),
                2,
            ),
            "mean_limb_SMI_shift_pct_excluding_rib_mt1": round(
                float(
                    np.mean(
                        [
                            x["SMI_shift_pct_empirical"]
                            for x in peri_vs_cort_records
                            if x["bone_id"] not in {"rib_vii", "metatarsal_i"}
                        ]
                    )
                ),
                2,
            ),
            "per_bone": peri_vs_cort_records,
        },
        "imperial_35_subject_cohort": icl_cohort_stats,
        "verse_remeshing_invariance": verse_invariance,
        "anisotropy_and_shape_anomalies": aniso_summary,
    }

    # Assemble database_provenance.json
    total_meshes_bytes = sum(f.stat().st_size for f in meshes_dir.glob("*"))
    provenance = {
        "schema_version": "3.0",
        "primary_mesh_directory": "data/meshes",
        "total_mesh_directory_bytes": int(total_meshes_bytes),
        "total_mesh_directory_mb": round(total_meshes_bytes / 1e6, 3),
        "databases": {
            "BodyParts3D": {
                "name": "BodyParts3D / Anatomography (DBCLS, Japan)",
                "license": "CC-BY-SA-2.1-JP",
                "attribution": "BodyParts3D, © The Database Center for Life Science (DBCLS), Japan",
                "citation": "Mitsuhashi et al. (2009) BodyParts3D: 3D structure database for anatomical concepts. Nucleic Acids Res. 37:D782-D785",
                "doi": "10.1093/nar/gkn613",
                "repository_url": "https://github.com/Kevin-Mattheus-Moerman/BodyParts3D",
                "n_bones_ingested": len(bp3d_prov),
                "role": "Primary 17-bone articulated adult human MRI anatomical STL display and morphometrics baseline",
            },
            "OpenSim_NMBL": {
                "name": "OpenSim / SimTK Standard Human Musculoskeletal Geometry (Stanford NMBL)",
                "license": "Apache-2.0 / SimTK Open Source",
                "citation": "Delp et al. (2007) IEEE Trans. Biomed. Eng. 54:1940-1950; Rajagopal et al. (2016) IEEE Trans. Biomed. Eng. 63:2068-2079",
                "doi": "10.1109/TBME.2016.2586891",
                "repository_url": "https://github.com/opensim-org/opensim-models",
                "n_bones_ingested": len(os_records),
                "role": "Independent CT/laser-digitized musculoskeletal cross-database validation (15 individual bones)",
                "bones": os_records,
            },
            "VerSe_BP3D_Remeshed": {
                "name": "VerSe Uniformly Remeshed Vertebra Templates (Zenodo 22940731)",
                "license": "CC-BY-4.0",
                "citation": "Bigo-Balland, Feydy & Boeken (Zenodo 10.5281/zenodo.22940731); derived from BodyParts3D",
                "doi": "10.5281/zenodo.22940731",
                "n_bones_ingested": len(verse_records),
                "role": "Loop-subdivision & uniform-remeshing invariance verification on C4, T7, L3",
                "bones": verse_records,
            },
            "Imperial_ICL_35_MR": {
                "name": "Imperial College London 35-Volunteer Lower-Limb MR Surface Mesh Set (Zenodo 167808)",
                "license": "CC-BY-4.0",
                "citation": "Nolte et al. (2016) Non-linear scaling of a musculoskeletal model of the lower limb using statistical shape models. J. Biomech. 49:3576-3581",
                "doi": "10.5281/zenodo.167808",
                "paper_doi": "10.1016/j.jbiomech.2016.09.005",
                "cohort_meta": icl_meta,
                "role": "Multi-individual adult human biological variance validation (22M/13F, stature 155-193 cm; 35 femora, 35 tibiae, 34 fibulae)",
            },
            "Published_Human_CT_Lit": {
                "name": "Published Human CT / pQCT / Micro-CT Osteological Literature Benchmarks",
                "n_bones_benchmarked": int(len(lit_df)),
                "role": "Empirical external clinical CT/pQCT literature ground-truth validation",
                "studies": sorted(lit_df["doi"].unique().tolist()),
            },
        },
        "bones": bp3d_prov,
        "empirical_ct_cortical_profiles": {
            bid: {
                "pct_ca": prof.pct_ca,
                "is_tubular_diaphysis": prof.is_tubular_diaphysis,
                "citation": prof.citation,
                "doi": prof.doi,
                "pmcid": prof.pmcid,
                "notes": prof.notes,
            }
            for bid, prof in EMPIRICAL_CT_CORTICAL_PROFILES.items()
        },
    }

    # Write all Phase 3 & Phase 5 data outputs cleanly (preserving full IEEE-754 precision on CSVs)
    lit_df.to_csv(data_dir / "literature_ct_benchmarks.csv", index=False)
    human_inv_df.to_csv(data_dir / "human_sample_inventory.csv", index=False)
    multi_db_df.to_csv(data_dir / "multi_database_validation.csv", index=False)
    (data_dir / "validation_summary_stats.json").write_text(
        json.dumps(summary_stats, indent=2), encoding="utf-8"
    )
    (data_dir / "database_provenance.json").write_text(
        json.dumps(provenance, indent=2), encoding="utf-8"
    )

    return primary_df, multi_db_df, summary_stats, provenance


def refresh_human_sample_inventory(project_root: Path) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """Regenerate ``data/human_sample_inventory.csv``, update ``data/literature_ct_benchmarks.csv``,
    and inject ``human_sample_totals`` into ``data/validation_summary_stats.json`` offline.
    """
    data_dir = project_root / "data"
    inv_df = build_human_sample_inventory_dataframe()
    totals = compute_human_sample_totals(inv_df)
    lit_df = build_literature_ct_dataframe()

    inv_df.to_csv(data_dir / "human_sample_inventory.csv", index=False)
    lit_df.to_csv(data_dir / "literature_ct_benchmarks.csv", index=False)

    # Keep n_specimens synchronized in multi_database_validation.csv for Published_Human_CT_Lit
    multi_path = data_dir / "multi_database_validation.csv"
    if multi_path.exists():
        multi_df = pd.read_csv(multi_path)
        sample_n_map = dict(zip(lit_df["bone_id"], lit_df["sample_n"]))
        mask = multi_df["source_database"] == "Published_Human_CT_Lit"
        multi_df.loc[mask, "n_specimens"] = (
            multi_df.loc[mask, "bone_id"].map(sample_n_map).astype(int)
        )
        multi_df.to_csv(multi_path, index=False)

    stats_path = data_dir / "validation_summary_stats.json"
    if stats_path.exists():
        stats_dict = json.loads(stats_path.read_text(encoding="utf-8"))
        stats_dict["human_sample_totals"] = totals
        stats_path.write_text(json.dumps(stats_dict, indent=2), encoding="utf-8")

    # Sync Patted et al. (2020) attribution in database_provenance.json if present
    prov_path = data_dir / "database_provenance.json"
    if prov_path.exists():
        prov_dict = json.loads(prov_path.read_text(encoding="utf-8"))
        if "empirical_ct_cortical_profiles" in prov_dict:
            for bid, prof in EMPIRICAL_CT_CORTICAL_PROFILES.items():
                if bid in prov_dict["empirical_ct_cortical_profiles"]:
                    prov_dict["empirical_ct_cortical_profiles"][bid]["citation"] = prof.citation
        prov_path.write_text(json.dumps(prov_dict, indent=2), encoding="utf-8")

    return inv_df, totals
