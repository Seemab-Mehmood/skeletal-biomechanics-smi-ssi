"""Comprehensive pytest verification suite for computational skeletal morphometrics.

Covers:
1. Analytical solid cylinder and hollow cortical tube validation (L, A, I, r_g,
   slenderness, cortical_ratio) against closed-form formulas.
2. Anisotropic elliptical hollow tube validation (I_min != I_max, I_eff).
3. Rigid 3D SO(3) rotation + translation invariance of PCA alignment.
4. Both .stl and .obj mesh loading and format equivalence.
5. Dimensionless biomechanical indices (SMI, SSI, HBCSR, HBCSR_axial,
   HBCSR_flexural) and exact reciprocity (SMI * SSI == 1.0) + algebraic identities.
6. End-to-end validation of the generated human skeleton dataset
   (data/meshes/*.stl, data/meshes/femur_sample.obj, data/skeletal_metrics.csv).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd
import pytest
import trimesh

# Ensure project root is importable regardless of pytest invocation working directory
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.morphometrics.analyzer import (
    align_mesh_pca,
    analyze_bone_mesh,
    load_bone_mesh,
)
from src.morphometrics.indices import (
    SCHEMA_COLUMNS,
    compute_biomechanical_indices,
)
from src.morphometrics.synthetic_bones import (
    build_elliptical_tube_mesh,
    build_hollow_tube_mesh,
    build_solid_cylinder_mesh,
)


def _rotation_matrix_zyx(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """Construct a 3x3 proper SO(3) rotation matrix from Z-Y-X Euler angles (rad)."""
    cz, sz = np.cos(yaw), np.sin(yaw)
    cy, sy = np.cos(pitch), np.sin(pitch)
    cx, sx = np.cos(roll), np.sin(roll)
    rz = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]])
    ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]])
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]])
    return rz @ ry @ rx


def _rigid_transform_mesh(
    mesh: trimesh.Trimesh,
    rot: np.ndarray,
    translation: np.ndarray,
) -> trimesh.Trimesh:
    """Apply an arbitrary 3D rigid rotation + translation to a copy of mesh."""
    transformed = mesh.copy()
    transformed.vertices = (
        np.asarray(transformed.vertices, dtype=np.float64) @ rot.T
        + np.asarray(translation, dtype=np.float64)
    )
    return transformed


# ---------------------------------------------------------------------------
# 1. Analytical Primitive Benchmarks
# ---------------------------------------------------------------------------


def test_solid_cylinder_analytical_accuracy() -> None:
    """Solid circular cylinder matches exact L, A = pi R^2, I = pi R^4 / 4."""
    L = 200.0
    R = 12.0
    mesh = build_solid_cylinder_mesh(length_mm=L, radius_mm=R, n_rings=32, n_theta=128)
    assert mesh.is_watertight

    res = analyze_bone_mesh(mesh)

    A_exact = np.pi * R ** 2
    I_exact = 0.25 * np.pi * R ** 4
    rg_exact = 0.5 * R
    slenderness_exact = L / rg_exact

    assert np.isclose(res.L_mm, L, rtol=1e-3)
    assert np.isclose(res.A_mm2, A_exact, rtol=5e-3)
    assert np.isclose(res.I_mm4, I_exact, rtol=8e-3)
    assert np.isclose(res.I_min_mm4, I_exact, rtol=8e-3)
    assert np.isclose(res.I_max_mm4, I_exact, rtol=8e-3)
    assert np.isclose(res.r_g_mm, rg_exact, rtol=5e-3)
    assert np.isclose(res.slenderness, slenderness_exact, rtol=5e-3)
    assert np.isclose(res.cortical_ratio, 1.0, atol=1e-6)


def test_hollow_cortical_tube_analytical_accuracy() -> None:
    """Hollow cortical tube subtracts interior medullary hole via Green's theorem."""
    L = 300.0
    Ro = 14.0
    Ri = 8.5
    mesh = build_hollow_tube_mesh(
        length_mm=L, outer_radius_mm=Ro, inner_radius_mm=Ri, n_rings=32, n_theta=128
    )
    assert mesh.is_watertight

    res = analyze_bone_mesh(mesh)

    A_exact = np.pi * (Ro ** 2 - Ri ** 2)
    I_exact = 0.25 * np.pi * (Ro ** 4 - Ri ** 4)
    rg_exact = 0.5 * np.sqrt(Ro ** 2 + Ri ** 2)
    slenderness_exact = L / rg_exact
    cortical_exact = 1.0 - (Ri / Ro) ** 2

    assert np.isclose(res.L_mm, L, rtol=1e-3)
    assert np.isclose(res.A_mm2, A_exact, rtol=5e-3)
    assert np.isclose(res.I_mm4, I_exact, rtol=8e-3)
    assert np.isclose(res.I_min_mm4, I_exact, rtol=8e-3)
    assert np.isclose(res.I_max_mm4, I_exact, rtol=8e-3)
    assert np.isclose(res.r_g_mm, rg_exact, rtol=5e-3)
    assert np.isclose(res.slenderness, slenderness_exact, rtol=5e-3)
    assert np.isclose(res.cortical_ratio, cortical_exact, rtol=5e-3)

    # Verify hollow section has greater flexural shape efficiency (I / A^2) than solid
    solid_shape_eff = 1.0 / (4.0 * np.pi)
    hollow_shape_eff = res.I_mm4 / (res.A_mm2 ** 2)
    assert hollow_shape_eff > 1.5 * solid_shape_eff


def test_elliptical_hollow_tube_principal_moments() -> None:
    """Anisotropic hollow ellipse yields exact distinct I_min, I_max, and I_eff."""
    L = 250.0
    ao, bo = 15.0, 9.0
    ai, bi = 9.0, 5.4
    mesh = build_elliptical_tube_mesh(
        length_mm=L,
        outer_rx_mm=ao,
        outer_rz_mm=bo,
        inner_rx_mm=ai,
        inner_rz_mm=bi,
        n_rings=32,
        n_theta=128,
    )
    assert mesh.is_watertight

    res = analyze_bone_mesh(mesh)

    A_exact = np.pi * (ao * bo - ai * bi)
    I_max_exact = 0.25 * np.pi * (ao ** 3 * bo - ai ** 3 * bi)
    I_min_exact = 0.25 * np.pi * (ao * bo ** 3 - ai * bi ** 3)
    I_eff_exact = 0.5 * (I_min_exact + I_max_exact)

    assert np.isclose(res.L_mm, L, rtol=1e-3)
    assert np.isclose(res.A_mm2, A_exact, rtol=5e-3)
    assert np.isclose(res.I_min_mm4, I_min_exact, rtol=8e-3)
    assert np.isclose(res.I_max_mm4, I_max_exact, rtol=8e-3)
    assert np.isclose(res.I_mm4, I_eff_exact, rtol=8e-3)
    assert res.I_max_mm4 > 2.5 * res.I_min_mm4


# ---------------------------------------------------------------------------
# 2. PCA Alignment Rotation & Translation Invariance
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "angles,translation",
    [
        ((0.73, -1.12, 0.48), (125.0, -340.5, 78.2)),
        ((-2.15, 0.64, 1.89), (-50.0, 420.0, -915.3)),
        ((1.5707963, 0.85, -0.95), (0.0, 0.0, 500.0)),
    ],
)
def test_pca_alignment_3d_rotation_invariance(
    angles: Tuple[float, float, float],
    translation: Tuple[float, float, float],
) -> None:
    """Morphometrics are invariant under arbitrary 3D rotations and translations."""
    base_mesh = build_elliptical_tube_mesh(
        length_mm=260.0,
        outer_rx_mm=14.0,
        outer_rz_mm=8.5,
        inner_rx_mm=8.4,
        inner_rz_mm=5.1,
        n_rings=28,
        n_theta=96,
    )
    ref = analyze_bone_mesh(base_mesh)

    rot = _rotation_matrix_zyx(*angles)
    rotated = _rigid_transform_mesh(base_mesh, rot, np.array(translation))
    aligned, _c, eigvals, axes = align_mesh_pca(rotated)

    # PCA basis must be orthonormal right-handed and eigenvalues sorted descending
    assert np.allclose(axes @ axes.T, np.eye(3), atol=1e-10)
    assert np.isclose(np.linalg.det(axes), 1.0, atol=1e-10)
    assert eigvals[0] > eigvals[1] > eigvals[2] > 0.0
    assert aligned.vertices.shape == base_mesh.vertices.shape

    res = analyze_bone_mesh(rotated)

    assert np.isclose(res.L_mm, ref.L_mm, rtol=2e-3)
    assert np.isclose(res.A_mm2, ref.A_mm2, rtol=2e-3)
    assert np.isclose(res.I_min_mm4, ref.I_min_mm4, rtol=3e-3)
    assert np.isclose(res.I_max_mm4, ref.I_max_mm4, rtol=3e-3)
    assert np.isclose(res.I_mm4, ref.I_mm4, rtol=3e-3)
    assert np.isclose(res.r_g_mm, ref.r_g_mm, rtol=2e-3)
    assert np.isclose(res.slenderness, ref.slenderness, rtol=2e-3)
    assert np.isclose(res.cortical_ratio, ref.cortical_ratio, rtol=2e-3)


# ---------------------------------------------------------------------------
# 3. STL & OBJ Loading Equivalence
# ---------------------------------------------------------------------------


def test_stl_and_obj_loading_equivalence(tmp_path: Path) -> None:
    """Loading identical rotated hollow bone from .stl and .obj gives matching results."""
    mesh = build_hollow_tube_mesh(
        length_mm=280.0, outer_radius_mm=13.0, inner_radius_mm=7.8, n_rings=24, n_theta=96
    )
    rot = _rotation_matrix_zyx(0.55, -0.82, 1.15)
    mesh = _rigid_transform_mesh(mesh, rot, np.array([15.0, -22.0, 40.0]))

    stl_file = tmp_path / "test_bone.stl"
    obj_file = tmp_path / "test_bone.obj"
    mesh.export(str(stl_file), file_type="stl")
    mesh.export(str(obj_file), file_type="obj")

    m_stl = analyze_bone_mesh(stl_file)
    m_obj = analyze_bone_mesh(obj_file)

    assert np.isclose(m_stl.L_mm, m_obj.L_mm, rtol=1e-4)
    assert np.isclose(m_stl.A_mm2, m_obj.A_mm2, rtol=5e-4)
    assert np.isclose(m_stl.I_mm4, m_obj.I_mm4, rtol=5e-4)
    assert np.isclose(m_stl.r_g_mm, m_obj.r_g_mm, rtol=5e-4)
    assert np.isclose(m_stl.slenderness, m_obj.slenderness, rtol=5e-4)
    assert np.isclose(m_stl.cortical_ratio, m_obj.cortical_ratio, rtol=5e-4)


def test_loader_error_handling(tmp_path: Path) -> None:
    """Unsupported mesh formats and missing files raise explicit exceptions."""
    bad_file = tmp_path / "mesh.ply"
    bad_file.write_text("ply\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported mesh format"):
        load_bone_mesh(bad_file)

    with pytest.raises(FileNotFoundError):
        load_bone_mesh(tmp_path / "does_not_exist.stl")


# ---------------------------------------------------------------------------
# 4. Dimensionless Indices & Exact Mathematical Identities
# ---------------------------------------------------------------------------


def test_dimensionless_indices_synthetic_cohort() -> None:
    """Verify exact analytical SMI, SSI, HBCSR ratios and algebraic identities."""
    # Axial reference: stocky solid cylinder (L=50, R=18)
    axial = analyze_bone_mesh(
        build_solid_cylinder_mesh(length_mm=50.0, radius_mm=18.0, n_rings=24, n_theta=128)
    )
    # Appendicular: slender hollow cortical tube (L=400, Ro=14, Ri=8.4 -> k=0.6)
    limb = analyze_bone_mesh(
        build_hollow_tube_mesh(
            length_mm=400.0, outer_radius_mm=14.0, inner_radius_mm=8.4, n_rings=24, n_theta=128
        )
    )

    df_in = pd.DataFrame(
        [
            {
                "bone_id": "axial_cyl",
                "bone_name": "Axial Cylinder",
                "region": "axial",
                "is_axial_ref": True,
                "mesh_file": "data/meshes/axial_cyl.stl",
                "L_mm": axial.L_mm,
                "A_mm2": axial.A_mm2,
                "I_mm4": axial.I_mm4,
                "I_min_mm4": axial.I_min_mm4,
                "I_max_mm4": axial.I_max_mm4,
                "cortical_ratio": axial.cortical_ratio,
            },
            {
                "bone_id": "limb_tube",
                "bone_name": "Limb Tube",
                "region": "lower_limb",
                "is_axial_ref": False,
                "mesh_file": "data/meshes/limb_tube.stl",
                "L_mm": limb.L_mm,
                "A_mm2": limb.A_mm2,
                "I_mm4": limb.I_mm4,
                "I_min_mm4": limb.I_min_mm4,
                "I_max_mm4": limb.I_max_mm4,
                "cortical_ratio": limb.cortical_ratio,
            },
        ]
    )

    df, ref = compute_biomechanical_indices(df_in)
    assert list(df.columns) == SCHEMA_COLUMNS
    assert ref.n_ref_bones == 1

    # Single axial reference bone must have exact unity across all normalized indices
    row_ax = df.loc[df["bone_id"] == "axial_cyl"].iloc[0]
    for col in ("SMI", "SSI", "HBCSR", "HBCSR_axial", "HBCSR_flexural"):
        assert np.isclose(row_ax[col], 1.0, rtol=1e-12, atol=1e-12)

    # Exact reciprocity SMI * SSI == 1.0
    assert np.allclose(df["SMI"] * df["SSI"], 1.0, rtol=1e-12, atol=1e-12)

    # Exact dimensional-group closure identities:
    # (1) HBCSR_axial / HBCSR_flexural == SMI^2
    # (2) HBCSR_flexural / HBCSR_axial^2 == HBCSR
    assert np.allclose(
        df["HBCSR_axial"] / df["HBCSR_flexural"], df["SMI"] ** 2, rtol=1e-12
    )
    assert np.allclose(
        df["HBCSR_flexural"] / (df["HBCSR_axial"] ** 2), df["HBCSR"], rtol=1e-12
    )

    # Analytical HBCSR for hollow tube (k=0.6) relative to solid cylinder: (1+k^2)/(1-k^2) = 1.36/0.64 = 2.125
    row_limb = df.loc[df["bone_id"] == "limb_tube"].iloc[0]
    assert np.isclose(row_limb["HBCSR"], (1.0 + 0.6 ** 2) / (1.0 - 0.6 ** 2), rtol=1e-2)
    assert row_limb["SMI"] > 5.0
    assert row_limb["SSI"] < 0.2


def test_indices_require_axial_ref() -> None:
    """Missing axial reference rows must raise ValueError."""
    df_bad = pd.DataFrame(
        [
            {
                "bone_id": "femur",
                "is_axial_ref": False,
                "L_mm": 450.0,
                "A_mm2": 400.0,
                "I_mm4": 25000.0,
            }
        ]
    )
    with pytest.raises(ValueError, match="is_axial_ref"):
        compute_biomechanical_indices(df_bad)


# ---------------------------------------------------------------------------
# 5. Live Generated Human Skeleton Dataset Verification
# ---------------------------------------------------------------------------


def test_generated_skeletal_metrics_csv_and_meshes() -> None:
    """Verify generated data/skeletal_metrics.csv and data/meshes/* end-to-end."""
    csv_path = _PROJECT_ROOT / "data" / "skeletal_metrics.csv"
    meshes_dir = _PROJECT_ROOT / "data" / "meshes"

    assert csv_path.exists(), f"Missing generated CSV at {csv_path}"
    df = pd.read_csv(csv_path)

    # Schema & completeness
    assert list(df.columns) == SCHEMA_COLUMNS
    assert len(df) >= 15
    assert df["bone_id"].is_unique
    assert set(df["region"].unique()) == {"axial", "girdle", "upper_limb", "lower_limb"}
    assert int(df["is_axial_ref"].sum()) >= 3

    # All numeric values finite and strictly positive
    numeric_cols = [
        "L_mm",
        "A_mm2",
        "I_mm4",
        "I_min_mm4",
        "I_max_mm4",
        "r_g_mm",
        "slenderness",
        "SMI",
        "SSI",
        "HBCSR",
        "HBCSR_axial",
        "HBCSR_flexural",
        "cortical_ratio",
    ]
    for col in numeric_cols:
        vals = df[col].to_numpy(dtype=np.float64)
        assert np.all(np.isfinite(vals)), f"Non-finite values in {col}"
        assert np.all(vals > 0.0), f"Non-positive values in {col}"

    assert np.all(df["cortical_ratio"] <= 1.0 + 1e-9)
    assert np.all(df["I_max_mm4"] >= df["I_min_mm4"] - 1e-9)
    assert np.allclose(
        df["I_mm4"], 0.5 * (df["I_min_mm4"] + df["I_max_mm4"]), rtol=1e-12
    )

    # Exact reciprocity invariant SMI * SSI == 1.0 across EVERY row
    reciprocity = df["SMI"].to_numpy(dtype=np.float64) * df["SSI"].to_numpy(
        dtype=np.float64
    )
    assert np.allclose(reciprocity, 1.0, rtol=1e-12, atol=1e-12)

    # Algebraic identities across the whole skeleton
    assert np.allclose(
        df["HBCSR_axial"] / df["HBCSR_flexural"], df["SMI"] ** 2, rtol=1e-10
    )
    assert np.allclose(
        df["HBCSR_flexural"] / (df["HBCSR_axial"] ** 2), df["HBCSR"], rtol=1e-10
    )

    # Every referenced mesh_file exists and uses forward slashes
    for rel_path in df["mesh_file"]:
        assert "\\" not in rel_path, f"Backslash found in mesh_file: {rel_path}"
        full_path = _PROJECT_ROOT / rel_path
        assert full_path.exists(), f"Referenced mesh missing: {full_path}"
        assert full_path.stat().st_size > 0

    # Verify companion OBJ test mesh exists and matches femur STL
    obj_sample = meshes_dir / "femur_sample.obj"
    assert obj_sample.exists(), f"Missing OBJ test mesh: {obj_sample}"
    femur_obj_metrics = analyze_bone_mesh(obj_sample)
    femur_row = df.loc[df["bone_id"] == "femur"].iloc[0]
    assert np.isclose(femur_obj_metrics.L_mm, femur_row["L_mm"], rtol=1e-3)
    assert np.isclose(femur_obj_metrics.A_mm2, femur_row["A_mm2"], rtol=1e-3)
    assert np.isclose(femur_obj_metrics.I_mm4, femur_row["I_mm4"], rtol=1e-3)

    # Biomechanical ordering checks:
    # Axial reference bones must be more stable (higher SSI / lower SMI) than appendicular limbs
    axial_ref_df = df.loc[df["is_axial_ref"].astype(bool)]
    limb_df = df.loc[df["region"].isin(["upper_limb", "lower_limb"])]
    assert limb_df["SMI"].mean() > 3.0 * axial_ref_df["SMI"].mean()
    assert axial_ref_df["SSI"].mean() > 3.0 * limb_df["SSI"].mean()

    fibula_smi = float(df.loc[df["bone_id"] == "fibula", "SMI"].iloc[0])
    lumbar_smi = float(df.loc[df["bone_id"] == "lumbar_l3", "SMI"].iloc[0])
    assert fibula_smi > 8.0 * lumbar_smi

    # Hollow long bones should show cortical_ratio < 0.85, solid vertebrae ~ 1.0
    assert float(df.loc[df["bone_id"] == "femur", "cortical_ratio"].iloc[0]) < 0.80
    assert float(df.loc[df["bone_id"] == "lumbar_l3", "cortical_ratio"].iloc[0]) > 0.99
