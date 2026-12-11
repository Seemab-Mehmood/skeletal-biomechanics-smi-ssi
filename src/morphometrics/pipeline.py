"""End-to-end computational skeletal morphometrics CLI pipeline.

Generates (or loads) the 3D synthetic human bone meshes in ``data/meshes/``,
computes PCA-aligned cross-sectional morphometrics and dimensionless indices
(SMI, SSI, HBCSR, HBCSR_axial, HBCSR_flexural), validates mathematical
invariants, and writes ``data/skeletal_metrics.csv``.

Usage:
    python -m src.morphometrics.pipeline
    python src/morphometrics/run_pipeline.py
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

from .analyzer import analyze_bone_mesh
from .indices import SCHEMA_COLUMNS, AxialReference, compute_biomechanical_indices
from .synthetic_bones import generate_synthetic_skeleton, get_human_bone_catalog


def get_project_root() -> Path:
    """Resolve the skeletal_biomechanics_swarm project root directory."""
    # This file lives at <project_root>/src/morphometrics/pipeline.py
    return Path(__file__).resolve().parents[2]


def run_pipeline(
    project_root: Optional[Union[Path, str]] = None,
    regenerate_meshes: bool = True,
    csv_rel_path: str = "data/skeletal_metrics.csv",
    meshes_rel_dir: str = "data/meshes",
) -> Tuple[pd.DataFrame, AxialReference]:
    """Execute full mesh generation, morphometric extraction, and CSV export."""
    root = Path(project_root).resolve() if project_root is not None else get_project_root()
    meshes_dir = root / meshes_rel_dir
    csv_path = root / csv_rel_path

    if regenerate_meshes:
        generate_synthetic_skeleton(meshes_dir, export_obj_sample=True)

    catalog = get_human_bone_catalog()
    rows: List[Dict[str, object]] = []

    for spec in catalog:
        mesh_path = meshes_dir / f"{spec.bone_id}.stl"
        if not mesh_path.exists():
            raise FileNotFoundError(
                f"Expected mesh '{mesh_path}' does not exist. Run with regenerate_meshes=True."
            )

        metrics = analyze_bone_mesh(mesh_path)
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

    # Final safety verification before exporting
    max_reciprocity_err = float(np.max(np.abs(df["SMI"] * df["SSI"] - 1.0)))
    if max_reciprocity_err > 1e-12:
        raise RuntimeError(
            f"Reciprocity check failed before CSV export: max |SMI*SSI - 1| = {max_reciprocity_err}"
        )

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    # Preserve full IEEE-754 float64 precision so SMI * SSI == 1.0 holds upon CSV reload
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
        "--skip-generate",
        action="store_true",
        help="Skip regenerating STL/OBJ meshes and analyze existing meshes in data/meshes/.",
    )
    args = parser.parse_args(argv)

    df, ref = run_pipeline(
        project_root=args.project_root,
        regenerate_meshes=not args.skip_generate,
    )
    max_err = float(np.max(np.abs(df["SMI"] * df["SSI"] - 1.0)))
    print(
        f"Analyzed {len(df)} bones | Axial ref (n={ref.n_ref_bones}): "
        f"L_ref={ref.L_ref:.2f} mm, A_ref={ref.A_ref:.2f} mm^2, "
        f"I_ref={ref.I_ref:.2f} mm^4, lambda_ref={ref.lambda_ref:.4f}"
    )
    print(f"Max |SMI * SSI - 1.0| = {max_err:.3e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
