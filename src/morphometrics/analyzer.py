"""3D computational skeletal morphometrics core.

Loads 3D bone meshes in ``.stl`` and ``.obj`` formats via ``trimesh``, aligns
each mesh canonically using exact surface-area-weighted PCA (invariant to rigid
3D rotations, translations, and triangulation density), extracts orthogonal
midshaft 2D cross-sections (preserving interior medullary holes in hollow
cortical tubes), and computes cross-sectional area ``A_mm2``, principal second
moments of area ``I_min_mm4``, ``I_max_mm4``, effective bending moment
``I_mm4 = 0.5 * (I_min_mm4 + I_max_mm4)``, and cortical area ratio via exact
Green's theorem polygon integration.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple, Union

import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union


@dataclass(frozen=True)
class CrossSectionMetrics:
    """Geometric and flexural properties of a single 2D bone cross-section."""

    u_fraction: float
    u_mm: float
    A_mm2: float
    A_outer_mm2: float
    I_xx_mm4: float
    I_yy_mm4: float
    I_xy_mm4: float
    I_min_mm4: float
    I_max_mm4: float
    I_mm4: float
    cortical_ratio: float
    n_polygons: int
    n_holes: int


@dataclass(frozen=True)
class BoneMorphometrics:
    """Primary morphometric measurements extracted from a 3D bone mesh."""

    L_mm: float
    A_mm2: float
    I_mm4: float
    I_min_mm4: float
    I_max_mm4: float
    r_g_mm: float
    slenderness: float
    cortical_ratio: float
    n_valid_slices: int
    pca_eigenvalues: Tuple[float, float, float]
    cortical_mode: str = "subperiosteal"

    @property
    def I_anisotropy(self) -> float:
        """Principal bending anisotropy ratio I_max / I_min."""
        return float(self.I_max_mm4 / self.I_min_mm4) if self.I_min_mm4 > 0.0 else float("nan")


def load_bone_mesh(mesh_path: Union[str, Path]) -> trimesh.Trimesh:
    """Load a 3D bone mesh from ``.stl`` or ``.obj`` into a single Trimesh.

    Supports both single-mesh files and multi-geometry ``.obj`` scenes
    (concatenating all triangle meshes in a scene cleanly).
    """
    path = Path(mesh_path)
    if not path.exists():
        raise FileNotFoundError(f"Mesh file not found: {path}")

    suffix = path.suffix.lower()
    if suffix not in {".stl", ".obj"}:
        raise ValueError(
            f"Unsupported mesh format '{suffix}' for {path}; expected '.stl' or '.obj'."
        )

    loaded = trimesh.load(str(path), force="mesh")
    if isinstance(loaded, trimesh.Scene):
        geometries = [
            g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)
        ]
        if not geometries:
            raise ValueError(f"Scene in {path} contains no triangle meshes.")
        mesh = trimesh.util.concatenate(geometries)
    elif isinstance(loaded, trimesh.Trimesh):
        mesh = loaded.copy()
    else:
        raise TypeError(f"Unexpected object loaded from {path}: {type(loaded)}")

    if len(mesh.vertices) == 0 or len(mesh.faces) == 0:
        raise ValueError(f"Loaded mesh from {path} is empty.")

    mesh.process(validate=False)
    return mesh


def compute_surface_pca(
    mesh: trimesh.Trimesh,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute exact surface-area-weighted centroid, eigenvalues, and principal axes.

    Integrating ``x x^T`` analytically over every surface triangle yields a
    strictly deterministic, triangulation-invariant, SO(3)-equivariant PCA basis.

    Returns
    -------
    centroid : (3,) ndarray
        Exact surface-area-weighted centroid.
    eigenvalues : (3,) ndarray
        Principal variances sorted descending (lambda_1 >= lambda_2 >= lambda_3).
    axes : (3, 3) ndarray
        Right-handed orthonormal basis whose rows are PC1, PC2, PC3 unit vectors
        (so ``aligned_pts = (pts - centroid) @ axes.T`` maps PC1 -> X, PC2 -> Y, PC3 -> Z).
    """
    triangles = np.asarray(mesh.triangles, dtype=np.float64)
    if triangles.ndim != 3 or len(triangles) == 0:
        raise ValueError("Mesh has no valid triangles for PCA computation.")

    a = triangles[:, 0, :]
    b = triangles[:, 1, :]
    c = triangles[:, 2, :]

    cross = np.cross(b - a, c - a)
    areas = 0.5 * np.linalg.norm(cross, axis=1)
    total_area = float(np.sum(areas))
    if total_area <= 0.0:
        raise ValueError("Mesh has zero total surface area.")

    tri_centroids = (a + b + c) / 3.0
    centroid = np.sum(areas[:, None] * tri_centroids, axis=0) / total_area

    # Shift triangle vertices relative to surface centroid
    u = a - centroid
    v = b - centroid
    w = c - centroid
    s = u + v + w  # = 3 * (tri_centroid - centroid)

    # Exact integral over each triangle:
    # (1 / area) * int_T x x^T dA = (1/12) * (u u^T + v v^T + w w^T + s s^T)
    cov = (
        np.einsum("i,ij,ik->jk", areas, u, u)
        + np.einsum("i,ij,ik->jk", areas, v, v)
        + np.einsum("i,ij,ik->jk", areas, w, w)
        + np.einsum("i,ij,ik->jk", areas, s, s)
    ) / (12.0 * total_area)

    # Symmetrize to eliminate floating-point asymmetry
    cov = 0.5 * (cov + cov.T)

    eigvals, eigvecs = np.linalg.eigh(cov)
    order = np.argsort(eigvals)[::-1]
    eigvals = np.maximum(eigvals[order], 0.0)
    # Rows of axes are PC1, PC2, PC3
    axes = eigvecs[:, order].T.copy()

    # Enforce right-handed coordinate frame (det == +1)
    if np.linalg.det(axes) < 0.0:
        axes[2] *= -1.0

    # Deterministic sign convention: orient each PC axis so the vertex with
    # largest absolute projection (or positive skew) has a consistent sign.
    verts_centered = np.asarray(mesh.vertices, dtype=np.float64) - centroid
    for idx in range(2):
        proj = verts_centered @ axes[idx]
        skew = float(np.mean(proj ** 3))
        if abs(skew) > 1e-12:
            if skew < 0.0:
                axes[idx] *= -1.0
        else:
            # Tie-breaker for symmetric shapes (e.g. cylinder)
            abs_max = int(np.argmax(np.abs(axes[idx])))
            if axes[idx, abs_max] < 0.0:
                axes[idx] *= -1.0

    # Re-enforce right-handedness after sign adjustments
    axes[2] = np.cross(axes[0], axes[1])
    norm2 = np.linalg.norm(axes[2])
    if norm2 > 0.0:
        axes[2] /= norm2

    return centroid, eigvals, axes


def align_mesh_pca(
    mesh: trimesh.Trimesh,
) -> Tuple[trimesh.Trimesh, np.ndarray, np.ndarray, np.ndarray]:
    """Align a 3D bone mesh so PC1 = X (longitudinal), PC2 = Y, PC3 = Z.

    Returns ``(aligned_mesh, centroid, eigenvalues, axes)``.
    """
    centroid, eigvals, axes = compute_surface_pca(mesh)
    aligned = mesh.copy()
    verts = np.asarray(aligned.vertices, dtype=np.float64)
    aligned.vertices = (verts - centroid) @ axes.T
    return aligned, centroid, eigvals, axes


def _ring_green_moments(
    coords: np.ndarray,
) -> Tuple[float, float, float, float, float, float]:
    """Exact Green's theorem area, first moments, and second moments of a 2D ring.

    Enforces counter-clockwise orientation so returned area is strictly non-negative.
    Returns ``(A, Qx, Qy, Ixx0, Iyy0, Ixy0)`` about the coordinate origin, where:
        A    = int 1 dA
        Qx   = int y dA
        Qy   = int x dA
        Ixx0 = int y^2 dA
        Iyy0 = int x^2 dA
        Ixy0 = int x*y dA
    """
    pts = np.asarray(coords, dtype=np.float64)
    if len(pts) < 3:
        return 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

    # Drop duplicate closing vertex if present, then wrap cleanly via np.roll
    if np.allclose(pts[0], pts[-1], rtol=0.0, atol=1e-12):
        pts = pts[:-1]
    if len(pts) < 3:
        return 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

    x0 = pts[:, 0]
    y0 = pts[:, 1]
    x1 = np.roll(x0, -1)
    y1 = np.roll(y0, -1)

    cross = x0 * y1 - x1 * y0
    signed_area = 0.5 * float(np.sum(cross))

    if abs(signed_area) < 1e-12:
        return 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

    if signed_area < 0.0:
        # Reverse to CCW orientation
        pts = pts[::-1]
        x0 = pts[:, 0]
        y0 = pts[:, 1]
        x1 = np.roll(x0, -1)
        y1 = np.roll(y0, -1)
        cross = x0 * y1 - x1 * y0
        signed_area = 0.5 * float(np.sum(cross))

    Qy = float(np.sum((x0 + x1) * cross)) / 6.0  # int x dA
    Qx = float(np.sum((y0 + y1) * cross)) / 6.0  # int y dA

    Iyy0 = float(np.sum((x0 * x0 + x0 * x1 + x1 * x1) * cross)) / 12.0  # int x^2 dA
    Ixx0 = float(np.sum((y0 * y0 + y0 * y1 + y1 * y1) * cross)) / 12.0  # int y^2 dA
    Ixy0 = (
        float(
            np.sum(
                (x0 * y1 + 2.0 * x0 * y0 + 2.0 * x1 * y1 + x1 * y0) * cross
            )
        )
        / 24.0
    )

    return signed_area, Qx, Qy, Ixx0, Iyy0, Ixy0


def compute_polygons_moments(
    polygons: Sequence[Polygon],
) -> Tuple[float, float, float, float, float, float, float, float, int]:
    """Compute exact area and centroidal principal second moments for 2D polygons with holes.

    Subtracts every interior hole ring via Green's theorem before applying the
    parallel axis theorem to the combined net centroid.

    Returns
    -------
    ``(A_net, A_outer, I_xx, I_yy, I_xy, I_min, I_max, I_eff, n_holes)``
    """
    clean_polys: List[Polygon] = []
    for geom in polygons:
        if geom is None or geom.is_empty:
            continue
        if not geom.is_valid:
            geom = geom.buffer(0)
        if isinstance(geom, Polygon):
            if geom.area > 1e-8:
                clean_polys.append(geom)
        elif isinstance(geom, MultiPolygon):
            for sub in geom.geoms:
                if sub.area > 1e-8:
                    clean_polys.append(sub)

    if not clean_polys:
        raise ValueError("No valid non-empty 2D polygons in cross-section.")

    # Resolve any accidental overlaps while preserving holes cleanly
    if len(clean_polys) > 1:
        merged = unary_union(clean_polys)
        if isinstance(merged, Polygon):
            clean_polys = [merged] if merged.area > 1e-8 else []
        elif isinstance(merged, MultiPolygon):
            clean_polys = [g for g in merged.geoms if g.area > 1e-8]

    if not clean_polys:
        raise ValueError("Merged cross-section geometry is empty.")

    # Shift coordinates near the first polygon's centroid for numerical stability
    ref_pt = np.array(
        [clean_polys[0].centroid.x, clean_polys[0].centroid.y], dtype=np.float64
    )

    A_net = 0.0
    A_outer = 0.0
    Qx_tot = 0.0
    Qy_tot = 0.0
    Ixx0_tot = 0.0
    Iyy0_tot = 0.0
    Ixy0_tot = 0.0
    n_holes = 0

    for poly in clean_polys:
        ext_coords = np.asarray(poly.exterior.coords, dtype=np.float64) - ref_pt
        a_e, qx_e, qy_e, ixx_e, iyy_e, ixy_e = _ring_green_moments(ext_coords)
        A_net += a_e
        A_outer += a_e
        Qx_tot += qx_e
        Qy_tot += qy_e
        Ixx0_tot += ixx_e
        Iyy0_tot += iyy_e
        Ixy0_tot += ixy_e

        for interior in poly.interiors:
            hole_coords = np.asarray(interior.coords, dtype=np.float64) - ref_pt
            a_h, qx_h, qy_h, ixx_h, iyy_h, ixy_h = _ring_green_moments(hole_coords)
            if a_h > 1e-10:
                n_holes += 1
                A_net -= a_h
                Qx_tot -= qx_h
                Qy_tot -= qy_h
                Ixx0_tot -= ixx_h
                Iyy0_tot -= iyy_h
                Ixy0_tot -= ixy_h

    if A_net <= 1e-10 or A_outer <= 1e-10:
        raise ValueError(f"Degenerate cross-section area: A_net={A_net}, A_outer={A_outer}")

    cx = Qy_tot / A_net
    cy = Qx_tot / A_net

    # Parallel Axis Theorem to shift moments to net centroid (cx, cy)
    I_xx = Ixx0_tot - A_net * (cy * cy)
    I_yy = Iyy0_tot - A_net * (cx * cx)
    I_xy = Ixy0_tot - A_net * (cx * cy)

    # Guard against tiny numerical rounding below zero
    I_xx = max(I_xx, 0.0)
    I_yy = max(I_yy, 0.0)

    mean_I = 0.5 * (I_xx + I_yy)
    radius = float(np.hypot(0.5 * (I_xx - I_yy), I_xy))
    I_max = mean_I + radius
    I_min = max(mean_I - radius, 0.0)
    I_eff = 0.5 * (I_min + I_max)

    if I_eff <= 0.0:
        raise ValueError(f"Non-positive effective second moment of area: I_eff={I_eff}")

    return A_net, A_outer, I_xx, I_yy, I_xy, I_min, I_max, I_eff, n_holes


def _extract_section_polygons(
    aligned_mesh: trimesh.Trimesh,
    u_mm: float,
) -> List[Polygon]:
    """Slice PCA-aligned mesh orthogonally to PC1 (X-axis) at ``x = u_mm``."""
    section = aligned_mesh.section(
        plane_origin=np.array([u_mm, 0.0, 0.0], dtype=np.float64),
        plane_normal=np.array([1.0, 0.0, 0.0], dtype=np.float64),
    )
    if section is None:
        return []

    # Rigid proper transform mapping (x, y, z) -> (y, z, x - u_mm) so slice plane is z'=0
    to_2d = np.array(
        [
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [1.0, 0.0, 0.0, -u_mm],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )

    try:
        path_2d, _ = section.to_2D(to_2D=to_2d)
    except TypeError:
        # Fallback for trimesh API variants using to_planar
        path_2d, _ = section.to_planar(to_2D=to_2d)

    polygons = list(path_2d.polygons_full)
    if polygons:
        return [p for p in polygons if p is not None and not p.is_empty and p.area > 1e-8]

    # Fallback: reconstruct nested polygons from closed discrete curves
    loops: List[Polygon] = []
    for curve in path_2d.discrete:
        pts = np.asarray(curve, dtype=np.float64)
        if len(pts) >= 3:
            poly = Polygon(pts)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if isinstance(poly, Polygon) and poly.area > 1e-8:
                loops.append(poly)
            elif isinstance(poly, MultiPolygon):
                loops.extend(g for g in poly.geoms if g.area > 1e-8)

    if not loops:
        return []

    # Nest interior holes inside enclosing exteriors (largest first)
    loops.sort(key=lambda p: p.area, reverse=True)
    result: List[Polygon] = []
    used = [False] * len(loops)
    for i, outer in enumerate(loops):
        if used[i]:
            continue
        holes = []
        for j in range(i + 1, len(loops)):
            if not used[j] and outer.contains(loops[j]):
                holes.append(list(loops[j].exterior.coords))
                used[j] = True
        assembled = Polygon(list(outer.exterior.coords), holes=holes)
        if not assembled.is_valid:
            assembled = assembled.buffer(0)
        if isinstance(assembled, Polygon) and assembled.area > 1e-8:
            result.append(assembled)
        elif isinstance(assembled, MultiPolygon):
            result.extend(g for g in assembled.geoms if g.area > 1e-8)
    return result


def apply_conformal_endosteal_cavity(
    polygons: Sequence[Polygon],
    target_cortical_ratio: float,
) -> List[Polygon]:
    """Subtract a conformal concentric medullary cavity matching empirical CT ``%CA``.

    For surface-only 3D bone meshes lacking an explicit endosteal shell, scales
    each exterior periosteal polygon about its centroid by radial ratio
    ``kappa = sqrt(1 - %CA)`` and subtracts the interior via exact 2D boolean
    difference. If a polygon already contains interior medullary holes (e.g. from
    a dual-surface CT mesh or hollow cortical tube), it is returned unmodified.
    """
    pct_ca = float(target_cortical_ratio)
    if pct_ca >= 0.9999:
        return list(polygons)
    if not (0.05 <= pct_ca < 1.0):
        raise ValueError(
            f"target_cortical_ratio must lie in [0.05, 1.0]; got {pct_ca}"
        )

    kappa = float(np.sqrt(1.0 - pct_ca))
    hollowed: List[Polygon] = []

    for poly in polygons:
        if poly is None or poly.is_empty or poly.area <= 1e-8:
            continue
        if len(poly.interiors) > 0:
            # Dual-surface mesh already contains an explicit medullary hole
            hollowed.append(poly)
            continue

        c = poly.centroid
        medullary = affinity.scale(
            poly, xfact=kappa, yfact=kappa, origin=(c.x, c.y)
        )
        diff = poly.difference(medullary)
        if not diff.is_valid:
            diff = diff.buffer(0)
        if isinstance(diff, Polygon) and diff.area > 1e-8:
            hollowed.append(diff)
        elif isinstance(diff, MultiPolygon):
            hollowed.extend(g for g in diff.geoms if g.area > 1e-8)
        else:
            hollowed.append(poly)

    return hollowed


def slice_cross_section(
    aligned_mesh: trimesh.Trimesh,
    u_fraction: float,
    u_min: float,
    L_mm: float,
    cortical_mode: str = "subperiosteal",
    target_cortical_ratio: Optional[float] = None,
) -> CrossSectionMetrics:
    """Slice an aligned mesh at ``u_fraction`` of ``L_mm`` and compute 2D moments.

    Parameters
    ----------
    cortical_mode:
        ``"subperiosteal"`` evaluates the raw sliced 2D polygon directly (preserving
        any native medullary holes present in dual-surface CT or hollow tube meshes).
        ``"ct_cortical"`` additionally applies conformal empirical CT medullary
        subtraction when ``target_cortical_ratio < 1.0`` on surface-only meshes.
    target_cortical_ratio:
        Empirical human CT midshaft cortical area fraction ``%CA = CA / TA`` in
        ``(0, 1]``, used only when ``cortical_mode == "ct_cortical"``.
    """
    if cortical_mode not in {"subperiosteal", "ct_cortical"}:
        raise ValueError(
            f"Unknown cortical_mode '{cortical_mode}'; expected 'subperiosteal' or 'ct_cortical'."
        )

    u_mm = u_min + u_fraction * L_mm
    polygons = _extract_section_polygons(aligned_mesh, u_mm)

    # Small deterministic perturbation if slice plane lands exactly on a mesh vertex ring
    if not polygons:
        for eps in (1e-4, -1e-4, 3e-4, -3e-4):
            polygons = _extract_section_polygons(aligned_mesh, u_mm + eps * L_mm)
            if polygons:
                u_mm = u_mm + eps * L_mm
                break

    if not polygons:
        raise ValueError(f"Empty cross-section at u_fraction={u_fraction:.4f} (u={u_mm:.3f} mm).")

    if (
        cortical_mode == "ct_cortical"
        and target_cortical_ratio is not None
        and target_cortical_ratio < 0.9999
    ):
        polygons = apply_conformal_endosteal_cavity(polygons, target_cortical_ratio)

    (
        A_net,
        A_outer,
        I_xx,
        I_yy,
        I_xy,
        I_min,
        I_max,
        I_eff,
        n_holes,
    ) = compute_polygons_moments(polygons)

    cortical_ratio = float(np.clip(A_net / A_outer, 0.0, 1.0))

    return CrossSectionMetrics(
        u_fraction=float(u_fraction),
        u_mm=float(u_mm),
        A_mm2=float(A_net),
        A_outer_mm2=float(A_outer),
        I_xx_mm4=float(I_xx),
        I_yy_mm4=float(I_yy),
        I_xy_mm4=float(I_xy),
        I_min_mm4=float(I_min),
        I_max_mm4=float(I_max),
        I_mm4=float(I_eff),
        cortical_ratio=cortical_ratio,
        n_polygons=len(polygons),
        n_holes=n_holes,
    )


def analyze_bone_mesh(
    mesh_or_path: Union[str, Path, trimesh.Trimesh],
    slice_fractions: Iterable[float] = (0.455, 0.470, 0.485, 0.500, 0.515, 0.530, 0.545),
    cortical_mode: str = "subperiosteal",
    target_cortical_ratio: Optional[float] = None,
) -> BoneMorphometrics:
    """Run full PCA alignment and midshaft morphometric analysis on a 3D bone mesh.

    Parameters
    ----------
    mesh_or_path:
        Either an already-loaded ``trimesh.Trimesh`` or a filesystem path to an
        ``.stl`` or ``.obj`` mesh.
    slice_fractions:
        Longitudinal fractional positions along PC1 spanning the midshaft
        (default 7 slices uniformly covering 45.5%–54.5% of anatomical length).
    cortical_mode:
        ``"subperiosteal"`` (raw external contour or native dual-surface mesh)
        or ``"ct_cortical"`` (incorporating empirical CT medullary cavity
        subtraction when ``target_cortical_ratio`` is given for surface-only meshes).
    target_cortical_ratio:
        Empirical CT midshaft ``%CA = CA / TA`` for ``cortical_mode="ct_cortical"``.

    Returns
    -------
    BoneMorphometrics
        Anatomical length ``L_mm``, mean midshaft cross-sectional area ``A_mm2``,
        effective and principal second moments of area ``I_mm4``, ``I_min_mm4``,
        ``I_max_mm4``, radius of gyration ``r_g_mm``, dimensionless ``slenderness``,
        and ``cortical_ratio``.
    """
    mesh = (
        mesh_or_path.copy()
        if isinstance(mesh_or_path, trimesh.Trimesh)
        else load_bone_mesh(mesh_or_path)
    )

    aligned, _centroid, eigvals, _axes = align_mesh_pca(mesh)
    x_coords = np.asarray(aligned.vertices[:, 0], dtype=np.float64)
    u_min = float(np.min(x_coords))
    u_max = float(np.max(x_coords))
    L_mm = float(u_max - u_min)

    if L_mm <= 0.0:
        raise ValueError(f"Degenerate anatomical length L_mm={L_mm}.")

    slices: List[CrossSectionMetrics] = []
    for frac in slice_fractions:
        try:
            s = slice_cross_section(
                aligned,
                float(frac),
                u_min,
                L_mm,
                cortical_mode=cortical_mode,
                target_cortical_ratio=target_cortical_ratio,
            )
            if s.A_mm2 > 0.0 and s.I_mm4 > 0.0:
                slices.append(s)
        except ValueError:
            continue

    if not slices:
        raise RuntimeError(
            "Failed to extract any valid midshaft cross-section across the 45%-55% region."
        )

    A_mm2 = float(np.mean([s.A_mm2 for s in slices]))
    I_min_mm4 = float(np.mean([s.I_min_mm4 for s in slices]))
    I_max_mm4 = float(np.mean([s.I_max_mm4 for s in slices]))
    I_mm4 = float(0.5 * (I_min_mm4 + I_max_mm4))
    cortical_ratio = float(np.mean([s.cortical_ratio for s in slices]))

    if not (A_mm2 > 0.0 and I_mm4 > 0.0 and L_mm > 0.0):
        raise RuntimeError(
            f"Non-positive morphometrics extracted: L={L_mm}, A={A_mm2}, I={I_mm4}"
        )

    r_g_mm = float(np.sqrt(I_mm4 / A_mm2))
    slenderness = float(L_mm / r_g_mm)

    return BoneMorphometrics(
        L_mm=L_mm,
        A_mm2=A_mm2,
        I_mm4=I_mm4,
        I_min_mm4=I_min_mm4,
        I_max_mm4=I_max_mm4,
        r_g_mm=r_g_mm,
        slenderness=slenderness,
        cortical_ratio=cortical_ratio,
        n_valid_slices=len(slices),
        pca_eigenvalues=(float(eigvals[0]), float(eigvals[1]), float(eigvals[2])),
        cortical_mode=cortical_mode,
    )
