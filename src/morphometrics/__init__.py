"""Computational 3D skeletal morphometrics package."""

from .analyzer import (
    BoneMorphometrics,
    CrossSectionMetrics,
    align_mesh_pca,
    analyze_bone_mesh,
    apply_conformal_endosteal_cavity,
    compute_polygons_moments,
    compute_surface_pca,
    load_bone_mesh,
    slice_cross_section,
)
from .database_loader import (
    CANONICAL_BONES,
    CANONICAL_BONE_MAP,
    CanonicalBoneMeta,
    load_vtp_mesh,
)
from .indices import (
    SCHEMA_COLUMNS,
    AxialReference,
    compute_axial_reference,
    compute_biomechanical_indices,
)
from .literature_benchmarks import (
    EMPIRICAL_CT_CORTICAL_PROFILES,
    EmpiricalCorticalProfile,
    LiteratureCTBenchmark,
    build_literature_ct_dataframe,
    get_published_human_ct_benchmarks,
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
    "CANONICAL_BONES",
    "CANONICAL_BONE_MAP",
    "CanonicalBoneMeta",
    "CrossSectionMetrics",
    "EMPIRICAL_CT_CORTICAL_PROFILES",
    "EmpiricalCorticalProfile",
    "LiteratureCTBenchmark",
    "SCHEMA_COLUMNS",
    "align_mesh_pca",
    "analyze_bone_mesh",
    "apply_conformal_endosteal_cavity",
    "build_elliptical_tube_mesh",
    "build_hollow_tube_mesh",
    "build_literature_ct_dataframe",
    "build_solid_cylinder_mesh",
    "compute_axial_reference",
    "compute_biomechanical_indices",
    "compute_polygons_moments",
    "compute_surface_pca",
    "generate_synthetic_skeleton",
    "get_human_bone_catalog",
    "get_published_human_ct_benchmarks",
    "load_bone_mesh",
    "load_vtp_mesh",
    "slice_cross_section",
]
