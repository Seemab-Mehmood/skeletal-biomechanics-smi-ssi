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

import json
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
from src.morphometrics.database_loader import load_vtp_mesh, sha256_file
from src.morphometrics.indices import (
    SCHEMA_COLUMNS,
    compute_biomechanical_indices,
)
from src.morphometrics.literature_benchmarks import (
    EMPIRICAL_CT_CORTICAL_PROFILES,
    HUMAN_SAMPLE_INVENTORY_COLUMNS,
    compute_human_sample_totals,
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

    # Verify companion OBJ test mesh exists and matches femur STL in both modes
    obj_sample = meshes_dir / "femur_sample.obj"
    assert obj_sample.exists(), f"Missing OBJ test mesh: {obj_sample}"
    femur_pct_ca = EMPIRICAL_CT_CORTICAL_PROFILES["femur"].pct_ca
    femur_obj_ct = analyze_bone_mesh(
        obj_sample, cortical_mode="ct_cortical", target_cortical_ratio=femur_pct_ca
    )
    femur_stl_peri = analyze_bone_mesh(meshes_dir / "femur.stl", cortical_mode="subperiosteal")
    femur_obj_peri = analyze_bone_mesh(obj_sample, cortical_mode="subperiosteal")
    femur_row = df.loc[df["bone_id"] == "femur"].iloc[0]
    assert np.isclose(femur_obj_ct.L_mm, femur_row["L_mm"], rtol=1e-3)
    assert np.isclose(femur_obj_ct.A_mm2, femur_row["A_mm2"], rtol=1e-3)
    assert np.isclose(femur_obj_ct.I_mm4, femur_row["I_mm4"], rtol=1e-3)
    assert np.isclose(femur_obj_peri.A_mm2, femur_stl_peri.A_mm2, rtol=1e-3)
    assert np.isclose(femur_obj_peri.I_mm4, femur_stl_peri.I_mm4, rtol=1e-3)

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


# ---------------------------------------------------------------------------
# 6. Phase 3 Tests: Dual-Mode Cortical Physics, VTP Parser, Real Meshes,
#    Multi-Database Concordance & Published Human CT Validation
# ---------------------------------------------------------------------------


def test_conformal_endosteal_cavity_exact_theorem() -> None:
    """Dual-mode subperiosteal vs ct_cortical obeys exact closed-form scaling laws."""
    L = 400.0
    R = 14.0
    pct_ca = 0.70
    kappa2 = 1.0 - pct_ca  # 0.30
    mesh = build_solid_cylinder_mesh(length_mm=L, radius_mm=R, n_rings=24, n_theta=128)

    m_peri = analyze_bone_mesh(mesh, cortical_mode="subperiosteal")
    m_cort = analyze_bone_mesh(
        mesh, cortical_mode="ct_cortical", target_cortical_ratio=pct_ca
    )

    assert np.isclose(m_peri.cortical_ratio, 1.0, atol=1e-6)
    assert np.isclose(m_cort.cortical_ratio, pct_ca, rtol=1e-3)
    assert np.isclose(m_cort.A_mm2 / m_peri.A_mm2, pct_ca, rtol=1e-3)
    assert np.isclose(m_cort.I_mm4 / m_peri.I_mm4, 1.0 - kappa2 ** 2, rtol=1e-3)
    assert np.isclose(m_cort.r_g_mm / m_peri.r_g_mm, np.sqrt(1.0 + kappa2), rtol=1e-3)
    assert np.isclose(
        m_cort.slenderness / m_peri.slenderness,
        1.0 / np.sqrt(1.0 + kappa2),
        rtol=1e-3,
    )
    phi_peri = m_peri.I_mm4 / (m_peri.A_mm2 ** 2)
    phi_cort = m_cort.I_mm4 / (m_cort.A_mm2 ** 2)
    assert np.isclose(
        phi_cort / phi_peri, (1.0 + kappa2) / (1.0 - kappa2), rtol=1e-3
    )


def test_vtp_parser_meters_to_mm_conversion(tmp_path: Path) -> None:
    """ASCII VTK PolyData (.vtp) in meters parses accurately into millimeters."""
    L_mm, R_mm = 250.0, 12.0
    cyl = build_solid_cylinder_mesh(
        length_mm=L_mm, radius_mm=R_mm, n_rings=16, n_theta=64
    )
    verts_m = cyl.vertices / 1000.0
    faces = cyl.faces

    pts_str = " ".join(f"{x:.7f} {y:.7f} {z:.7f}" for x, y, z in verts_m)
    conn_str = " ".join(f"{a} {b} {c}" for a, b, c in faces)
    offs_str = " ".join(str(3 * (i + 1)) for i in range(len(faces)))

    vtp_xml = f"""<?xml version="1.0"?>
<VTKFile type="PolyData" version="0.1" byte_order="LittleEndian">
  <PolyData>
    <Piece NumberOfPoints="{len(verts_m)}" NumberOfPolys="{len(faces)}">
      <Points>
        <DataArray type="Float32" NumberOfComponents="3" format="ascii">{pts_str}</DataArray>
      </Points>
      <Polys>
        <DataArray type="Int32" Name="connectivity" format="ascii">{conn_str}</DataArray>
        <DataArray type="Int32" Name="offsets" format="ascii">{offs_str}</DataArray>
      </Polys>
    </Piece>
  </PolyData>
</VTKFile>
"""
    vtp_file = tmp_path / "cylinder_m.vtp"
    vtp_file.write_text(vtp_xml, encoding="utf-8")

    parsed = load_vtp_mesh(vtp_file, scale_to_mm=1000.0)
    res = analyze_bone_mesh(parsed)
    assert np.isclose(res.L_mm, L_mm, rtol=1e-3)
    assert np.isclose(res.A_mm2, np.pi * R_mm ** 2, rtol=1e-2)
    assert np.isclose(res.I_mm4, 0.25 * np.pi * R_mm ** 4, rtol=2e-2)


def test_real_anatomical_meshes_and_provenance() -> None:
    """Verify real anatomical BodyParts3D STL meshes, complexity, size, and SHA-256 provenance."""
    prov_path = _PROJECT_ROOT / "data" / "database_provenance.json"
    meshes_dir = _PROJECT_ROOT / "data" / "meshes"

    assert prov_path.exists(), f"Missing {prov_path}"
    prov = json.loads(prov_path.read_text(encoding="utf-8"))

    # Total data/meshes/ size must stay compact (<= 15 MB) for GitHub Pages
    total_bytes = sum(f.stat().st_size for f in meshes_dir.glob("*"))
    assert total_bytes <= 15_000_000, f"data/meshes/ too large: {total_bytes / 1e6:.2f} MB"

    # Must document BodyParts3D, OpenSim_NMBL, VerSe_BP3D_Remeshed, Imperial_ICL_35_MR, and CT literature
    for db_key in (
        "BodyParts3D",
        "OpenSim_NMBL",
        "VerSe_BP3D_Remeshed",
        "Imperial_ICL_35_MR",
        "Published_Human_CT_Lit",
    ):
        assert db_key in prov["databases"], f"Missing database record: {db_key}"

    bones_prov = prov["bones"]
    assert len(bones_prov) == 17

    # Every bone must be a genuine high-resolution anatomical mesh matching its SHA-256
    for bid, meta in bones_prov.items():
        stl_path = _PROJECT_ROOT / meta["output_mesh_file"]
        assert stl_path.exists()
        assert sha256_file(stl_path) == meta["output_sha256"]
        assert meta["vertices"] >= 1000, f"{bid} vertex count too low for real anatomy"
        assert meta["faces"] >= 2000, f"{bid} face count too low for real anatomy"
        assert meta["primary_database"] == "BodyParts3D"
        assert len(meta["fma_ids"]) >= 1
        assert len(meta["anatomical_world_pos_mm"]) == 3

    # Verify realistic adult human millimeter lengths from primary CSV
    df = pd.read_csv(_PROJECT_ROOT / "data" / "skeletal_metrics.csv").set_index("bone_id")
    assert 400.0 <= df.loc["femur", "L_mm"] <= 500.0
    assert 310.0 <= df.loc["tibia", "L_mm"] <= 420.0
    assert 270.0 <= df.loc["humerus", "L_mm"] <= 360.0
    assert 200.0 <= df.loc["radius", "L_mm"] <= 280.0
    assert 120.0 <= df.loc["clavicle", "L_mm"] <= 185.0


def test_multi_database_and_ct_literature_validation() -> None:
    """Verify multi_database_validation.csv, literature_ct_benchmarks.csv, and concordance stats."""
    multi_path = _PROJECT_ROOT / "data" / "multi_database_validation.csv"
    lit_path = _PROJECT_ROOT / "data" / "literature_ct_benchmarks.csv"
    stats_path = _PROJECT_ROOT / "data" / "validation_summary_stats.json"

    for p in (multi_path, lit_path, stats_path):
        assert p.exists(), f"Missing Phase 3 validation artifact: {p}"

    multi_df = pd.read_csv(multi_path)
    lit_df = pd.read_csv(lit_path)
    stats = json.loads(stats_path.read_text(encoding="utf-8"))

    # Exact reciprocity SMI * SSI == 1.0 across EVERY row of EVERY database
    recip = multi_df["SMI"].to_numpy(dtype=np.float64) * multi_df["SSI"].to_numpy(
        dtype=np.float64
    )
    assert np.allclose(recip, 1.0, rtol=1e-12, atol=1e-12)

    # All numeric validation values must be finite and strictly positive
    for col in (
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
    ):
        arr = multi_df[col].to_numpy(dtype=np.float64)
        assert np.all(np.isfinite(arr)), f"Non-finite values in multi_db {col}"
        assert np.all(arr > 0.0), f"Non-positive values in multi_db {col}"

    # Verify all required database cohorts exist
    expected_dbs = {
        "BodyParts3D_CT_Cortical",
        "BodyParts3D_Subperiosteal",
        "OpenSim_NMBL_CT_Cortical",
        "OpenSim_NMBL_Subperiosteal",
        "VerSe_BP3D_Remeshed",
        "Imperial_ICL_35_MR_CT_Cortical",
        "Imperial_ICL_35_MR_Subperiosteal",
        "Published_Human_CT_Lit",
    }
    assert expected_dbs.issubset(set(multi_df["source_database"].unique()))
    assert len(lit_df) >= 8
    assert lit_df["doi"].notna().all()

    # Cross-database rank & log-log concordance thresholds
    bp_vs_os = stats["pairwise_concordance"]["BodyParts3D_CT_vs_OpenSim_CT"]
    assert bp_vs_os["spearman_rho_SMI"] >= 0.90
    assert bp_vs_os["pearson_log10_r_SMI"] >= 0.95

    bp_vs_lit = stats["pairwise_concordance"]["BodyParts3D_CT_vs_Published_Human_CT_All9"]
    assert bp_vs_lit["spearman_rho_SMI"] >= 0.90
    assert bp_vs_lit["pearson_log10_r_SMI"] >= 0.95

    # Differential sensitivity: SMI shifts modestly (<25%) while HBCSR amplifies strongly (>50%)
    ps = stats["periosteal_vs_endosteal_sensitivity"]
    assert abs(ps["mean_SMI_shift_pct"]) < 25.0
    assert ps["mean_HBCSR_shift_pct"] > 50.0

    # Imperial 35-subject cohort: dimensionless SMI reduces CV by >2.5x compared to raw I_mm4
    icl = stats["imperial_35_subject_cohort"]
    for bid in ("femur", "tibia", "fibula"):
        assert icl[bid]["n_subjects"] >= 30
        assert icl[bid]["cv_reduction_I_to_SMI_factor"] >= 2.5


def test_human_sample_inventory_and_deduplicated_totals() -> None:
    """Verify data/human_sample_inventory.csv and human_sample_totals have zero double-counting."""
    inv_path = _PROJECT_ROOT / "data" / "human_sample_inventory.csv"
    stats_path = _PROJECT_ROOT / "data" / "validation_summary_stats.json"

    assert inv_path.exists(), f"Missing human sample inventory CSV: {inv_path}"
    assert stats_path.exists(), f"Missing validation summary JSON: {stats_path}"

    inv_df = pd.read_csv(inv_path, keep_default_na=False)
    stats = json.loads(stats_path.read_text(encoding="utf-8"))

    # Schema, row counts, and non-null / non-negative invariants
    assert list(inv_df.columns) == HUMAN_SAMPLE_INVENTORY_COLUMNS
    assert len(inv_df) == 16
    assert inv_df["cohort_id"].is_unique
    for col in HUMAN_SAMPLE_INVENTORY_COLUMNS:
        assert (inv_df[col].astype(str).str.strip() != "").all(), f"Blank value in {col}"

    humans = inv_df["unique_humans_n"].astype(int)
    scans = inv_df["bone_specimens_or_scans_n"].astype(int)
    assert (humans >= 0).all()
    assert (scans > 0).all()

    lit = inv_df.loc[inv_df["source_category"] == "literature_ct"]
    d3d = inv_df.loc[inv_df["source_category"] == "direct_3d_database"]
    assert len(lit) == 12
    assert len(d3d) == 4
    assert set(inv_df["source_category"].unique()) == {"literature_ct", "direct_3d_database"}
    assert set(inv_df["population_type"].unique()) == {"living", "cadaveric", "template_derived"}

    # Explicit de-duplication invariants across overlapping publications and templates
    by_id = inv_df.set_index("cohort_id")
    assert int(by_id.loc["panjabi_1991ab", "unique_humans_n"]) == 12
    assert int(by_id.loc["panjabi_1991ab", "bone_specimens_or_scans_n"]) == 24
    assert int(by_id.loc["murach_2017", "unique_humans_n"]) == 76
    assert int(by_id.loc["murach_2017", "bone_specimens_or_scans_n"]) == 122
    assert int(by_id.loc["macintosh_stock_2019", "unique_humans_n"]) == 26
    assert int(by_id.loc["macintosh_stock_2019", "bone_specimens_or_scans_n"]) == 75
    assert int(by_id.loc["macintosh_pinhasi_stock_2017", "unique_humans_n"]) == 31
    assert int(by_id.loc["macintosh_pinhasi_stock_2017", "bone_specimens_or_scans_n"]) == 31
    assert int(by_id.loc["patted_kumar_2020", "unique_humans_n"]) == 32
    assert int(by_id.loc["patted_kumar_2020", "bone_specimens_or_scans_n"]) == 64
    assert int(by_id.loc["verse_bp3d_remeshed", "unique_humans_n"]) == 0
    assert int(by_id.loc["verse_bp3d_remeshed", "bone_specimens_or_scans_n"]) == 3

    # Exact parity between CSV sums, compute_human_sample_totals(), and validation_summary_stats.json
    assert "human_sample_totals" in stats
    totals = stats["human_sample_totals"]
    recomputed = compute_human_sample_totals(inv_df)
    assert totals == recomputed

    assert totals["literature_studies_count"] == 12
    assert totals["literature_unique_humans_n"] == 565
    assert totals["literature_primary_9bone_benchmark_humans_n"] == 308
    assert totals["literature_primary_9bone_benchmark_scans_n"] == 427
    assert totals["literature_cortical_calibration_corroboration_humans_n"] == 257
    assert totals["literature_cortical_calibration_corroboration_scans_n"] == 364
    assert (
        totals["literature_primary_9bone_benchmark_humans_n"]
        + totals["literature_cortical_calibration_corroboration_humans_n"]
        == totals["literature_unique_humans_n"]
    )
    assert totals["literature_living_humans_n"] == 352
    assert totals["literature_cadaveric_donors_n"] == 213
    assert (
        totals["literature_living_humans_n"] + totals["literature_cadaveric_donors_n"]
        == totals["literature_unique_humans_n"]
    )
    assert totals["literature_total_bone_scans_n"] == 791

    assert totals["direct_3d_databases_count"] == 4
    assert totals["direct_3d_unique_humans_n"] == 37
    assert totals["direct_3d_living_humans_n"] == 36
    assert totals["direct_3d_cadaveric_donors_n"] == 1
    assert totals["direct_3d_total_meshes_n"] == 139

    assert totals["grand_total_unique_humans_n"] == 602
    assert totals["grand_total_living_humans_n"] == 388
    assert totals["grand_total_cadaveric_donors_n"] == 214
    assert (
        totals["grand_total_living_humans_n"] + totals["grand_total_cadaveric_donors_n"]
        == totals["grand_total_unique_humans_n"]
    )
    assert totals["grand_total_evaluated_bones_n"] == 930
    assert (
        totals["literature_unique_humans_n"] + totals["direct_3d_unique_humans_n"]
        == totals["grand_total_unique_humans_n"]
    )
    assert (
        totals["literature_total_bone_scans_n"] + totals["direct_3d_total_meshes_n"]
        == totals["grand_total_evaluated_bones_n"]
    )
