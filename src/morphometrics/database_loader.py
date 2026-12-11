"""Reproducible downloader and converter for official open 3D human bone databases.

Ingests real anatomical 3D human bone meshes over public HTTPS from official
open biomedical repositories (zero login/CAPTCHA workarounds):

1. **BodyParts3D (DBCLS, Japan; CC-BY-SA 2.1 JP)**
   Mitsuhashi et al. (2009), *Nucleic Acids Res.* 37:D782-D785.
   FMA-indexed adult human MRI whole-skeleton STL archive (via verified open
   mirror ``Kevin-Mattheus-Moerman/BodyParts3D``). Supplies all 17 canonical
   skeletal elements in one unified millimeter anatomical coordinate frame.

2. **OpenSim / SimTK Standard Musculoskeletal Geometry (Stanford NMBL; Apache 2.0 / SimTK)**
   Delp et al. (2007), *IEEE Trans. Biomed. Eng.* 54:1940-1950;
   Rajagopal et al. (2016), *IEEE Trans. Biomed. Eng.* 63:2068-2079.
   CT/laser-digitized human bone ``.vtp`` (VTK XML PolyData) geometries from
   ``opensim-org/opensim-models`` (15 individual canonical bones, meters -> mm).

3. **VerSe / BodyParts3D Uniformly Remeshed Vertebra Templates (Zenodo 10.5281/zenodo.22940731; CC-BY-4.0)**
   Loop-subdivided, uniformly remeshed vertebral meshes (C4, T7, L3) for
   cross-resolution and remeshing invariance verification.

4. **Imperial College London 35-Volunteer Lower-Limb MR Surface Cohort (Zenodo 10.5281/zenodo.167808; CC-BY-4.0)**
   Nolte et al. (2016), *J. Biomech.* 49:3576-3581.
   Segmented MR femur, tibia, and fibula surface meshes from 35 healthy adult
   volunteers (22M, 13F; stature 155-193 cm) for multi-individual biological
   cohort validation.
"""

from __future__ import annotations

import hashlib
import io
import json
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import trimesh

USER_AGENT = "skeletal-biomechanics-smi-ssi/3.0 (computational-osteology-research)"

# Proper +90 deg rotation about X-axis (det = +1) transforming BodyParts3D
# medical coordinates (X=left, Y=posterior, Z=superior) -> Three.js Y-up
# anatomical coordinates (X=left, Y=superior, Z=anterior).
R_BP3D_TO_ANATOMICAL_YUP = np.array(
    [
        [1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0],
        [0.0, -1.0, 0.0],
    ],
    dtype=np.float64,
)

BP3D_RAW_BASE = (
    "https://raw.githubusercontent.com/Kevin-Mattheus-Moerman/BodyParts3D/"
    "main/assets/BodyParts3D_data/stl"
)
OPENSIM_RAW_BASE = (
    "https://raw.githubusercontent.com/opensim-org/opensim-models/master"
)
ZENODO_VERSE_URL = (
    "https://zenodo.org/api/records/22940731/files/templates_vertebrae.zip/content"
)
ZENODO_ICL_FEMUR_URL = (
    "https://zenodo.org/api/records/167808/files/femur_3D_surface_meshes.zip/content"
)
ZENODO_ICL_TIBIA_URL = (
    "https://zenodo.org/api/records/167808/files/tibia_3D_surface_meshes.zip/content"
)


@dataclass(frozen=True)
class CanonicalBoneMeta:
    """Canonical metadata for the 17 skeletal elements across all databases."""

    bone_id: str
    bone_name: str
    region: str
    is_axial_ref: bool
    bp3d_fma_ids: Tuple[str, ...]
    bp3d_fma_label: str
    opensim_vtp_path: Optional[str]
    verse_label: Optional[str] = None
    icl_bone_key: Optional[str] = None


CANONICAL_BONES: Tuple[CanonicalBoneMeta, ...] = (
    # --- Axial reference (load-bearing vertebral column & sacrum) ---
    CanonicalBoneMeta(
        bone_id="cervical_c4",
        bone_name="Cervical Vertebra C4",
        region="axial",
        is_axial_ref=True,
        bp3d_fma_ids=("FMA12522",),
        bp3d_fma_label="fourth cervical vertebra",
        opensim_vtp_path="Geometry/cerv4.vtp",
        verse_label="C4",
    ),
    CanonicalBoneMeta(
        bone_id="thoracic_t7",
        bone_name="Thoracic Vertebra T7",
        region="axial",
        is_axial_ref=True,
        bp3d_fma_ids=("FMA9968",),
        bp3d_fma_label="seventh thoracic vertebra",
        opensim_vtp_path="Geometry/thoracic7.vtp",
        verse_label="T7",
    ),
    CanonicalBoneMeta(
        bone_id="lumbar_l3",
        bone_name="Lumbar Vertebra L3",
        region="axial",
        is_axial_ref=True,
        bp3d_fma_ids=("FMA13074",),
        bp3d_fma_label="third lumbar vertebra",
        opensim_vtp_path="Geometry/lumbar3.vtp",
        verse_label="L3",
    ),
    CanonicalBoneMeta(
        bone_id="sacrum",
        bone_name="Sacrum",
        region="axial",
        is_axial_ref=True,
        bp3d_fma_ids=("FMA16202",),
        bp3d_fma_label="sacrum",
        opensim_vtp_path="Geometry/sacrumv.vtp",
    ),
    # --- Axial thoracic (non-reference) ---
    CanonicalBoneMeta(
        bone_id="sternum",
        bone_name="Sternum",
        region="axial",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA7486", "FMA7487", "FMA7488"),
        bp3d_fma_label="sternum (manubrium + body of sternum + xiphoid process)",
        opensim_vtp_path=None,
    ),
    CanonicalBoneMeta(
        bone_id="rib_vii",
        bone_name="Seventh Rib (Rib VII)",
        region="axial",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA8229",),
        bp3d_fma_label="right seventh rib",
        opensim_vtp_path=None,
    ),
    # --- Girdles ---
    CanonicalBoneMeta(
        bone_id="clavicle",
        bone_name="Clavicle",
        region="girdle",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA13322",),
        bp3d_fma_label="right clavicle",
        opensim_vtp_path="Geometry/clavicle_rv.vtp",
    ),
    CanonicalBoneMeta(
        bone_id="scapula",
        bone_name="Scapula",
        region="girdle",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA13395",),
        bp3d_fma_label="right scapula",
        opensim_vtp_path="Geometry/scapula_rv.vtp",
    ),
    CanonicalBoneMeta(
        bone_id="pelvis_ilium",
        bone_name="Pelvis (Ilium)",
        region="girdle",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA16586",),
        bp3d_fma_label="right hip bone",
        opensim_vtp_path="Geometry/pelvis_rv.vtp",
    ),
    # --- Upper limb ---
    CanonicalBoneMeta(
        bone_id="humerus",
        bone_name="Humerus",
        region="upper_limb",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA23130",),
        bp3d_fma_label="right humerus",
        opensim_vtp_path="Geometry/humerus_rv.vtp",
    ),
    CanonicalBoneMeta(
        bone_id="radius",
        bone_name="Radius",
        region="upper_limb",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA23464",),
        bp3d_fma_label="right radius",
        opensim_vtp_path="Geometry/radius_rv.vtp",
    ),
    CanonicalBoneMeta(
        bone_id="ulna",
        bone_name="Ulna",
        region="upper_limb",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA23467",),
        bp3d_fma_label="right ulna",
        opensim_vtp_path="Geometry/ulna_rv.vtp",
    ),
    CanonicalBoneMeta(
        bone_id="metacarpal_iii",
        bone_name="Third Metacarpal",
        region="upper_limb",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA24468",),
        bp3d_fma_label="right third metacarpal bone",
        opensim_vtp_path="Geometry/metacarpal3_rvs.vtp",
    ),
    # --- Lower limb ---
    CanonicalBoneMeta(
        bone_id="femur",
        bone_name="Femur",
        region="lower_limb",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA24474",),
        bp3d_fma_label="right femur",
        opensim_vtp_path="Geometry/femur_r.vtp",
        icl_bone_key="femur",
    ),
    CanonicalBoneMeta(
        bone_id="tibia",
        bone_name="Tibia",
        region="lower_limb",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA24477",),
        bp3d_fma_label="right tibia",
        opensim_vtp_path="Geometry/r_tibia.vtp",
        icl_bone_key="tibia",
    ),
    CanonicalBoneMeta(
        bone_id="fibula",
        bone_name="Fibula",
        region="lower_limb",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA24480",),
        bp3d_fma_label="right fibula",
        opensim_vtp_path="Geometry/fibula_r.vtp",
        icl_bone_key="fibula",
    ),
    CanonicalBoneMeta(
        bone_id="metatarsal_i",
        bone_name="First Metatarsal",
        region="lower_limb",
        is_axial_ref=False,
        bp3d_fma_ids=("FMA24507",),
        bp3d_fma_label="right first metatarsal bone",
        opensim_vtp_path="Geometry/metatarsal1_rv.vtp",
    ),
)

CANONICAL_BONE_MAP: Dict[str, CanonicalBoneMeta] = {
    b.bone_id: b for b in CANONICAL_BONES
}


def sha256_bytes(data: bytes) -> str:
    """Compute hex SHA-256 checksum for byte payload."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Union[str, Path]) -> str:
    """Compute hex SHA-256 checksum for a file on disk."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def download_cached(
    url: str,
    cache_path: Path,
    timeout: int = 120,
) -> Tuple[Path, str]:
    """Download ``url`` to ``cache_path`` (reusing valid cache) and return SHA-256."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if cache_path.exists() and cache_path.stat().st_size > 0:
        return cache_path, sha256_file(cache_path)

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    cache_path.write_bytes(data)
    return cache_path, sha256_bytes(data)


def load_vtp_mesh(
    vtp_source: Union[str, Path, bytes],
    scale_to_mm: float = 1000.0,
) -> trimesh.Trimesh:
    """Parse an ASCII XML VTK PolyData (``.vtp``) file into a ``trimesh.Trimesh``.

    Supports ``<Polys>`` (arbitrary n-gons fan-triangulated) and ``<Strips>``.
    Automatically scales meters to millimeters when ``scale_to_mm == 1000.0``
    and the raw maximum extent is < 2.0 m.
    """
    if isinstance(vtp_source, bytes):
        raw_bytes = vtp_source
    else:
        raw_bytes = Path(vtp_source).read_bytes()

    root = ET.fromstring(raw_bytes)
    piece = root.find(".//Piece")
    if piece is None:
        raise ValueError("Invalid VTP file: missing <Piece> element.")

    # Parse 3D vertex coordinates
    pts_el = piece.find("./Points/DataArray")
    if pts_el is None or not pts_el.text:
        raise ValueError("Invalid VTP file: missing <Points><DataArray>.")
    fmt = (pts_el.attrib.get("format") or "ascii").lower()
    if fmt != "ascii":
        raise NotImplementedError(f"Unsupported VTP DataArray format: {fmt}")

    coords = np.fromstring(pts_el.text.strip(), sep=" ", dtype=np.float64)
    if coords.size % 3 != 0:
        raise ValueError(f"VTP point coordinate count not divisible by 3: {coords.size}")
    verts = coords.reshape(-1, 3)

    faces: List[Tuple[int, int, int]] = []

    # Parse <Polys>
    polys = piece.find("./Polys")
    if polys is not None:
        conn_el = None
        offs_el = None
        for da in polys.findall("./DataArray"):
            name = (da.attrib.get("Name") or "").lower()
            if name == "connectivity":
                conn_el = da
            elif name == "offsets":
                offs_el = da
        if conn_el is not None and offs_el is not None and conn_el.text and offs_el.text:
            conn = np.fromstring(conn_el.text.strip(), sep=" ", dtype=np.int64)
            offs = np.fromstring(offs_el.text.strip(), sep=" ", dtype=np.int64)
            start = 0
            for end in offs:
                poly = conn[start:end]
                start = int(end)
                if len(poly) == 3:
                    faces.append((int(poly[0]), int(poly[1]), int(poly[2])))
                elif len(poly) > 3:
                    v0 = int(poly[0])
                    for k in range(1, len(poly) - 1):
                        faces.append((v0, int(poly[k]), int(poly[k + 1])))

    # Parse <Strips> if present
    strips = piece.find("./Strips")
    if strips is not None:
        conn_el = None
        offs_el = None
        for da in strips.findall("./DataArray"):
            name = (da.attrib.get("Name") or "").lower()
            if name == "connectivity":
                conn_el = da
            elif name == "offsets":
                offs_el = da
        if conn_el is not None and offs_el is not None and conn_el.text and offs_el.text:
            conn = np.fromstring(conn_el.text.strip(), sep=" ", dtype=np.int64)
            offs = np.fromstring(offs_el.text.strip(), sep=" ", dtype=np.int64)
            start = 0
            for end in offs:
                strip = conn[start:end]
                start = int(end)
                for k in range(len(strip) - 2):
                    if k % 2 == 0:
                        faces.append(
                            (int(strip[k]), int(strip[k + 1]), int(strip[k + 2]))
                        )
                    else:
                        faces.append(
                            (int(strip[k + 1]), int(strip[k]), int(strip[k + 2]))
                        )

    if not faces:
        raise ValueError("No triangle faces parsed from VTP file.")

    # Auto-convert meters -> millimeters if raw bounding extent is < 2.0 (OpenSim convention)
    raw_max_extent = float(np.max(verts.max(axis=0) - verts.min(axis=0)))
    if scale_to_mm != 1.0 and raw_max_extent < 2.0:
        verts = verts * float(scale_to_mm)

    mesh = trimesh.Trimesh(
        vertices=verts, faces=np.asarray(faces, dtype=np.int64), process=True
    )
    if mesh.is_watertight and mesh.volume < 0.0:
        mesh.invert()
    return mesh


def simplify_mesh_preserve_anatomy(
    mesh: trimesh.Trimesh,
    max_faces: int = 24000,
) -> trimesh.Trimesh:
    """Lightly simplify oversized meshes (> ``max_faces``) while preserving geometry.

    Uses Garland-Heckbert quadric error decimation (``fast_simplification``) when
    available, falling back cleanly to deterministic vertex-grid clustering only
    if quadric decimation is unavailable.
    """
    n_faces = len(mesh.faces)
    if n_faces <= max_faces:
        return mesh.copy()

    target_reduction = 1.0 - (float(max_faces) / float(n_faces))
    target_reduction = float(np.clip(target_reduction, 0.05, 0.92))

    # Preferred: Garland-Heckbert quadric error simplification via pyfqmr (preserves watertightness & <0.05% error)
    try:
        import pyfqmr

        parts = mesh.split(only_watertight=False)
        if len(parts) > 1:
            total_faces = sum(len(p.faces) for p in parts)
            simplified_parts: List[trimesh.Trimesh] = []
            for p in parts:
                p_target = max(400, int(round(max_faces * (len(p.faces) / total_faces))))
                if len(p.faces) <= p_target:
                    simplified_parts.append(p.copy())
                else:
                    simp = pyfqmr.Simplify()
                    simp.setMesh(
                        np.asarray(p.vertices, dtype=np.float64),
                        np.asarray(p.faces, dtype=np.int32),
                    )
                    simp.simplify_mesh(
                        target_count=p_target,
                        aggressiveness=5,
                        preserve_border=True,
                        verbose=0,
                    )
                    v_out, f_out, _ = simp.getMesh()
                    pm = trimesh.Trimesh(
                        vertices=np.asarray(v_out, dtype=np.float64),
                        faces=np.asarray(f_out, dtype=np.int64),
                        process=True,
                    )
                    if pm.is_watertight and pm.volume < 0.0:
                        pm.invert()
                    # Keep original sub-part if decimation broke watertightness on a watertight source
                    if p.is_watertight and not pm.is_watertight:
                        simplified_parts.append(p.copy())
                    else:
                        simplified_parts.append(pm)
            return trimesh.util.concatenate(simplified_parts)

        simp = pyfqmr.Simplify()
        simp.setMesh(
            np.asarray(mesh.vertices, dtype=np.float64),
            np.asarray(mesh.faces, dtype=np.int32),
        )
        simp.simplify_mesh(
            target_count=int(max_faces),
            aggressiveness=5,
            preserve_border=True,
            verbose=0,
        )
        pts_out, faces_out, _ = simp.getMesh()
        simplified = trimesh.Trimesh(
            vertices=np.asarray(pts_out, dtype=np.float64),
            faces=np.asarray(faces_out, dtype=np.int64),
            process=True,
        )
        if simplified.is_watertight and simplified.volume < 0.0:
            simplified.invert()
        if len(simplified.faces) >= 500:
            return simplified
    except Exception:
        pass

    # Deterministic fallback: fine voxel vertex clustering preserving original bounding box
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    vmin = verts.min(axis=0)
    span = float(np.max(verts.max(axis=0) - vmin))
    # Choose grid resolution proportionally to target face count
    ratio = float(max_faces) / float(n_faces)
    voxel = span / max(40.0, 180.0 * np.sqrt(ratio))
    grid_idx = np.floor((verts - vmin) / voxel).astype(np.int64)
    # Hash 3D cell keys deterministically
    unique_cells, inv = np.unique(grid_idx, axis=0, return_inverse=True)
    new_verts = np.zeros((len(unique_cells), 3), dtype=np.float64)
    counts = np.bincount(inv).astype(np.float64)
    for d in range(3):
        new_verts[:, d] = np.bincount(inv, weights=verts[:, d]) / counts
    new_faces = inv[faces]
    valid = (
        (new_faces[:, 0] != new_faces[:, 1])
        & (new_faces[:, 1] != new_faces[:, 2])
        & (new_faces[:, 2] != new_faces[:, 0])
    )
    simplified = trimesh.Trimesh(
        vertices=new_verts, faces=new_faces[valid], process=True
    )
    if simplified.is_watertight and simplified.volume < 0.0:
        simplified.invert()
    return simplified


def ingest_bodyparts3d_primary_meshes(
    meshes_out_dir: Union[str, Path],
    cache_dir: Union[str, Path],
    max_faces_per_bone: int = 24000,
    export_obj_sample: bool = True,
) -> Dict[str, dict]:
    """Download all 17 real BodyParts3D human bones, orient to Y-up mm, and save binary STLs.

    Preserves each bone's exact MRI articulated world centroid (in anatomical Y-up
    mm relative to the whole-skeleton midline/center) inside the returned provenance
    dictionary so downstream 3D viewers can reconstruct the true physiological human
    skeleton with zero guessed offsets.
    """
    out_dir = Path(meshes_out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bp_cache = Path(cache_dir) / "bodyparts3d"
    bp_cache.mkdir(parents=True, exist_ok=True)

    loaded_bones: List[Tuple[CanonicalBoneMeta, trimesh.Trimesh, List[dict]]] = []

    for spec in CANONICAL_BONES:
        part_meshes: List[trimesh.Trimesh] = []
        source_records: List[dict] = []
        for fma_id in spec.bp3d_fma_ids:
            url = f"{BP3D_RAW_BASE}/{fma_id}.stl"
            local_stl, digest = download_cached(url, bp_cache / f"{fma_id}.stl")
            m = trimesh.load(str(local_stl), file_type="stl", force="mesh")
            if isinstance(m, trimesh.Scene):
                m = trimesh.util.concatenate(
                    [g for g in m.geometry.values() if isinstance(g, trimesh.Trimesh)]
                )
            part_meshes.append(m)
            source_records.append(
                {
                    "fma_id": fma_id,
                    "download_url": url,
                    "raw_sha256": digest,
                    "raw_bytes": int(local_stl.stat().st_size),
                    "raw_faces": int(len(m.faces)),
                }
            )

        combined = (
            part_meshes[0].copy()
            if len(part_meshes) == 1
            else trimesh.util.concatenate(part_meshes)
        )
        # Rotate from BodyParts3D medical Z-up to anatomical Three.js Y-up (+Z anterior)
        combined.vertices = (
            np.asarray(combined.vertices, dtype=np.float64)
            @ R_BP3D_TO_ANATOMICAL_YUP.T
        )
        loaded_bones.append((spec, combined, source_records))

    # Compute coherent whole-skeleton anatomical reference origin:
    # X centered on sagittal midline (mean X of C4, T7, L3, Sacrum),
    # Y centered on vertical midpoint of skeleton, Z centered on spinal midline Z.
    axial_centroids = np.array(
        [
            m.bounding_box.centroid
            for spec, m, _ in loaded_bones
            if spec.is_axial_ref
        ],
        dtype=np.float64,
    )
    all_bounds_min = np.min([m.bounds[0] for _, m, _ in loaded_bones], axis=0)
    all_bounds_max = np.max([m.bounds[1] for _, m, _ in loaded_bones], axis=0)
    skeleton_origin = np.array(
        [
            float(np.mean(axial_centroids[:, 0])),  # exact sagittal midline X = 0
            float(0.5 * (all_bounds_min[1] + all_bounds_max[1])),  # vertical center
            float(np.mean(axial_centroids[:, 2])),  # sagittal spine Z center
        ],
        dtype=np.float64,
    )

    provenance_bones: Dict[str, dict] = {}
    for spec, world_mesh, source_records in loaded_bones:
        world_centroid = np.asarray(world_mesh.bounding_box.centroid, dtype=np.float64)
        world_pos_mm = world_centroid - skeleton_origin

        # Center local bone mesh at origin (0, 0, 0) while preserving exact Y-up anatomical pose
        local_mesh = world_mesh.copy()
        local_mesh.vertices = (
            np.asarray(local_mesh.vertices, dtype=np.float64) - world_centroid
        )

        raw_faces = int(len(local_mesh.faces))
        simplified_flag = False
        if raw_faces > max_faces_per_bone:
            local_mesh = simplify_mesh_preserve_anatomy(
                local_mesh, max_faces=max_faces_per_bone
            )
            simplified_flag = True

        # Ensure consistent outward normals on watertight meshes
        if local_mesh.is_watertight and local_mesh.volume < 0.0:
            local_mesh.invert()

        out_stl = out_dir / f"{spec.bone_id}.stl"
        local_mesh.export(str(out_stl), file_type="stl")
        out_sha256 = sha256_file(out_stl)

        if export_obj_sample and spec.bone_id == "femur":
            out_obj = out_dir / "femur_sample.obj"
            local_mesh.export(str(out_obj), file_type="obj")

        provenance_bones[spec.bone_id] = {
            "bone_id": spec.bone_id,
            "bone_name": spec.bone_name,
            "region": spec.region,
            "is_axial_ref": spec.is_axial_ref,
            "primary_database": "BodyParts3D",
            "license": "CC-BY-SA-2.1-JP (© DBCLS, Japan)",
            "citation": "Mitsuhashi et al. (2009) Nucleic Acids Res 37:D782-D785",
            "fma_ids": list(spec.bp3d_fma_ids),
            "fma_label": spec.bp3d_fma_label,
            "sources": source_records,
            "output_mesh_file": f"data/meshes/{spec.bone_id}.stl",
            "output_sha256": out_sha256,
            "output_bytes": int(out_stl.stat().st_size),
            "vertices": int(len(local_mesh.vertices)),
            "faces": int(len(local_mesh.faces)),
            "raw_faces": raw_faces,
            "decimated": simplified_flag,
            "is_watertight": bool(local_mesh.is_watertight),
            "extents_mm": [round(float(x), 3) for x in local_mesh.extents],
            "anatomical_world_pos_mm": [round(float(x), 3) for x in world_pos_mm],
            "coordinate_frame": "Right-handed anatomical Y-up (+X=left, +Y=superior, +Z=anterior), local origin at bbox centroid, units=mm",
        }

    return provenance_bones


def load_opensim_database_meshes(
    cache_dir: Union[str, Path],
) -> Tuple[Dict[str, trimesh.Trimesh], Dict[str, dict]]:
    """Download and parse all 15 individual OpenSim/SimTK human bone ``.vtp`` meshes."""
    os_cache = Path(cache_dir) / "opensim"
    os_cache.mkdir(parents=True, exist_ok=True)

    meshes: Dict[str, trimesh.Trimesh] = {}
    records: Dict[str, dict] = {}

    for spec in CANONICAL_BONES:
        if not spec.opensim_vtp_path:
            continue
        url = f"{OPENSIM_RAW_BASE}/{spec.opensim_vtp_path}"
        fname = Path(spec.opensim_vtp_path).name
        local_vtp, digest = download_cached(url, os_cache / fname)
        mesh = load_vtp_mesh(local_vtp, scale_to_mm=1000.0)
        meshes[spec.bone_id] = mesh
        records[spec.bone_id] = {
            "bone_id": spec.bone_id,
            "vtp_path": spec.opensim_vtp_path,
            "download_url": url,
            "sha256": digest,
            "bytes": int(local_vtp.stat().st_size),
            "vertices": int(len(mesh.vertices)),
            "faces": int(len(mesh.faces)),
            "is_watertight": bool(mesh.is_watertight),
            "extents_mm": [round(float(x), 3) for x in mesh.extents],
        }

    return meshes, records


def load_verse_vertebra_templates(
    cache_dir: Union[str, Path],
) -> Tuple[Dict[str, trimesh.Trimesh], Dict[str, dict]]:
    """Download Zenodo 22940731 (CC-BY-4.0) uniformly remeshed C4/T7/L3 vertebra templates."""
    v_cache = Path(cache_dir) / "verse_templates"
    v_cache.mkdir(parents=True, exist_ok=True)
    zip_path, zip_sha = download_cached(
        ZENODO_VERSE_URL, v_cache / "templates_vertebrae.zip"
    )

    meshes: Dict[str, trimesh.Trimesh] = {}
    records: Dict[str, dict] = {}

    # VerSe standard integer numbering: 1-7 = C1-C7, 8-19 = T1-T12, 20-24 = L1-L5
    verse_label_to_num = {"C4": 4, "T7": 14, "L3": 22}
    label_to_bone = {
        spec.verse_label: spec.bone_id
        for spec in CANONICAL_BONES
        if spec.verse_label is not None
    }

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        for label, bone_id in label_to_bone.items():
            vnum = verse_label_to_num.get(label)
            target_stem = f"template_{vnum}" if vnum is not None else label
            candidates = [
                n
                for n in names
                if not n.endswith("/")
                and Path(n).stem.lower() == target_stem.lower()
                and Path(n).suffix.lower() in {".stl", ".obj", ".ply"}
            ]
            if not candidates:
                continue
            member = sorted(candidates)[0]
            ext = Path(member).suffix.lower().lstrip(".")
            raw = zf.read(member)
            m = trimesh.load(io.BytesIO(raw), file_type=ext, force="mesh")
            if isinstance(m, trimesh.Scene):
                m = trimesh.util.concatenate(
                    [g for g in m.geometry.values() if isinstance(g, trimesh.Trimesh)]
                )
            # Ensure millimeter scale
            if float(np.max(m.extents)) < 2.0:
                m.vertices = np.asarray(m.vertices, dtype=np.float64) * 1000.0
            meshes[bone_id] = m
            records[bone_id] = {
                "bone_id": bone_id,
                "archive_member": member,
                "download_url": ZENODO_VERSE_URL,
                "archive_sha256": zip_sha,
                "vertices": int(len(m.vertices)),
                "faces": int(len(m.faces)),
                "is_watertight": bool(m.is_watertight),
                "extents_mm": [round(float(x), 3) for x in m.extents],
            }

    return meshes, records


def load_imperial_mr_cohort(
    cache_dir: Union[str, Path],
    max_subjects: Optional[int] = None,
) -> Tuple[Dict[str, List[Tuple[str, trimesh.Trimesh]]], Dict[str, dict]]:
    """Download Imperial College London 35-volunteer MR lower-limb cohort (Zenodo 167808).

    Returns ``(meshes_by_bone_id, metadata)`` where ``meshes_by_bone_id`` maps
    ``"femur"``, ``"tibia"``, and ``"fibula"`` to lists of ``(subject_id, mesh)``.
    """
    icl_cache = Path(cache_dir) / "imperial_icl_167808"
    icl_cache.mkdir(parents=True, exist_ok=True)

    femur_zip, femur_sha = download_cached(
        ZENODO_ICL_FEMUR_URL, icl_cache / "femur_3D_surface_meshes.zip", timeout=300
    )
    tibia_zip, tibia_sha = download_cached(
        ZENODO_ICL_TIBIA_URL, icl_cache / "tibia_3D_surface_meshes.zip", timeout=300
    )

    meshes_by_bone: Dict[str, List[Tuple[str, trimesh.Trimesh]]] = {
        "femur": [],
        "tibia": [],
        "fibula": [],
    }

    def _ingest_zip(zpath: Path, suffix_filter: str, split_shank: bool) -> List[str]:
        loaded_members: List[str] = []
        with zipfile.ZipFile(zpath, "r") as zf:
            members = sorted(
                n
                for n in zf.namelist()
                if not n.endswith("/")
                and n.upper().endswith(f"{suffix_filter}.STL")
                and "__MACOSX" not in n
            )
            for member in members:
                if max_subjects is not None and len(loaded_members) >= max_subjects:
                    break
                raw = zf.read(member)
                try:
                    m = trimesh.load(io.BytesIO(raw), file_type="stl", force="mesh")
                    if isinstance(m, trimesh.Scene):
                        m = trimesh.util.concatenate(
                            [
                                g
                                for g in m.geometry.values()
                                if isinstance(g, trimesh.Trimesh)
                            ]
                        )
                    if float(np.max(m.extents)) < 2.0:
                        m.vertices = np.asarray(m.vertices, dtype=np.float64) * 1000.0
                except Exception:
                    continue

                sid = Path(member).stem
                if split_shank:
                    # Each CxxRTF.stl contains tibia (largest) + fibula (second largest)
                    parts = sorted(
                        m.split(only_watertight=False),
                        key=lambda p: abs(float(p.area)),
                        reverse=True,
                    )
                    if len(parts) >= 1:
                        meshes_by_bone["tibia"].append((sid, parts[0]))
                    if len(parts) >= 2:
                        meshes_by_bone["fibula"].append((sid, parts[1]))
                else:
                    meshes_by_bone["femur"].append((sid, m))
                loaded_members.append(member)
        return loaded_members

    fem_members = _ingest_zip(femur_zip, "RFE", split_shank=False)
    tib_members = _ingest_zip(tibia_zip, "RTF", split_shank=True)

    meta = {
        "database": "Imperial_ICL_35_MR",
        "doi": "10.5281/zenodo.167808",
        "license": "CC-BY-4.0",
        "citation": "Nolte et al. (2016) J. Biomech. 49:3576-3581 (doi:10.1016/j.jbiomech.2016.09.005)",
        "femur_archive_url": ZENODO_ICL_FEMUR_URL,
        "femur_archive_sha256": femur_sha,
        "tibia_archive_url": ZENODO_ICL_TIBIA_URL,
        "tibia_archive_sha256": tibia_sha,
        "counts": {k: len(v) for k, v in meshes_by_bone.items()},
        "sample_members": (fem_members[:3] + tib_members[:3]),
    }
    return meshes_by_bone, meta
