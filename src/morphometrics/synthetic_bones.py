"""Synthetic anatomically coherent 3D human skeletal bone mesh generator.

Generates 17 representative human bones as clean, watertight 3D STL meshes
(plus an OBJ reference mesh to verify OBJ loading) inside ``data/meshes/``:

- Axial reference (``region="axial"``, ``is_axial_ref=True``):
    cervical_c4, thoracic_t7, lumbar_l3, sacrum
- Axial thoracic (``region="axial"``, ``is_axial_ref=False``):
    sternum, rib_vii
- Girdle (``region="girdle"``, ``is_axial_ref=False``):
    clavicle, scapula, pelvis_ilium
- Upper limb (``region="upper_limb"``, ``is_axial_ref=False``):
    humerus, radius, ulna, metacarpal_iii
- Lower limb (``region="lower_limb"``, ``is_axial_ref=False``):
    femur, tibia, fibula, metatarsal_i

All generated meshes are built in millimeters (mm) with canonical local
alignment (centroid near origin, primary anatomical longitudinal axis along Y),
watertight 2-manifold topology, realistic flared epiphyses/processes, and
enclosed medullary cavities for hollow cortical long bones.

Also exports analytical primitive builders (``build_solid_cylinder_mesh``,
``build_hollow_tube_mesh``, ``build_elliptical_tube_mesh``) for unit testing.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Tuple, Union

import numpy as np
import trimesh


@dataclass(frozen=True)
class BoneSpec:
    """Metadata and geometry recipe for a synthetic human bone."""

    bone_id: str
    bone_name: str
    region: str
    is_axial_ref: bool
    builder: Callable[[], trimesh.Trimesh]


# ---------------------------------------------------------------------------
# Watertight parametric loft primitives
# ---------------------------------------------------------------------------


def _build_loft_shell(
    rings: np.ndarray,
    inward: bool = False,
) -> trimesh.Trimesh:
    """Construct a watertight capped lofted shell from ``(M, N, 3)`` ring points.

    ``rings[i, j]`` has increasing longitudinal coordinate along ``i`` and
    counter-clockwise azimuth ``theta_j`` in the ``(x, z)`` plane via
    ``(r cos theta, y, r sin theta)``.
    """
    m, n, _ = rings.shape
    if m < 2 or n < 3:
        raise ValueError(f"Need at least 2 rings and 3 angular segments; got {(m, n)}.")

    verts = rings.reshape(-1, 3).astype(np.float64)
    bot_center = rings[0].mean(axis=0, keepdims=True)
    top_center = rings[-1].mean(axis=0, keepdims=True)
    bot_idx = len(verts)
    top_idx = len(verts) + 1
    verts = np.vstack([verts, bot_center, top_center])

    faces: List[Tuple[int, int, int]] = []

    # Side wall quads -> 2 triangles each
    for i in range(m - 1):
        row0 = i * n
        row1 = (i + 1) * n
        for j in range(n):
            jn = (j + 1) % n
            a = row0 + j
            b = row1 + j
            c = row1 + jn
            d = row0 + jn
            faces.append((a, b, c))
            faces.append((a, c, d))

    # Bottom cap (normal along -Y)
    for j in range(n):
        jn = (j + 1) % n
        faces.append((bot_idx, j, jn))

    # Top cap (normal along +Y)
    top_row = (m - 1) * n
    for j in range(n):
        jn = (j + 1) % n
        faces.append((top_idx, top_row + jn, top_row + j))

    faces_arr = np.asarray(faces, dtype=np.int64)
    if inward:
        faces_arr = faces_arr[:, [0, 2, 1]]

    mesh = trimesh.Trimesh(vertices=verts, faces=faces_arr, process=False)
    return mesh


def _smoothstep_bump(t: np.ndarray, center: float, width: float) -> np.ndarray:
    """Smooth localized Gaussian-like anatomical prominence bump."""
    return np.exp(-0.5 * ((t - center) / width) ** 2)


def _epiphysis_flare(
    t: np.ndarray,
    prox_scale: float,
    dist_scale: float,
    prox_span: float = 0.14,
    dist_span: float = 0.14,
) -> np.ndarray:
    """Smooth diaphyseal-to-epiphyseal flare profile that stays flat (~1.0) at midshaft."""
    # Tapered gently right at the very tips (0..0.03 and 0.97..1.0) for rounded articular caps
    prox_flare = (prox_scale - 1.0) * np.exp(-((t - 0.06) / prox_span) ** 2)
    dist_flare = (dist_scale - 1.0) * np.exp(-((t - 0.94) / dist_span) ** 2)
    # Soft articular rounding near t=0 and t=1
    tip_round = np.ones_like(t)
    low_mask = t < 0.045
    high_mask = t > 0.955
    tip_round[low_mask] = 0.62 + 0.38 * np.sin(0.5 * np.pi * (t[low_mask] / 0.045))
    tip_round[high_mask] = 0.62 + 0.38 * np.sin(
        0.5 * np.pi * ((1.0 - t[high_mask]) / 0.045)
    )
    return (1.0 + prox_flare + dist_flare) * tip_round


def _build_hollow_long_bone(
    length_mm: float,
    rx_mid: float,
    rz_mid: float,
    inner_ratio: float,
    prox_flare_x: float = 1.85,
    prox_flare_z: float = 1.65,
    dist_flare_x: float = 1.95,
    dist_flare_z: float = 1.55,
    bow_x: float = 0.0,
    bow_z: float = 0.0,
    s_curve_x: float = 0.0,
    prox_offset_x: float = 0.0,
    triangular_crest: float = 0.0,
    posterior_ridge: float = 0.0,
    n_rings: int = 56,
    n_theta: int = 48,
) -> trimesh.Trimesh:
    """Build an anatomically contoured hollow cortical long bone (watertight 2-shell)."""
    t = np.linspace(0.0, 1.0, n_rings)
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)

    # Centerline in canonical Y-up coordinates
    y = (t - 0.5) * length_mm
    cx = (
        bow_x * np.sin(np.pi * t)
        + s_curve_x * np.sin(2.0 * np.pi * t)
        + prox_offset_x * np.exp(-((t - 0.05) / 0.08) ** 2)
    )
    cz = bow_z * np.sin(np.pi * t)

    fx = _epiphysis_flare(t, prox_flare_x, dist_flare_x)
    fz = _epiphysis_flare(t, prox_flare_z, dist_flare_z)

    # Angular cross-sectional shaping (e.g. tibial anterior crest or femoral linea aspera)
    shaft_weight = np.exp(-((t - 0.5) / 0.30) ** 2)  # strongest along diaphysis

    outer_rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        shape_mod = 1.0
        if triangular_crest != 0.0:
            shape_mod = shape_mod + triangular_crest * shaft_weight[i] * np.cos(
                3.0 * theta
            )
        if posterior_ridge != 0.0:
            # Localized ridge along posterior face (theta ~ 3*pi/2, sin_t ~ -1)
            shape_mod = shape_mod + posterior_ridge * shaft_weight[i] * np.exp(
                -0.5 * ((theta - 1.5 * np.pi) / 0.35) ** 2
            )

        rx = rx_mid * fx[i] * shape_mod
        rz = rz_mid * fz[i] * shape_mod
        outer_rings[i, :, 0] = cx[i] + rx * cos_t
        outer_rings[i, :, 1] = y[i]
        outer_rings[i, :, 2] = cz[i] + rz * sin_t

    outer_mesh = _build_loft_shell(outer_rings, inward=False)

    # Enclosed medullary cavity spanning diaphysis (14% to 86% of bone length)
    t_cav = np.linspace(0.14, 0.86, 32)
    y_cav = (t_cav - 0.5) * length_mm
    cx_cav = (
        bow_x * np.sin(np.pi * t_cav)
        + s_curve_x * np.sin(2.0 * np.pi * t_cav)
        + prox_offset_x * np.exp(-((t_cav - 0.05) / 0.08) ** 2)
    )
    cz_cav = bow_z * np.sin(np.pi * t_cav)

    # Smooth end-taper of cavity strictly inside metaphyses, uniform in midshaft (0.35..0.65)
    cav_taper = np.ones_like(t_cav)
    low_c = t_cav < 0.24
    high_c = t_cav > 0.76
    cav_taper[low_c] = 0.25 + 0.75 * np.sin(
        0.5 * np.pi * ((t_cav[low_c] - 0.14) / 0.10)
    )
    cav_taper[high_c] = 0.25 + 0.75 * np.sin(
        0.5 * np.pi * ((0.86 - t_cav[high_c]) / 0.10)
    )

    inner_rings = np.zeros((len(t_cav), n_theta, 3), dtype=np.float64)
    for i in range(len(t_cav)):
        rxi = rx_mid * inner_ratio * cav_taper[i]
        rzi = rz_mid * inner_ratio * cav_taper[i]
        inner_rings[i, :, 0] = cx_cav[i] + rxi * cos_t
        inner_rings[i, :, 1] = y_cav[i]
        inner_rings[i, :, 2] = cz_cav[i] + rzi * sin_t

    inner_mesh = _build_loft_shell(inner_rings, inward=True)

    # Concatenate outer + inward cavity without altering normal winding
    combined_verts = np.vstack([outer_mesh.vertices, inner_mesh.vertices])
    combined_faces = np.vstack(
        [outer_mesh.faces, inner_mesh.faces + len(outer_mesh.vertices)]
    )
    bone = trimesh.Trimesh(vertices=combined_verts, faces=combined_faces, process=False)

    # Re-center bounding-box centroid at origin cleanly
    bone.vertices -= bone.bounding_box.centroid
    return bone


def _build_vertebra_mesh(
    height_mm: float,
    body_rx: float,
    body_rz: float,
    kidney_indent: float = 0.12,
    posterior_arch_bump: float = 0.18,
    n_rings: int = 36,
    n_theta: int = 48,
) -> trimesh.Trimesh:
    """Build a solid trabecular vertebral segment (body + articular rims + posterior ridge).

    Cranio-caudal height is slightly greater than transverse diameter so PC1
    aligns directly with the anatomical vertical load-bearing spinal axis.
    """
    t = np.linspace(0.0, 1.0, n_rings)
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)
    y = (t - 0.5) * height_mm

    # Slight hourglass waisting at mid-body + superior/inferior endplate rims
    waist = 1.0 - 0.08 * np.sin(np.pi * t)
    end_round = np.ones_like(t)
    end_round[0] = 0.90
    end_round[-1] = 0.90

    rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        # Kidney-shaped anterior body + subtle dorsal neural-arch prominence
        # Posterior side around theta = 3*pi/2 (sin_t = -1)
        dorsal = np.exp(-0.5 * ((theta - 1.5 * np.pi) / 0.55) ** 2)
        lateral_pedicles = np.exp(-0.5 * ((theta - 1.2 * np.pi) / 0.28) ** 2) + np.exp(
            -0.5 * ((theta - 1.8 * np.pi) / 0.28) ** 2
        )
        # Concave posterior vertebral canal groove flanked by pedicle/articular pillars
        profile_mod = (
            1.0
            - kidney_indent * dorsal
            + posterior_arch_bump * lateral_pedicles * (0.6 + 0.4 * np.cos(2.0 * np.pi * t[i]))
        )
        rx = body_rx * waist[i] * end_round[i] * profile_mod
        rz = body_rz * waist[i] * end_round[i] * profile_mod
        rings[i, :, 0] = rx * cos_t
        rings[i, :, 1] = y[i]
        rings[i, :, 2] = rz * sin_t

    mesh = _build_loft_shell(rings, inward=False)
    mesh.vertices -= mesh.bounding_box.centroid
    return mesh


def _build_sacrum_mesh(n_rings: int = 44, n_theta: int = 48) -> trimesh.Trimesh:
    """Build a solid triangular fused sacrum (S1–S5) with anterior pelvic curve."""
    length_mm = 104.0
    t = np.linspace(0.0, 1.0, n_rings)  # 0 = inferior apex, 1 = superior S1 promontory
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)
    y = (t - 0.5) * length_mm

    # Broad superior alae (~43 mm half-width) tapering cleanly to apex (~13 mm half-width)
    rx_profile = 13.0 + 30.0 * (t ** 0.85)
    rz_profile = 7.5 + 9.0 * (t ** 0.75)
    # Subtle anterior sacral concavity along Z
    cz = -8.5 * np.sin(np.pi * t)

    rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        # Subtle dorsal median sacral crest
        crest = 1.0 + 0.14 * np.exp(-0.5 * ((theta - 1.5 * np.pi) / 0.30) ** 2)
        rings[i, :, 0] = rx_profile[i] * cos_t
        rings[i, :, 1] = y[i]
        rings[i, :, 2] = cz[i] + rz_profile[i] * crest * sin_t

    mesh = _build_loft_shell(rings, inward=False)
    mesh.vertices -= mesh.bounding_box.centroid
    return mesh


def _build_sternum_mesh(n_rings: int = 44, n_theta: int = 44) -> trimesh.Trimesh:
    """Build a solid anatomical sternum (manubrium + body + xiphoid taper)."""
    length_mm = 165.0
    t = np.linspace(0.0, 1.0, n_rings)  # 0 = xiphoid, 1 = manubrium
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)
    y = (t - 0.5) * length_mm

    # Xiphoid narrow -> gladiolus (~18 mm half-width) -> manubrium flare (~28 mm half-width)
    rx = (
        7.5
        + 11.0 * _smoothstep_bump(t, 0.45, 0.28)
        + 21.0 * _smoothstep_bump(t, 0.88, 0.13)
    )
    rz = 5.5 + 2.0 * _smoothstep_bump(t, 0.86, 0.18)
    # Slight sternal angle bend along Z
    cz = 3.5 * np.sin(np.pi * t)

    rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        # Superellipse-like flat plate cross-section
        r_super = (np.abs(cos_t) ** 2.6 + np.abs(sin_t) ** 2.6) ** (-1.0 / 2.6)
        rings[i, :, 0] = rx[i] * r_super * cos_t
        rings[i, :, 1] = y[i]
        rings[i, :, 2] = cz[i] + rz[i] * r_super * sin_t

    mesh = _build_loft_shell(rings, inward=False)
    mesh.vertices -= mesh.bounding_box.centroid
    return mesh


def _build_scapula_mesh(n_rings: int = 44, n_theta: int = 48) -> trimesh.Trimesh:
    """Build a contoured triangular scapular blade with dorsal scapular spine ridge."""
    length_mm = 160.0
    t = np.linspace(0.0, 1.0, n_rings)  # 0 = inferior angle, 1 = superior border/acromion
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)
    y = (t - 0.5) * length_mm

    # Triangular blade widening superiorly, rounding near superior angle
    rx = 12.0 + 38.0 * np.sin(0.85 * np.pi * t) + 12.0 * _smoothstep_bump(t, 0.78, 0.16)
    rz = 5.5 + 4.5 * _smoothstep_bump(t, 0.72, 0.18)
    cx = 6.0 * (t - 0.5)

    rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        # Dorsal scapular spine protrusion along posterior face
        spine = 1.0 + 0.65 * _smoothstep_bump(np.array([t[i]]), 0.68, 0.22)[0] * np.exp(
            -0.5 * ((theta - 1.5 * np.pi) / 0.35) ** 2
        )
        rings[i, :, 0] = cx[i] + rx[i] * cos_t
        rings[i, :, 1] = y[i]
        rings[i, :, 2] = rz[i] * spine * sin_t

    mesh = _build_loft_shell(rings, inward=False)
    mesh.vertices -= mesh.bounding_box.centroid
    return mesh


def _build_pelvis_ilium_mesh(n_rings: int = 48, n_theta: int = 48) -> trimesh.Trimesh:
    """Build a broad curved os coxae / iliac wing & acetabular load-bearing pillar."""
    length_mm = 195.0
    t = np.linspace(0.0, 1.0, n_rings)  # 0 = ischial tuberosity, 1 = iliac crest
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)
    y = (t - 0.5) * length_mm

    # Narrower ischial pillar -> thick acetabular neck -> broad flared iliac fan
    rx = (
        22.0
        + 36.0 * _smoothstep_bump(t, 0.76, 0.26)
        + 14.0 * _smoothstep_bump(t, 0.35, 0.22)
    )
    rz = 13.0 + 9.0 * _smoothstep_bump(t, 0.42, 0.20)
    # Gentle helical pelvic basin curve
    cx = 8.0 * np.sin(np.pi * t)
    cz = 14.0 * np.sin(np.pi * t)

    rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        # Slight iliac fossa concavity + gluteal buttress
        buttress = 1.0 + 0.18 * np.cos(2.0 * theta)
        rings[i, :, 0] = cx[i] + rx[i] * cos_t
        rings[i, :, 1] = y[i]
        rings[i, :, 2] = cz[i] + rz[i] * buttress * sin_t

    mesh = _build_loft_shell(rings, inward=False)
    mesh.vertices -= mesh.bounding_box.centroid
    return mesh


# ---------------------------------------------------------------------------
# Analytical primitive builders (for pytest verification)
# ---------------------------------------------------------------------------


def build_solid_cylinder_mesh(
    length_mm: float = 200.0,
    radius_mm: float = 12.0,
    n_rings: int = 32,
    n_theta: int = 128,
) -> trimesh.Trimesh:
    """Build a high-resolution watertight solid circular cylinder along Y."""
    t = np.linspace(0.0, 1.0, n_rings)
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    y = (t - 0.5) * length_mm
    rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        rings[i, :, 0] = radius_mm * np.cos(theta)
        rings[i, :, 1] = y[i]
        rings[i, :, 2] = radius_mm * np.sin(theta)
    return _build_loft_shell(rings, inward=False)


def build_hollow_tube_mesh(
    length_mm: float = 300.0,
    outer_radius_mm: float = 14.0,
    inner_radius_mm: float = 8.5,
    n_rings: int = 32,
    n_theta: int = 128,
) -> trimesh.Trimesh:
    """Build a watertight genus-1 hollow circular tube with annular end-caps along Y."""
    if not (0.0 < inner_radius_mm < outer_radius_mm):
        raise ValueError("Require 0 < inner_radius_mm < outer_radius_mm.")

    t = np.linspace(0.0, 1.0, n_rings)
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    y = (t - 0.5) * length_mm
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)

    outer_rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    inner_rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        outer_rings[i, :, 0] = outer_radius_mm * cos_t
        outer_rings[i, :, 1] = y[i]
        outer_rings[i, :, 2] = outer_radius_mm * sin_t
        inner_rings[i, :, 0] = inner_radius_mm * cos_t
        inner_rings[i, :, 1] = y[i]
        inner_rings[i, :, 2] = inner_radius_mm * sin_t

    n_outer_verts = n_rings * n_theta
    verts = np.vstack([outer_rings.reshape(-1, 3), inner_rings.reshape(-1, 3)])

    faces: List[Tuple[int, int, int]] = []
    # Outer wall (outward normals)
    for i in range(n_rings - 1):
        r0 = i * n_theta
        r1 = (i + 1) * n_theta
        for j in range(n_theta):
            jn = (j + 1) % n_theta
            faces.append((r0 + j, r1 + j, r1 + jn))
            faces.append((r0 + j, r1 + jn, r0 + jn))

    # Inner wall (inward normals pointing into bore)
    for i in range(n_rings - 1):
        r0 = n_outer_verts + i * n_theta
        r1 = n_outer_verts + (i + 1) * n_theta
        for j in range(n_theta):
            jn = (j + 1) % n_theta
            faces.append((r0 + j, r1 + jn, r1 + j))
            faces.append((r0 + j, r0 + jn, r1 + jn))

    # Bottom annular end-cap (normal along -Y)
    for j in range(n_theta):
        jn = (j + 1) % n_theta
        o0 = j
        o1 = jn
        i0 = n_outer_verts + j
        i1 = n_outer_verts + jn
        faces.append((o0, o1, i1))
        faces.append((o0, i1, i0))

    # Top annular end-cap (normal along +Y)
    top_o = (n_rings - 1) * n_theta
    top_i = n_outer_verts + (n_rings - 1) * n_theta
    for j in range(n_theta):
        jn = (j + 1) % n_theta
        o0 = top_o + j
        o1 = top_o + jn
        i0 = top_i + j
        i1 = top_i + jn
        faces.append((o0, i1, o1))
        faces.append((o0, i0, i1))

    return trimesh.Trimesh(
        vertices=verts, faces=np.asarray(faces, dtype=np.int64), process=False
    )


def build_elliptical_tube_mesh(
    length_mm: float = 250.0,
    outer_rx_mm: float = 15.0,
    outer_rz_mm: float = 9.0,
    inner_rx_mm: float = 9.0,
    inner_rz_mm: float = 5.4,
    n_rings: int = 32,
    n_theta: int = 128,
) -> trimesh.Trimesh:
    """Build a watertight hollow elliptical tube along Y (anisotropic I_min != I_max)."""
    t = np.linspace(0.0, 1.0, n_rings)
    theta = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    y = (t - 0.5) * length_mm
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)

    outer_rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    inner_rings = np.zeros((n_rings, n_theta, 3), dtype=np.float64)
    for i in range(n_rings):
        outer_rings[i, :, 0] = outer_rx_mm * cos_t
        outer_rings[i, :, 1] = y[i]
        outer_rings[i, :, 2] = outer_rz_mm * sin_t
        inner_rings[i, :, 0] = inner_rx_mm * cos_t
        inner_rings[i, :, 1] = y[i]
        inner_rings[i, :, 2] = inner_rz_mm * sin_t

    n_outer = n_rings * n_theta
    verts = np.vstack([outer_rings.reshape(-1, 3), inner_rings.reshape(-1, 3)])
    faces: List[Tuple[int, int, int]] = []

    for i in range(n_rings - 1):
        r0 = i * n_theta
        r1 = (i + 1) * n_theta
        for j in range(n_theta):
            jn = (j + 1) % n_theta
            faces.append((r0 + j, r1 + j, r1 + jn))
            faces.append((r0 + j, r1 + jn, r0 + jn))

    for i in range(n_rings - 1):
        r0 = n_outer + i * n_theta
        r1 = n_outer + (i + 1) * n_theta
        for j in range(n_theta):
            jn = (j + 1) % n_theta
            faces.append((r0 + j, r1 + jn, r1 + j))
            faces.append((r0 + j, r0 + jn, r1 + jn))

    for j in range(n_theta):
        jn = (j + 1) % n_theta
        faces.append((j, jn, n_outer + jn))
        faces.append((j, n_outer + jn, n_outer + j))

    top_o = (n_rings - 1) * n_theta
    top_i = n_outer + (n_rings - 1) * n_theta
    for j in range(n_theta):
        jn = (j + 1) % n_theta
        faces.append((top_o + j, top_i + jn, top_o + jn))
        faces.append((top_o + j, top_i + j, top_i + jn))

    return trimesh.Trimesh(
        vertices=verts, faces=np.asarray(faces, dtype=np.int64), process=False
    )


# ---------------------------------------------------------------------------
# Catalog of 17 representative synthetic human bones
# ---------------------------------------------------------------------------


def get_human_bone_catalog() -> List[BoneSpec]:
    """Return the ordered catalog of 17 synthetic human skeletal bones."""
    return [
        # --- Axial Reference (load-bearing vertebral column & sacrum) ---
        BoneSpec(
            bone_id="cervical_c4",
            bone_name="Cervical Vertebra C4",
            region="axial",
            is_axial_ref=True,
            builder=lambda: _build_vertebra_mesh(
                height_mm=28.0, body_rx=12.0, body_rz=10.2, kidney_indent=0.10
            ),
        ),
        BoneSpec(
            bone_id="thoracic_t7",
            bone_name="Thoracic Vertebra T7",
            region="axial",
            is_axial_ref=True,
            builder=lambda: _build_vertebra_mesh(
                height_mm=35.0, body_rx=16.0, body_rz=14.5, kidney_indent=0.12
            ),
        ),
        BoneSpec(
            bone_id="lumbar_l3",
            bone_name="Lumbar Vertebra L3",
            region="axial",
            is_axial_ref=True,
            builder=lambda: _build_vertebra_mesh(
                height_mm=44.0, body_rx=21.5, body_rz=18.5, kidney_indent=0.14
            ),
        ),
        BoneSpec(
            bone_id="sacrum",
            bone_name="Sacrum",
            region="axial",
            is_axial_ref=True,
            builder=_build_sacrum_mesh,
        ),
        # --- Axial Thoracic (non-reference) ---
        BoneSpec(
            bone_id="sternum",
            bone_name="Sternum",
            region="axial",
            is_axial_ref=False,
            builder=_build_sternum_mesh,
        ),
        BoneSpec(
            bone_id="rib_vii",
            bone_name="Seventh Rib (Rib VII)",
            region="axial",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=215.0,
                rx_mid=6.5,
                rz_mid=3.6,
                inner_ratio=0.56,
                prox_flare_x=1.25,
                prox_flare_z=1.35,
                dist_flare_x=1.20,
                dist_flare_z=1.15,
                bow_z=34.0,
            ),
        ),
        # --- Girdles ---
        BoneSpec(
            bone_id="clavicle",
            bone_name="Clavicle",
            region="girdle",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=150.0,
                rx_mid=6.4,
                rz_mid=5.4,
                inner_ratio=0.56,
                prox_flare_x=1.65,
                prox_flare_z=1.55,
                dist_flare_x=1.80,
                dist_flare_z=1.15,
                s_curve_x=11.0,
            ),
        ),
        BoneSpec(
            bone_id="scapula",
            bone_name="Scapula",
            region="girdle",
            is_axial_ref=False,
            builder=_build_scapula_mesh,
        ),
        BoneSpec(
            bone_id="pelvis_ilium",
            bone_name="Pelvis (Ilium)",
            region="girdle",
            is_axial_ref=False,
            builder=_build_pelvis_ilium_mesh,
        ),
        # --- Upper Limb ---
        BoneSpec(
            bone_id="humerus",
            bone_name="Humerus",
            region="upper_limb",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=320.0,
                rx_mid=10.8,
                rz_mid=10.0,
                inner_ratio=0.60,
                prox_flare_x=2.15,
                prox_flare_z=2.05,
                dist_flare_x=2.35,
                dist_flare_z=1.40,
                prox_offset_x=6.0,
            ),
        ),
        BoneSpec(
            bone_id="radius",
            bone_name="Radius",
            region="upper_limb",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=245.0,
                rx_mid=7.0,
                rz_mid=6.2,
                inner_ratio=0.58,
                prox_flare_x=1.60,
                prox_flare_z=1.60,
                dist_flare_x=2.10,
                dist_flare_z=1.55,
                bow_x=6.5,
            ),
        ),
        BoneSpec(
            bone_id="ulna",
            bone_name="Ulna",
            region="upper_limb",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=265.0,
                rx_mid=6.8,
                rz_mid=6.1,
                inner_ratio=0.56,
                prox_flare_x=2.20,
                prox_flare_z=2.35,
                dist_flare_x=1.40,
                dist_flare_z=1.40,
                bow_z=4.5,
            ),
        ),
        BoneSpec(
            bone_id="metacarpal_iii",
            bone_name="Third Metacarpal",
            region="upper_limb",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=68.0,
                rx_mid=4.6,
                rz_mid=4.3,
                inner_ratio=0.57,
                prox_flare_x=1.60,
                prox_flare_z=1.55,
                dist_flare_x=1.55,
                dist_flare_z=1.50,
                bow_z=1.8,
            ),
        ),
        # --- Lower Limb ---
        BoneSpec(
            bone_id="femur",
            bone_name="Femur",
            region="lower_limb",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=450.0,
                rx_mid=14.6,
                rz_mid=13.8,
                inner_ratio=0.59,
                prox_flare_x=2.25,
                prox_flare_z=1.75,
                dist_flare_x=2.45,
                dist_flare_z=1.95,
                bow_z=11.0,
                prox_offset_x=14.0,
                posterior_ridge=0.11,
            ),
        ),
        BoneSpec(
            bone_id="tibia",
            bone_name="Tibia",
            region="lower_limb",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=370.0,
                rx_mid=13.4,
                rz_mid=11.8,
                inner_ratio=0.57,
                prox_flare_x=2.40,
                prox_flare_z=2.05,
                dist_flare_x=1.85,
                dist_flare_z=1.65,
                triangular_crest=0.09,
            ),
        ),
        BoneSpec(
            bone_id="fibula",
            bone_name="Fibula",
            region="lower_limb",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=355.0,
                rx_mid=6.5,
                rz_mid=5.9,
                inner_ratio=0.57,
                prox_flare_x=1.75,
                prox_flare_z=1.65,
                dist_flare_x=1.80,
                dist_flare_z=1.60,
            ),
        ),
        BoneSpec(
            bone_id="metatarsal_i",
            bone_name="First Metatarsal",
            region="lower_limb",
            is_axial_ref=False,
            builder=lambda: _build_hollow_long_bone(
                length_mm=65.0,
                rx_mid=6.9,
                rz_mid=6.3,
                inner_ratio=0.53,
                prox_flare_x=1.70,
                prox_flare_z=1.80,
                dist_flare_x=1.65,
                dist_flare_z=1.55,
                bow_z=1.5,
            ),
        ),
    ]


def generate_synthetic_skeleton(
    meshes_dir: Union[Path, str],
    export_obj_sample: bool = True,
) -> Dict[str, Path]:
    """Generate all 17 watertight human bone STL meshes (plus an OBJ test mesh).

    Returns a mapping ``{bone_id: stl_path}``.
    """
    out_dir = Path(meshes_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    written: Dict[str, Path] = {}
    for spec in get_human_bone_catalog():
        mesh = spec.builder()
        if not mesh.is_watertight:
            raise RuntimeError(
                f"Generated synthetic mesh for '{spec.bone_id}' is not watertight!"
            )

        stl_path = out_dir / f"{spec.bone_id}.stl"
        mesh.export(str(stl_path), file_type="stl")
        written[spec.bone_id] = stl_path

        # Export an OBJ companion mesh for femur to validate end-to-end OBJ support
        if export_obj_sample and spec.bone_id == "femur":
            obj_path = out_dir / "femur_sample.obj"
            mesh.export(str(obj_path), file_type="obj")

    return written
