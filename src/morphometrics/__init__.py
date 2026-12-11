"""Computational 3D skeletal morphometrics package."""

from .analyzer import (
    BoneMorphometrics,
    CrossSectionMetrics,
    align_mesh_pca,
    analyze_bone_mesh,
    compute_polygons_moments,
    compute_surface_pca,
    load_bone_mesh,
    slice_cross_section,
)
from .indices import (
    SCHEMA_COLUMNS,
    AxialReference,
    compute_axial_reference,
    compute_biomechanical_indices,
)
from .synthetic_bones import (
    BoneSpec,
    build_elliptical_tube_mesh,
    build_hollow_tube_mesh,
    build_solid_cylinder_mesh,
    generate_synthetic_skeleton,
    get_human_bone_catalog,
)

__all__ = [
    "AxialReference",
    "BoneMorphometrics",
    "BoneSpec",
    "CrossSectionMetrics",
    "SCHEMA_COLUMNS",
    "align_mesh_pca",
    "analyze_bone_mesh",
    "build_elliptical_tube_mesh",
    "build_hollow_tube_mesh",
    "build_solid_cylinder_mesh",
    "compute_axial_reference",
    "compute_biomechanical_indices",
    "compute_polygons_moments",
    "compute_surface_pca",
    "generate_synthetic_skeleton",
    "get_human_bone_catalog",
    "load_bone_mesh",
    "slice_cross_section",
]
