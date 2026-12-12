"""End-to-end computational skeletal morphometrics CLI pipeline.

Analyzes the 17 real anatomical 3D human bone meshes in ``data/meshes/``
(ingested from BodyParts3D / DBCLS), computes PCA-aligned cross-sectional
morphometrics in dual modes (``ct_cortical`` physiological primary output and
``subperiosteal`` surface-only mode), validates exact mathematical invariants
(``SMI * SSI == 1.0``), and exports ``data/skeletal_metrics.csv``.

With ``--full-validation``, also executes full cross-database ingestion and
validation against OpenSim/SimTK NMBL, VerSe remeshed vertebrae (Zenodo
22940731), the Imperial College London 35-volunteer MR lower-limb cohort
(Zenodo 167808), and published Human CT/pQCT literature benchmarks.

Usage:
    python -m src.morphometrics.pipeline
    python -m src.morphometrics.pipeline --refresh-inventory
    python -m src.morphometrics.pipeline --full-validation --cache-dir <dir>
    python src/morphometrics/run_pipeline.py
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from .analyzer import analyze_bone_mesh
from .database_loader import CANONICAL_BONES
from .indices import SCHEMA_COLUMNS, AxialReference, compute_biomechanical_indices
from .literature_benchmarks import EMPIRICAL_CT_CORTICAL_PROFILES
from .validation import refresh_human_sample_inventory, run_multi_database_validation


def get_project_root() -> Path:
    """Resolve the skeletal_biomechanics_swarm project root directory."""
    return Path(__file__).resolve().parents[2]


def run_pipeline(
    project_root: Optional[Union[Path, str]] = None,
    cortical_mode: str = "ct_cortical",
    csv_rel_path: str = "data/skeletal_metrics.csv",
    meshes_rel_dir: str = "data/meshes",
) -> Tuple[pd.DataFrame, AxialReference]:
    """Run offline morphometric analysis on existing real anatomical meshes in ``data/meshes/``."""
    root = (
        Path(project_root).resolve()
        if project_root is not None
        else get_project_root()
    )
    meshes_dir = root / meshes_rel_dir
    csv_path = root / csv_rel_path

    rows: List[Dict[str, object]] = []
    for spec in CANONICAL_BONES:
        mesh_path = meshes_dir / f"{spec.bone_id}.stl"
        if not mesh_path.exists():
            raise FileNotFoundError(
                f"Expected real anatomical mesh '{mesh_path}' not found. "
                f"Run with --full-validation to ingest official open databases."
            )

        pct_ca = EMPIRICAL_CT_CORTICAL_PROFILES[spec.bone_id].pct_ca
        metrics = analyze_bone_mesh(
            mesh_path,
            cortical_mode=cortical_mode,
            target_cortical_ratio=pct_ca if cortical_mode == "ct_cortical" else None,
        )
        rel_mesh = f"{meshes_rel_dir.strip('/')}/{spec.bone_id}.stl"

        rows.append(
            {
                "bone_id": spec.bone_id,
                "bone_name": spec.bone_name,
                "region": spec.region,
                "is_axial_ref": bool(spec.is_axial_ref),
                "mesh_file": rel_mesh,
                "L_mm": metrics.L_mm,
                "A_mm2": metrics.A_mm2,
                "I_mm4": metrics.I_mm4,
                "I_min_mm4": metrics.I_min_mm4,
                "I_max_mm4": metrics.I_max_mm4,
                "cortical_ratio": metrics.cortical_ratio,
            }
        )

    raw_df = pd.DataFrame(rows)
    df, axial_ref = compute_biomechanical_indices(raw_df)
    df = df[SCHEMA_COLUMNS]

    max_reciprocity_err = float(
        np.max(
            np.abs(
                df["SMI"].to_numpy(dtype=np.float64)
                * df["SSI"].to_numpy(dtype=np.float64)
                - 1.0
            )
        )
    )
    if max_reciprocity_err > 1e-12:
        raise RuntimeError(
            f"Reciprocity check failed before CSV export: max |SMI*SSI - 1| = {max_reciprocity_err}"
        )

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False)
    return df, axial_ref


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the 3D computational skeletal morphometrics pipeline."
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="Path to skeletal_biomechanics_swarm project root (auto-detected by default).",
    )
    parser.add_argument(
        "--cortical-mode",
        choices=("ct_cortical", "subperiosteal"),
        default="ct_cortical",
        help="Cross-sectional mode for data/skeletal_metrics.csv (default: ct_cortical).",
    )
    parser.add_argument(
        "--refresh-inventory",
        action="store_true",
        help="Offline refresh of data/human_sample_inventory.csv and human_sample_totals in data/validation_summary_stats.json.",
    )
    parser.add_argument(
        "--full-validation",
        action="store_true",
        help="Download/reuse official open databases and regenerate all Phase 3 validation files.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Local download cache directory outside the git repo for --full-validation.",
    )
    parser.add_argument(
        "--skip-imperial",
        action="store_true",
        help="Skip the 35-subject Imperial College London MR cohort during --full-validation.",
    )
    args = parser.parse_args(argv)

    root = (
        args.project_root.resolve()
        if args.project_root is not None
        else get_project_root()
    )

    if args.refresh_inventory:
        inv_df, totals = refresh_human_sample_inventory(root)
        print(
            f"Refreshed data/human_sample_inventory.csv ({len(inv_df)} cohorts: "
            f"{totals['literature_studies_count']} CT studies + "
            f"{totals['direct_3d_databases_count']} direct 3D DBs)"
        )
        print(
            f"Literature: {totals['literature_unique_humans_n']} unique humans "
            f"({totals['literature_living_humans_n']} living, {totals['literature_cadaveric_donors_n']} cadaveric) | "
            f"{totals['literature_total_bone_scans_n']} bone scans"
        )
        print(
            f"Direct 3D DBs: {totals['direct_3d_unique_humans_n']} unique humans | "
            f"{totals['direct_3d_total_meshes_n']} 3D meshes"
        )
        print(
            f"Grand Total: {totals['grand_total_unique_humans_n']} unique humans "
            f"({totals['grand_total_living_humans_n']} living, {totals['grand_total_cadaveric_donors_n']} cadaveric) | "
            f"{totals['grand_total_evaluated_bones_n']} evaluated bone specimens/meshes"
        )
        return 0

    if args.full_validation:
        cache = (
            args.cache_dir.resolve()
            if args.cache_dir is not None
            else Path(tempfile.gettempdir()) / "skeletal_biomechanics_db_cache"
        )
        primary_df, multi_df, stats_dict, _prov = run_multi_database_validation(
            project_root=root,
            cache_dir=cache,
            regenerate_primary_meshes=True,
            include_imperial_cohort=not args.skip_imperial,
        )
        primary_df = primary_df[SCHEMA_COLUMNS]
        primary_df.to_csv(root / "data" / "skeletal_metrics.csv", index=False)
        ref = stats_dict["axial_references"]["BodyParts3D_CT_Cortical"]
        print(
            f"Full Phase 3 validation complete: {len(primary_df)} primary real bones | "
            f"{stats_dict['n_databases_evaluated']} database sources | "
            f"{len(multi_df)} total validation rows"
        )
        print(
            f"Axial ref (n={ref['n_ref_bones']}): L_ref={ref['L_ref']:.2f} mm, "
            f"A_ref={ref['A_ref']:.2f} mm^2, I_ref={ref['I_ref']:.2f} mm^4, "
            f"lambda_ref={ref['lambda_ref']:.4f}"
        )
        print(
            f"Max |SMI * SSI - 1.0| primary={stats_dict['max_reciprocity_error_primary']:.3e}, "
            f"all_dbs={stats_dict['max_reciprocity_error_all_databases']:.3e}"
        )
        return 0

    df, ref = run_pipeline(
        project_root=root,
        cortical_mode=args.cortical_mode,
    )
    max_err = float(np.max(np.abs(df["SMI"] * df["SSI"] - 1.0)))
    print(
        f"Analyzed {len(df)} real anatomical bones ({args.cortical_mode}) | "
        f"Axial ref (n={ref.n_ref_bones}): L_ref={ref.L_ref:.2f} mm, "
        f"A_ref={ref.A_ref:.2f} mm^2, I_ref={ref.I_ref:.2f} mm^4, "
        f"lambda_ref={ref.lambda_ref:.4f}"
    )
    print(f"Max |SMI * SSI - 1.0| = {max_err:.3e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
