"""Dimensionless skeletal biomechanical indices (SMI, SSI, HBCSR).

Implements exact dimensional-analysis indices normalized to the axial
reference skeleton:
    - Radius of gyration:       r_g = sqrt(I / A)
    - Slenderness ratio:        lambda = L / r_g = L * sqrt(A / I)
    - Axial reference baseline: L_ref, A_ref, I_ref = mean over is_axial_ref == True
                                lambda_ref = L_ref * sqrt(A_ref / I_ref)
    - Skeletal Mobility Index:  SMI = lambda / lambda_ref
    - Skeletal Stability Index: SSI = 1.0 / SMI  (exact reciprocity: SMI * SSI == 1.0)
    - Human Bone Comparative Structural Ratios:
        HBCSR          = (I / A^2) / (I_ref / A_ref^2)
        HBCSR_axial    = (A / L^2) / (A_ref / L_ref^2)
        HBCSR_flexural = (I / L^4) / (I_ref / L_ref^4)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

SCHEMA_COLUMNS = [
    "bone_id",
    "bone_name",
    "region",
    "is_axial_ref",
    "mesh_file",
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


@dataclass(frozen=True)
class AxialReference:
    """Reference geometric baseline derived from load-bearing axial bones."""

    L_ref: float
    A_ref: float
    I_ref: float
    r_g_ref: float
    lambda_ref: float
    n_ref_bones: int

    def as_dict(self) -> Dict[str, float]:
        return {
            "L_ref": self.L_ref,
            "A_ref": self.A_ref,
            "I_ref": self.I_ref,
            "r_g_ref": self.r_g_ref,
            "lambda_ref": self.lambda_ref,
            "n_ref_bones": self.n_ref_bones,
        }


def compute_axial_reference(df: pd.DataFrame) -> AxialReference:
    """Compute axial reference parameters from rows with is_axial_ref == True."""
    if "is_axial_ref" not in df.columns:
        raise ValueError("Input DataFrame must contain 'is_axial_ref' column.")

    ref_mask = df["is_axial_ref"].astype(bool)
    ref_df = df.loc[ref_mask]
    if ref_df.empty:
        raise ValueError("At least one bone must be marked with is_axial_ref == True.")

    L_ref = float(ref_df["L_mm"].astype(float).mean())
    A_ref = float(ref_df["A_mm2"].astype(float).mean())
    I_ref = float(ref_df["I_mm4"].astype(float).mean())

    if not (L_ref > 0.0 and A_ref > 0.0 and I_ref > 0.0):
        raise ValueError(
            f"Axial reference quantities must be strictly positive: "
            f"L_ref={L_ref}, A_ref={A_ref}, I_ref={I_ref}"
        )

    r_g_ref = float(np.sqrt(I_ref / A_ref))
    lambda_ref = float(L_ref * np.sqrt(A_ref / I_ref))

    return AxialReference(
        L_ref=L_ref,
        A_ref=A_ref,
        I_ref=I_ref,
        r_g_ref=r_g_ref,
        lambda_ref=lambda_ref,
        n_ref_bones=int(len(ref_df)),
    )


def compute_biomechanical_indices(
    df: pd.DataFrame,
    axial_ref: Optional[AxialReference] = None,
) -> Tuple[pd.DataFrame, AxialReference]:
    """Compute r_g, slenderness, SMI, SSI, and HBCSR ratios for a bone table.

    Parameters
    ----------
    df:
        DataFrame with at least ``L_mm``, ``A_mm2``, ``I_mm4``, and ``is_axial_ref``
        (if ``axial_ref`` is not supplied).
    axial_ref:
        Optional pre-computed ``AxialReference`` baseline. If ``None``, computed
        directly from rows where ``is_axial_ref == True``.

    Returns
    -------
    out_df, ref:
        Copy of ``df`` augmented with dimensionless indices, plus the
        ``AxialReference`` used for normalization.
    """
    out = df.copy()

    L = out["L_mm"].to_numpy(dtype=np.float64)
    A = out["A_mm2"].to_numpy(dtype=np.float64)
    I = out["I_mm4"].to_numpy(dtype=np.float64)

    if np.any(~np.isfinite(L)) or np.any(L <= 0.0):
        raise ValueError("All L_mm values must be finite and strictly positive.")
    if np.any(~np.isfinite(A)) or np.any(A <= 0.0):
        raise ValueError("All A_mm2 values must be finite and strictly positive.")
    if np.any(~np.isfinite(I)) or np.any(I <= 0.0):
        raise ValueError("All I_mm4 values must be finite and strictly positive.")

    ref = axial_ref if axial_ref is not None else compute_axial_reference(out)

    r_g = np.sqrt(I / A)
    slenderness = L / r_g  # Equivalently L * sqrt(A / I)

    smi = slenderness / ref.lambda_ref
    ssi = 1.0 / smi

    # Dimensionless shape and robusticity comparative ratios
    ref_shape = ref.I_ref / (ref.A_ref ** 2)
    ref_axial = ref.A_ref / (ref.L_ref ** 2)
    ref_flexural = ref.I_ref / (ref.L_ref ** 4)

    hbcsr = (I / (A ** 2)) / ref_shape
    hbcsr_axial = (A / (L ** 2)) / ref_axial
    hbcsr_flexural = (I / (L ** 4)) / ref_flexural

    out["r_g_mm"] = r_g
    out["slenderness"] = slenderness
    out["SMI"] = smi
    out["SSI"] = ssi
    out["HBCSR"] = hbcsr
    out["HBCSR_axial"] = hbcsr_axial
    out["HBCSR_flexural"] = hbcsr_flexural

    # Verify exact reciprocity invariant
    if not np.allclose(smi * ssi, 1.0, rtol=1e-12, atol=1e-12):
        max_err = float(np.max(np.abs(smi * ssi - 1.0)))
        raise RuntimeError(f"SMI * SSI reciprocity violated: max error = {max_err}")

    # Enforce exact column ordering when all schema columns are present
    if all(col in out.columns for col in SCHEMA_COLUMNS):
        out = out[SCHEMA_COLUMNS]

    return out, ref
