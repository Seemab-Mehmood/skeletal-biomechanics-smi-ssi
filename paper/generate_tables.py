#!/usr/bin/env python3
"""Auto-generate publication-grade LaTeX booktabs tables, macros, and vector TikZ figures
from the shared morphometrics dataset (`data/skeletal_metrics.csv`).

Uses only the Python standard library so it runs reliably across any Python 3.9+ environment
without external package requirements.

Outputs written to `--out-dir` (default: `paper/tables/`):
  - skeletal_metrics_table.tex   : Complete per-bone morphometrics & dimensionless indices
  - regional_summary_table.tex   : Regional summary statistics (mean +/- SD)
  - comparative_ratios_table.tex : Comparative structural ratios (HBCSR family & trade-offs)
  - metrics_macros.tex           : Synchronized LaTeX macros for inline numbers in main.tex
  - fig_tradeoff.tex             : Vector TikZ figure of SMI-SSI reciprocity & HBCSR morphospace
  - fig_bone_ranking.tex         : Vector TikZ horizontal ranking of SMI across all bones
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple


REQUIRED_COLUMNS = (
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
)

REGION_ORDER = ("axial", "girdle", "upper_limb", "lower_limb")

REGION_LABELS = {
    "axial": "Axial",
    "girdle": "Girdle",
    "upper_limb": "Upper Limb",
    "lower_limb": "Lower Limb",
}

REGION_COLORS = {
    "axial": "regAxial",
    "girdle": "regGirdle",
    "upper_limb": "regUpper",
    "lower_limb": "regLower",
}


def latex_escape(text: str) -> str:
    """Escape LaTeX special characters in arbitrary string fields."""
    replacements = [
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ]
    out = str(text)
    for src, dst in replacements:
        out = out.replace(src, dst)
    return out


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in {"true", "1", "yes", "y", "t"}:
        return True
    if s in {"false", "0", "no", "n", "f", ""}:
        return False
    raise ValueError(f"Unrecognized boolean value: {value!r}")


def format_region(region: str) -> str:
    key = region.strip().lower()
    if key in REGION_LABELS:
        return REGION_LABELS[key]
    return latex_escape(region.replace("_", " ").title())


def fmt_num(val: float, decimals: int = 2) -> str:
    if not math.isfinite(val):
        return r"\text{NaN}"
    return f"{val:,.{decimals}f}"


def fmt_compact(val: float, decimals: int = 3) -> str:
    """Format positive/general ratios adaptively so tiny or huge values stay readable."""
    if not math.isfinite(val):
        return r"\text{NaN}"
    if val == 0.0:
        return f"0.{'0' * decimals}"
    abs_v = abs(val)
    if abs_v < 0.01 or abs_v >= 10000.0:
        exp = int(math.floor(math.log10(abs_v)))
        mant = val / (10.0 ** exp)
        return rf"\ensuremath{{{mant:.2f} \times 10^{{{exp}}}}}"
    if abs_v >= 100.0:
        return f"{val:,.1f}"
    if abs_v >= 10.0:
        return f"{val:.2f}"
    return f"{val:.{decimals}f}"


def fmt_sci(val: float, decimals: int = 2) -> str:
    """Format very small diagnostic residuals in clean LaTeX scientific notation."""
    if not math.isfinite(val):
        return r"\text{NaN}"
    if val == 0.0:
        return r"\ensuremath{0}"
    exp = int(math.floor(math.log10(abs(val))))
    mant = val / (10.0 ** exp)
    return rf"\ensuremath{{{mant:.{decimals}f} \times 10^{{{exp}}}}}"


def fmt_mean_sd(values: Sequence[float], decimals: int = 2, adaptive: bool = False) -> str:
    if not values:
        return "--"
    mean_v = statistics.mean(values)
    sd_v = statistics.stdev(values) if len(values) > 1 else 0.0
    if adaptive and (abs(mean_v) < 0.01 or abs(mean_v) >= 1000.0):
        return f"{fmt_compact(mean_v, decimals)} ($\\pm$ {fmt_compact(sd_v, decimals)})"
    if len(values) == 1:
        return rf"${mean_v:.{decimals}f}$"
    return rf"${mean_v:.{decimals}f} \pm {sd_v:.{decimals}f}$"


def load_metrics(csv_path: Path) -> List[Dict[str, Any]]:
    if not csv_path.exists():
        raise FileNotFoundError(f"Metrics CSV not found: {csv_path}")

    rows: List[Dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError(f"CSV file is empty or missing header: {csv_path}")
        missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"CSV missing required columns: {missing}")

        float_cols = (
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
        )
        for idx, raw in enumerate(reader, start=2):
            rec: Dict[str, Any] = {
                "bone_id": raw["bone_id"].strip(),
                "bone_name": raw["bone_name"].strip(),
                "region": raw["region"].strip().lower(),
                "is_axial_ref": parse_bool(raw["is_axial_ref"]),
                "mesh_file": raw["mesh_file"].strip(),
            }
            for col in float_cols:
                val = float(raw[col])
                if not math.isfinite(val):
                    raise ValueError(f"Non-finite value in {col} on row {idx}: {raw[col]}")
                rec[col] = val
            rows.append(rec)

    if not rows:
        raise ValueError(f"CSV contains zero data rows: {csv_path}")
    return rows


def ordered_regions(rows: Sequence[Dict[str, Any]]) -> List[str]:
    present = {r["region"] for r in rows}
    ordered = [reg for reg in REGION_ORDER if reg in present]
    extras = sorted(present - set(ordered))
    return ordered + extras


def sort_rows_anatomically(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    reg_rank = {reg: i for i, reg in enumerate(ordered_regions(rows))}
    return sorted(
        rows,
        key=lambda r: (
            reg_rank.get(r["region"], 99),
            0 if r["is_axial_ref"] else 1,
            r["SMI"],
            r["bone_name"].lower(),
        ),
    )


def generate_skeletal_metrics_table(rows: Sequence[Dict[str, Any]]) -> str:
    sorted_rows = sort_rows_anatomically(rows)
    lines = [
        "% Auto-generated by paper/generate_tables.py -- DO NOT EDIT MANUALLY",
        r"\begin{table}[tbp]",
        r"\centering",
        r"\caption{Complete morphometric properties and dimensionless structural indices across the evaluated human skeletal elements. Axial reference elements defining the normalization baseline $(\lambda_{\mathrm{ref}}, L_{\mathrm{ref}}, A_{\mathrm{ref}}, I_{\mathrm{ref}})$ are marked with $\dagger$. Exact reciprocity $\mathrm{SMI}\cdot\mathrm{SSI} = 1$ is verified per element.}",
        r"\label{tab:skeletal_metrics}",
        r"\small",
        r"\setlength{\tabcolsep}{4.5pt}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{llrrrrrrrr}",
        r"\toprule",
        r"Bone & Region & $L$ (mm) & $A$ ($\mathrm{mm}^2$) & $I$ ($\mathrm{mm}^4$) & $r_g$ (mm) & $\mathrm{SMI}$ & $\mathrm{SSI}$ & $\mathrm{SMI}\cdot\mathrm{SSI}$ & $\mathrm{HBCSR}$ \\",
        r"\midrule",
    ]

    prev_region = None
    for rec in sorted_rows:
        if prev_region is not None and rec["region"] != prev_region:
            lines.append(r"\addlinespace[3pt]")
        prev_region = rec["region"]

        name_tex = latex_escape(rec["bone_name"])
        if rec["is_axial_ref"]:
            name_tex += r"$^\dagger$"
        reg_tex = format_region(rec["region"])
        prod = rec["SMI"] * rec["SSI"]

        lines.append(
            f"{name_tex} & {reg_tex} & "
            f"{fmt_num(rec['L_mm'], 1)} & "
            f"{fmt_num(rec['A_mm2'], 1)} & "
            f"{fmt_compact(rec['I_mm4'], 1)} & "
            f"{fmt_num(rec['r_g_mm'], 2)} & "
            f"{rec['SMI']:.3f} & "
            f"{rec['SSI']:.3f} & "
            f"{prod:.6f} & "
            f"{fmt_compact(rec['HBCSR'], 3)} \\\\"
        )

    lines.extend([
        r"\bottomrule",
        r"\end{tabular}%",
        r"}",
        r"\vspace{2pt}",
        r"\begin{minipage}{\textwidth}",
        r"\footnotesize\textit{Note:} $L$ = principal anatomical length along PC1; $A$ = mean midshaft cross-sectional area; $I = \frac{1}{2}(I_{\min} + I_{\max})$ = effective bending second moment of area; $r_g = \sqrt{I/A}$ = radius of gyration; $\mathrm{SMI} = \lambda/\lambda_{\mathrm{ref}}$; $\mathrm{SSI} = \lambda_{\mathrm{ref}}/\lambda$; $\mathrm{HBCSR} = (I/A^2)/(I_{\mathrm{ref}}/A_{\mathrm{ref}}^2)$. Elements denoted by $\dagger$ form the load-bearing axial reference set (\texttt{is\_axial\_ref = True}).",
        r"\end{minipage}",
        r"\end{table}",
        "",
    ])
    return "\n".join(lines)


def generate_regional_summary_table(rows: Sequence[Dict[str, Any]]) -> str:
    regions = ordered_regions(rows)
    axial_ref_rows = [r for r in rows if r["is_axial_ref"]]

    groups: List[Tuple[str, List[Dict[str, Any]], bool]] = []
    for reg in regions:
        reg_rows = [r for r in rows if r["region"] == reg]
        groups.append((format_region(reg), reg_rows, False))
        if reg == "axial" and axial_ref_rows and len(axial_ref_rows) < len(reg_rows):
            groups.append((r"\quad \textit{Axial Reference Subset}$^\dagger$", axial_ref_rows, False))

    groups.append((r"\textbf{Full Skeleton (All Elements)}", list(rows), True))

    lines = [
        "% Auto-generated by paper/generate_tables.py -- DO NOT EDIT MANUALLY",
        r"\begin{table}[tbp]",
        r"\centering",
        r"\caption{Regional summary statistics (mean $\pm$ SD) of Skeletal Mobility Index ($\mathrm{SMI}$), Skeletal Stability Index ($\mathrm{SSI}$), Human Bone Comparative Structural Ratio ($\mathrm{HBCSR}$), dimensionless slenderness ($\lambda$), and mean regional mobility--stability ratio ($\overline{\mathrm{SMI}}/\overline{\mathrm{SSI}}$).}",
        r"\label{tab:regional_summary}",
        r"\small",
        r"\setlength{\tabcolsep}{4.5pt}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lcccccc}",
        r"\toprule",
        r"Anatomical Region & $n$ & $\mathrm{SMI}$ & $\mathrm{SSI}$ & $\mathrm{HBCSR}$ & $\lambda = L/r_g$ & $\overline{\mathrm{SMI}}/\overline{\mathrm{SSI}}$ \\",
        r"\midrule",
    ]

    for label, subset, is_total in groups:
        if is_total:
            lines.append(r"\midrule")
        smis = [r["SMI"] for r in subset]
        ssis = [r["SSI"] for r in subset]
        hbcsrs = [r["HBCSR"] for r in subset]
        lams = [r["slenderness"] for r in subset]
        ratio = statistics.mean(smis) / statistics.mean(ssis)
        lines.append(
            f"{label} & {len(subset)} & "
            f"{fmt_mean_sd(smis, 2)} & "
            f"{fmt_mean_sd(ssis, 2)} & "
            f"{fmt_mean_sd(hbcsrs, 2)} & "
            f"{fmt_mean_sd(lams, 1)} & "
            f"{fmt_compact(ratio, 2)} \\\\"
        )

    lines.extend([
        r"\bottomrule",
        r"\end{tabular}%",
        r"}",
        r"\end{table}",
        "",
    ])
    return "\n".join(lines)


def generate_comparative_ratios_table(rows: Sequence[Dict[str, Any]]) -> str:
    sorted_rows = sort_rows_anatomically(rows)

    axial_ref_rows = [r for r in rows if r["is_axial_ref"]]
    axial_all = [r for r in rows if r["region"] == "axial"]
    girdle_rows = [r for r in rows if r["region"] == "girdle"]
    upper_rows = [r for r in rows if r["region"] == "upper_limb"]
    lower_rows = [r for r in rows if r["region"] == "lower_limb"]
    appendicular_rows = [r for r in rows if r["region"] in {"upper_limb", "lower_limb"}]

    base_rows = axial_ref_rows if axial_ref_rows else axial_all
    base_smi = statistics.mean(r["SMI"] for r in base_rows)
    base_ssi = statistics.mean(r["SSI"] for r in base_rows)
    base_hbcsr = statistics.mean(r["HBCSR"] for r in base_rows)

    lines = [
        "% Auto-generated by paper/generate_tables.py -- DO NOT EDIT MANUALLY",
        r"\begin{table}[tbp]",
        r"\centering",
        r"\caption{Comparative dimensionless structural ratios across the human skeleton: cross-sectional shape efficiency ($\mathrm{HBCSR}$), normalized axial robusticity ($\mathrm{HBCSR}_{\mathrm{axial}}$), normalized flexural robusticity ($\mathrm{HBCSR}_{\mathrm{flexural}}$), cortical area fraction ($f_c = A_{\mathrm{cort}}/A_{\mathrm{ext}} = 1 - \kappa^2$), and mobility--stability trade-off ratio ($\mathrm{SMI}/\mathrm{SSI} = \mathrm{SMI}^2$). Bottom panel reports regional comparative ratios normalized to the load-bearing axial reference subset.}",
        r"\label{tab:comparative_ratios}",
        r"\small",
        r"\setlength{\tabcolsep}{5pt}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{llcccccc}",
        r"\toprule",
        r"Bone & Region & $\lambda$ & $\mathrm{HBCSR}$ & $\mathrm{HBCSR}_{\mathrm{axial}}$ & $\mathrm{HBCSR}_{\mathrm{flexural}}$ & Cortical Ratio & $\mathrm{SMI}/\mathrm{SSI}$ \\",
        r"\midrule",
    ]

    prev_region = None
    for rec in sorted_rows:
        if prev_region is not None and rec["region"] != prev_region:
            lines.append(r"\addlinespace[3pt]")
        prev_region = rec["region"]

        name_tex = latex_escape(rec["bone_name"])
        if rec["is_axial_ref"]:
            name_tex += r"$^\dagger$"
        reg_tex = format_region(rec["region"])
        tradeoff = rec["SMI"] / rec["SSI"]

        lines.append(
            f"{name_tex} & {reg_tex} & "
            f"{rec['slenderness']:.2f} & "
            f"{fmt_compact(rec['HBCSR'], 3)} & "
            f"{fmt_compact(rec['HBCSR_axial'], 3)} & "
            f"{fmt_compact(rec['HBCSR_flexural'], 3)} & "
            f"{rec['cortical_ratio']:.2f} & "
            f"{fmt_compact(tradeoff, 2)} \\\\"
        )

    lines.extend([
        r"\midrule",
        r"\multicolumn{8}{l}{\textbf{Regional Mobility--Stability Trade-Off Ratios (Relative to Axial Reference Subset)}} \\",
        r"\midrule",
        r"\multicolumn{2}{l}{Regional Comparison} & $\overline{\mathrm{SMI}}/\overline{\mathrm{SMI}}_{\mathrm{ref}}$ & $\overline{\mathrm{SSI}}/\overline{\mathrm{SSI}}_{\mathrm{ref}}$ & $\overline{\mathrm{HBCSR}}/\overline{\mathrm{HBCSR}}_{\mathrm{ref}}$ & $\overline{\mathrm{HBCSR}}_{\mathrm{axial}}$ & $\overline{\mathrm{HBCSR}}_{\mathrm{flexural}}$ & $\overline{\mathrm{SMI}}/\overline{\mathrm{SSI}}$ \\",
        r"\midrule",
    ])

    comparisons = [
        ("Girdle vs. Axial Ref.", girdle_rows),
        ("Upper Limb vs. Axial Ref.", upper_rows),
        ("Lower Limb vs. Axial Ref.", lower_rows),
        ("All Appendicular Limbs vs. Axial Ref.", appendicular_rows),
    ]
    for label, grp in comparisons:
        if not grp:
            continue
        m_smi = statistics.mean(r["SMI"] for r in grp)
        m_ssi = statistics.mean(r["SSI"] for r in grp)
        m_hb = statistics.mean(r["HBCSR"] for r in grp)
        m_ax = statistics.mean(r["HBCSR_axial"] for r in grp)
        m_fl = statistics.mean(r["HBCSR_flexural"] for r in grp)
        lines.append(
            rf"\multicolumn{{2}}{{l}}{{{label}}} & "
            f"{m_smi / base_smi:.2f}$\\times$ & "
            f"{m_ssi / base_ssi:.2f}$\\times$ & "
            f"{m_hb / base_hbcsr:.2f}$\\times$ & "
            f"{fmt_compact(m_ax, 3)} & "
            f"{fmt_compact(m_fl, 3)} & "
            f"{fmt_compact(m_smi / m_ssi, 2)} \\\\"
        )

    lines.extend([
        r"\bottomrule",
        r"\end{tabular}%",
        r"}",
        r"\end{table}",
        "",
    ])
    return "\n".join(lines)


def generate_macros(rows: Sequence[Dict[str, Any]]) -> str:
    axial_ref = [r for r in rows if r["is_axial_ref"]]
    if not axial_ref:
        axial_ref = [r for r in rows if r["region"] == "axial"] or list(rows)

    axial_all = [r for r in rows if r["region"] == "axial"]
    girdle = [r for r in rows if r["region"] == "girdle"]
    upper = [r for r in rows if r["region"] == "upper_limb"]
    lower = [r for r in rows if r["region"] == "lower_limb"]
    appendicular = upper + lower

    l_ref = statistics.mean(r["L_mm"] for r in axial_ref)
    a_ref = statistics.mean(r["A_mm2"] for r in axial_ref)
    i_ref = statistics.mean(r["I_mm4"] for r in axial_ref)
    rg_ref = math.sqrt(i_ref / a_ref)
    lam_ref = l_ref * math.sqrt(a_ref / i_ref)

    max_smi = max(rows, key=lambda r: r["SMI"])
    min_smi = min(rows, key=lambda r: r["SMI"])
    max_ssi = max(rows, key=lambda r: r["SSI"])
    min_ssi = min(rows, key=lambda r: r["SSI"])
    max_hbcsr = max(rows, key=lambda r: r["HBCSR"])
    min_hbcsr = min(rows, key=lambda r: r["HBCSR"])
    longest = max(rows, key=lambda r: r["L_mm"])
    shortest = min(rows, key=lambda r: r["L_mm"])

    max_recip_err = max(abs(r["SMI"] * r["SSI"] - 1.0) for r in rows)
    max_closure_err = max(
        abs(r["SSI"] - math.sqrt(r["HBCSR"] * r["HBCSR_axial"])) for r in rows
    )
    max_flex_err = max(
        abs(r["HBCSR_flexural"] - (r["HBCSR_axial"] ** 2) * r["HBCSR"])
        / max(abs(r["HBCSR_flexural"]), 1e-15)
        for r in rows
    )

    def safe_mean(sub: Sequence[Dict[str, Any]], key: str) -> float:
        return statistics.mean(r[key] for r in sub) if sub else 0.0

    def safe_sd(sub: Sequence[Dict[str, Any]], key: str) -> float:
        return statistics.stdev(r[key] for r in sub) if len(sub) > 1 else 0.0

    ref_mean_smi = safe_mean(axial_ref, "SMI")
    app_mean_smi = safe_mean(appendicular, "SMI") if appendicular else safe_mean(rows, "SMI")
    up_mean_smi = safe_mean(upper, "SMI") if upper else safe_mean(rows, "SMI")
    lo_mean_smi = safe_mean(lower, "SMI") if lower else safe_mean(rows, "SMI")

    macros = OrderedDict([
        ("NumBones", str(len(rows))),
        ("NumAxialRef", str(len(axial_ref))),
        ("NumAxial", str(len(axial_all))),
        ("NumGirdle", str(len(girdle))),
        ("NumUpperLimb", str(len(upper))),
        ("NumLowerLimb", str(len(lower))),
        ("NumAppendicular", str(len(appendicular))),
        ("RefL", f"{l_ref:.1f}"),
        ("RefA", f"{a_ref:.1f}"),
        ("RefI", fmt_compact(i_ref, 1)),
        ("RefRg", f"{rg_ref:.2f}"),
        ("RefLambda", f"{lam_ref:.2f}"),
        ("MaxSMIBone", latex_escape(max_smi["bone_name"])),
        ("MaxSMIVal", f"{max_smi['SMI']:.2f}"),
        ("MaxSMILambda", f"{max_smi['slenderness']:.1f}"),
        ("MinSMIBone", latex_escape(min_smi["bone_name"])),
        ("MinSMIVal", f"{min_smi['SMI']:.2f}"),
        ("MaxSSIBone", latex_escape(max_ssi["bone_name"])),
        ("MaxSSIVal", f"{max_ssi['SSI']:.2f}"),
        ("MinSSIBone", latex_escape(min_ssi["bone_name"])),
        ("MinSSIVal", f"{min_ssi['SSI']:.2f}"),
        ("MaxHBCSRBone", latex_escape(max_hbcsr["bone_name"])),
        ("MaxHBCSRVal", f"{max_hbcsr['HBCSR']:.2f}"),
        ("MinHBCSRBone", latex_escape(min_hbcsr["bone_name"])),
        ("MinHBCSRVal", f"{min_hbcsr['HBCSR']:.2f}"),
        ("LongestBone", latex_escape(longest["bone_name"])),
        ("LongestL", f"{longest['L_mm']:.1f}"),
        ("ShortestBone", latex_escape(shortest["bone_name"])),
        ("ShortestL", f"{shortest['L_mm']:.1f}"),
        ("MeanAxialSMI", f"{safe_mean(axial_all, 'SMI'):.2f}"),
        ("SDAxialSMI", f"{safe_sd(axial_all, 'SMI'):.2f}"),
        ("MeanAxialRefSMI", f"{ref_mean_smi:.2f}"),
        ("SDAxialRefSMI", f"{safe_sd(axial_ref, 'SMI'):.2f}"),
        ("MeanGirdleSMI", f"{safe_mean(girdle, 'SMI'):.2f}"),
        ("SDGirdleSMI", f"{safe_sd(girdle, 'SMI'):.2f}"),
        ("MeanUpperSMI", f"{up_mean_smi:.2f}"),
        ("SDUpperSMI", f"{safe_sd(upper, 'SMI'):.2f}"),
        ("MeanLowerSMI", f"{lo_mean_smi:.2f}"),
        ("SDLowerSMI", f"{safe_sd(lower, 'SMI'):.2f}"),
        ("MeanAllSMI", f"{safe_mean(rows, 'SMI'):.2f}"),
        ("SDAllSMI", f"{safe_sd(rows, 'SMI'):.2f}"),
        ("MeanAxialSSI", f"{safe_mean(axial_all, 'SSI'):.2f}"),
        ("MeanAxialRefSSI", f"{safe_mean(axial_ref, 'SSI'):.2f}"),
        ("MeanGirdleSSI", f"{safe_mean(girdle, 'SSI'):.2f}"),
        ("MeanUpperSSI", f"{safe_mean(upper, 'SSI'):.2f}"),
        ("MeanLowerSSI", f"{safe_mean(lower, 'SSI'):.2f}"),
        ("MeanAllSSI", f"{safe_mean(rows, 'SSI'):.2f}"),
        ("MeanAxialHBCSR", f"{safe_mean(axial_all, 'HBCSR'):.2f}"),
        ("MeanAxialRefHBCSR", f"{safe_mean(axial_ref, 'HBCSR'):.2f}"),
        ("MeanGirdleHBCSR", f"{safe_mean(girdle, 'HBCSR'):.2f}"),
        ("MeanUpperHBCSR", f"{safe_mean(upper, 'HBCSR'):.2f}"),
        ("MeanLowerHBCSR", f"{safe_mean(lower, 'HBCSR'):.2f}"),
        ("MeanAllHBCSR", f"{safe_mean(rows, 'HBCSR'):.2f}"),
        ("AppendicularToAxialSMIRatio", f"{(app_mean_smi / ref_mean_smi):.2f}"),
        ("UpperToAxialSMIRatio", f"{(up_mean_smi / ref_mean_smi):.2f}"),
        ("LowerToAxialSMIRatio", f"{(lo_mean_smi / ref_mean_smi):.2f}"),
        ("SMIDynamicRange", f"{(max_smi['SMI'] / min_smi['SMI']):.1f}"),
        ("MaxReciprocityErr", fmt_sci(max_recip_err, 2)),
        ("MaxClosureErr", fmt_sci(max_closure_err, 2)),
        ("MaxFlexuralClosureErr", fmt_sci(max_flex_err, 2)),
    ])

    lines = [
        "% Auto-generated by paper/generate_tables.py -- DO NOT EDIT MANUALLY",
        "% Synchronized numeric macros extracted directly from data/skeletal_metrics.csv",
    ]
    for name, val in macros.items():
        lines.append(rf"\newcommand{{\{name}}}{{{val}}}")
    lines.append("")
    return "\n".join(lines)


def _nice_log_bounds(vals: Sequence[float]) -> Tuple[int, int]:
    lo = int(math.floor(math.log10(min(vals))))
    hi = int(math.ceil(math.log10(max(vals))))
    if lo == hi:
        lo -= 1
        hi += 1
    return lo, hi


def generate_tradeoff_figure(rows: Sequence[Dict[str, Any]]) -> str:
    """Generate a crisp two-panel vector TikZ figure directly from the CSV metrics.
    Panel (a): Log-log Mobility-Stability Reciprocity Locus (SMI vs SSI, exact slope -1).
    Panel (b): Buckingham-Pi Morphospace (log10 HBCSR_axial vs log10 HBCSR) with iso-SMI lines.
    """
    # Panel (a): log10(SMI) vs log10(SSI) where SSI = 1/SMI -> y = -x
    smis = [r["SMI"] for r in rows]
    log_smis = [math.log10(v) for v in smis]
    a_min = math.floor((min(log_smis) - 0.15) * 4.0) / 4.0
    a_max = math.ceil((max(log_smis) + 0.15) * 4.0) / 4.0
    a_span = max(a_max - a_min, 0.5)

    W = 5.8  # cm plot width per panel
    H = 5.0  # cm plot height per panel

    def map_a_x(log_s: float) -> float:
        return (log_s - a_min) / a_span * W

    def map_a_y(log_ssi: float) -> float:
        # log_ssi spans [-a_max, -a_min]
        return (log_ssi - (-a_max)) / a_span * H

    # Panel (b): log10(HBCSR_axial) vs log10(HBCSR)
    ax_vals = [r["HBCSR_axial"] for r in rows]
    hb_vals = [r["HBCSR"] for r in rows]
    bx_lo, bx_hi = _nice_log_bounds(ax_vals)
    log_hb = [math.log10(v) for v in hb_vals]
    by_lo_f = math.floor((min(min(log_hb), 0.0) - 0.12) * 4.0) / 4.0
    by_hi_f = math.ceil((max(max(log_hb), 0.0) + 0.12) * 4.0) / 4.0
    if by_hi_f - by_lo_f < 0.5:
        by_lo_f -= 0.25
        by_hi_f += 0.25
    bx_span = max(bx_hi - bx_lo, 1)
    by_span = max(by_hi_f - by_lo_f, 0.5)

    def map_b_x(v: float) -> float:
        return (math.log10(v) - bx_lo) / bx_span * W

    def map_b_y(v: float) -> float:
        return (math.log10(v) - by_lo_f) / by_span * H

    # Pick a few landmark bones to label cleanly (non-overlapping selection)
    max_smi_b = max(rows, key=lambda r: r["SMI"])
    min_smi_b = min(rows, key=lambda r: r["SMI"])
    max_hb_b = max(rows, key=lambda r: r["HBCSR"])
    femur_like = [r for r in rows if "femur" in r["bone_id"].lower()]
    humerus_like = [r for r in rows if "humerus" in r["bone_id"].lower()]

    label_ids_a = {max_smi_b["bone_id"], min_smi_b["bone_id"]}
    if femur_like:
        label_ids_a.add(femur_like[0]["bone_id"])
    if humerus_like:
        label_ids_a.add(humerus_like[0]["bone_id"])

    label_ids_b = {max_smi_b["bone_id"], min_smi_b["bone_id"], max_hb_b["bone_id"]}
    if femur_like:
        label_ids_b.add(femur_like[0]["bone_id"])

    lines = [
        "% Auto-generated by paper/generate_tables.py -- DO NOT EDIT MANUALLY",
        r"\begin{figure}[tbp]",
        r"\centering",
        r"\begin{tikzpicture}[font=\footnotesize]",
        # Panel (a)
        r"\begin{scope}[xshift=0cm, yshift=0cm]",
        rf"\draw[black!15, thin] (0,0) rectangle ({W:.2f},{H:.2f});",
    ]

    # Reference crosshairs SMI=1, SSI=1 in panel (a) if within bounds
    if a_min <= 0.0 <= a_max:
        rx = map_a_x(0.0)
        ry = map_a_y(0.0)
        lines.append(rf"\draw[black!35, densely dashed] ({rx:.3f},0) -- ({rx:.3f},{H:.2f});")
        lines.append(rf"\draw[black!35, densely dashed] (0,{ry:.3f}) -- ({W:.2f},{ry:.3f});")
        lines.append(
            rf"\node[anchor=south west, font=\scriptsize, text=black!65] at ({rx+0.06:.3f},0.12) {{Axial ref.\ ($\mathrm{{SMI}}=1$)}};"
        )

    # Exact reciprocity line log10(SSI) = -log10(SMI)
    lines.append(
        rf"\draw[black!55, thick] ({map_a_x(a_min):.3f},{map_a_y(-a_min):.3f}) -- ({map_a_x(a_max):.3f},{map_a_y(-a_max):.3f});"
    )
    lines.append(
        rf"\node[rotate=-40, font=\scriptsize, text=black!75, fill=white, inner sep=1.5pt] at ({W*0.60:.2f},{H*0.40+0.62:.2f}) {{$\mathrm{{SMI}}\cdot\mathrm{{SSI}} = 1$}};"
    )

    # Axes ticks for panel (a)
    tick_candidates = [0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0]
    for tv in tick_candidates:
        lt = math.log10(tv)
        if a_min <= lt <= a_max:
            tx = map_a_x(lt)
            lbl = f"{tv:g}"
            lines.append(rf"\draw ({tx:.3f},0) -- ({tx:.3f},-0.10) node[below, font=\scriptsize] {{{lbl}}};")
        if -a_max <= lt <= -a_min:
            ty = map_a_y(lt)
            lbl = f"{tv:g}"
            lines.append(rf"\draw (0,{ty:.3f}) -- (-0.10,{ty:.3f}) node[left, font=\scriptsize] {{{lbl}}};")

    # Data points for panel (a)
    a_labeled_pos: List[Tuple[float, float]] = []
    for rec in sort_rows_anatomically(rows):
        px = map_a_x(math.log10(rec["SMI"]))
        py = map_a_y(math.log10(rec["SSI"]))
        col = REGION_COLORS.get(rec["region"], "black")
        if rec["is_axial_ref"]:
            lines.append(
                rf"\fill[{col}, draw=black!80, line width=0.5pt] ({px:.3f},{py:.3f}) circle (2.6pt);"
            )
        else:
            lines.append(
                rf"\fill[{col}, draw=white, line width=0.35pt] ({px:.3f},{py:.3f}) circle (2.4pt);"
            )
        if rec["bone_id"] in label_ids_a:
            above = (len(a_labeled_pos) % 2 == 0)
            dx = 0.22 if above else -0.22
            dy = 0.26 if above else -0.26
            if px + dx > W - 1.2:
                dx = -0.22
                anchor = "east"
            elif px + dx < 1.1:
                dx = 0.22
                anchor = "west"
            else:
                anchor = "west" if above else "east"
            if py + dy > H - 0.25:
                dy = -0.26
            if py + dy < 0.35:
                dy = 0.26
            short_name = latex_escape(rec["bone_name"].split("(")[0].strip())
            lines.append(
                rf"\draw[black!45, very thin] ({px:.3f},{py:.3f}) -- ({px+dx:.3f},{py+dy:.3f});"
            )
            lines.append(
                rf"\node[anchor={anchor}, font=\tiny, inner sep=1pt, fill=white, fill opacity=0.88, text opacity=1] at ({px+dx:.3f},{py+dy:.3f}) {{{short_name}}};"
            )
            a_labeled_pos.append((px, py))

    # Axis borders and titles for panel (a)
    lines.extend([
        rf"\draw[black!85, semithick] (0,0) rectangle ({W:.2f},{H:.2f});",
        rf"\node[below=14pt, font=\footnotesize] at ({W/2:.2f},0) {{Skeletal Mobility Index, $\mathrm{{SMI}}$ (log scale)}};",
        rf"\node[rotate=90, above=22pt, font=\footnotesize] at (0,{H/2:.2f}) {{Skeletal Stability Index, $\mathrm{{SSI}}$ (log scale)}};",
        rf"\node[anchor=south west, font=\footnotesize\bfseries] at (0,{H+0.12:.2f}) {{(a) Mobility--Stability Reciprocity Locus}};",
        r"\end{scope}",
        # Panel (b)
        r"\begin{scope}[xshift=7.4cm, yshift=0cm]",
        rf"\draw[black!15, thin] (0,0) rectangle ({W:.2f},{H:.2f});",
    ])

    # Iso-SMI contours: log10(HBCSR) + log10(HBCSR_axial) = -2 * log10(SMI)
    lines.append(rf"\begin{{scope}}\clip (0,0) rectangle ({W:.2f},{H:.2f});")
    for smi_iso in (0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0):
        c_val = -2.0 * math.log10(smi_iso)
        x1 = bx_lo
        y1 = c_val - x1
        x2 = bx_hi
        y2 = c_val - x2
        px1 = (x1 - bx_lo) / bx_span * W
        py1 = (y1 - by_lo_f) / by_span * H
        px2 = (x2 - bx_lo) / bx_span * W
        py2 = (y2 - by_lo_f) / by_span * H
        style = "black!45, densely dashed" if smi_iso == 1.0 else "black!20, dotted"
        lines.append(rf"\draw[{style}] ({px1:.3f},{py1:.3f}) -- ({px2:.3f},{py2:.3f});")
    lines.append(r"\end{scope}")

    # Axis ticks for panel (b)
    for ex in range(bx_lo, bx_hi + 1):
        tx = (ex - bx_lo) / bx_span * W
        lines.append(rf"\draw ({tx:.3f},0) -- ({tx:.3f},-0.10) node[below, font=\scriptsize] {{$10^{{{ex}}}$}};")
    y_tick_candidates = [0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0]
    for tv in y_tick_candidates:
        lt = math.log10(tv)
        if by_lo_f - 1e-9 <= lt <= by_hi_f + 1e-9:
            ty = (lt - by_lo_f) / by_span * H
            lines.append(rf"\draw (0,{ty:.3f}) -- (-0.10,{ty:.3f}) node[left, font=\scriptsize] {{{tv:g}}};")

    # Reference point (1,1) in panel (b)
    if bx_lo <= 0 <= bx_hi and by_lo_f <= 0.0 <= by_hi_f:
        rx = map_b_x(1.0)
        ry = map_b_y(1.0)
        lines.append(rf"\draw[black!60, thick] ({rx-0.10:.3f},{ry:.3f}) -- ({rx+0.10:.3f},{ry:.3f});")
        lines.append(rf"\draw[black!60, thick] ({rx:.3f},{ry-0.10:.3f}) -- ({rx:.3f},{ry+0.10:.3f});")

    # Data points for panel (b)
    b_idx = 0
    for rec in sort_rows_anatomically(rows):
        px = map_b_x(rec["HBCSR_axial"])
        py = map_b_y(rec["HBCSR"])
        col = REGION_COLORS.get(rec["region"], "black")
        if rec["is_axial_ref"]:
            lines.append(
                rf"\fill[{col}, draw=black!80, line width=0.5pt] ({px:.3f},{py:.3f}) circle (2.6pt);"
            )
        else:
            lines.append(
                rf"\fill[{col}, draw=white, line width=0.35pt] ({px:.3f},{py:.3f}) circle (2.4pt);"
            )
        if rec["bone_id"] in label_ids_b:
            dx = 0.18 if px < W * 0.65 else -0.18
            dy = 0.22 if (b_idx % 2 == 0 and py < H - 0.5) else -0.22
            if py + dy < 0.25:
                dy = 0.22
            anchor = "west" if dx > 0 else "east"
            short_name = latex_escape(rec["bone_name"].split("(")[0].strip())
            lines.append(
                rf"\draw[black!45, very thin] ({px:.3f},{py:.3f}) -- ({px+dx:.3f},{py+dy:.3f});"
            )
            lines.append(
                rf"\node[anchor={anchor}, font=\tiny, inner sep=1pt, fill=white, fill opacity=0.85, text opacity=1] at ({px+dx:.3f},{py+dy:.3f}) {{{short_name}}};"
            )
            b_idx += 1

    lines.extend([
        rf"\draw[black!85, semithick] (0,0) rectangle ({W:.2f},{H:.2f});",
        rf"\node[below=14pt, font=\footnotesize] at ({W/2:.2f},0) {{Axial Robusticity, $\mathrm{{HBCSR}}_{{\mathrm{{axial}}}}$ (log scale)}};",
        rf"\node[rotate=90, above=22pt, font=\footnotesize] at (0,{H/2:.2f}) {{Shape Efficiency, $\mathrm{{HBCSR}}$ (log scale)}};",
        rf"\node[anchor=south west, font=\footnotesize\bfseries] at (0,{H+0.12:.2f}) {{(b) Buckingham-$\Pi$ Structural Morphospace}};",
        r"\end{scope}",
        # Shared legend centered below
        r"\begin{scope}[yshift=-1.25cm, xshift=0.8cm]",
        r"\fill[regAxial, draw=black!80, line width=0.5pt] (0,0) circle (2.5pt) node[right=4pt, text=black] {Axial (outlined = ref.)};",
        r"\fill[regGirdle] (4.2,0) circle (2.5pt) node[right=4pt, text=black] {Girdle};",
        r"\fill[regUpper] (6.2,0) circle (2.5pt) node[right=4pt, text=black] {Upper Limb};",
        r"\fill[regLower] (8.8,0) circle (2.5pt) node[right=4pt, text=black] {Lower Limb};",
        r"\end{scope}",
        r"\end{tikzpicture}",
        r"\caption{Dimensionless skeletal morphospace generated directly from \texttt{data/skeletal\_metrics.csv}. (a)~All \NumBones{} skeletal elements lie identically along the theoretical reciprocity locus $\mathrm{SMI}\cdot\mathrm{SSI} = 1$ (maximum residual \MaxReciprocityErr{}), separating load-bearing axial elements (high $\mathrm{SSI}$) from slender appendicular elements (high $\mathrm{SMI}$). (b)~Decomposition into independent Buckingham-$\Pi$ ratios $\mathrm{HBCSR}_{\mathrm{axial}} \propto A/L^2$ and $\mathrm{HBCSR} \propto I/A^2$; dotted diagonals indicate iso-$\mathrm{SMI}$ contours ($\mathrm{SMI} = (\mathrm{HBCSR}_{\mathrm{axial}}\cdot\mathrm{HBCSR})^{-1/2}$, dashed line at $\mathrm{SMI}=1$).}",
        r"\label{fig:tradeoff}",
        r"\end{figure}",
        "",
    ])
    return "\n".join(lines)


def generate_ranking_figure(rows: Sequence[Dict[str, Any]]) -> str:
    """Generate a clean horizontal bar chart ranking all bones by SMI."""
    ranked = sorted(rows, key=lambda r: r["SMI"], reverse=True)
    max_smi = max(r["SMI"] for r in ranked)
    x_max = math.ceil(max_smi * 1.12)
    if x_max < 2:
        x_max = 2
    bar_w_max = 9.4  # cm
    row_h = 0.40     # cm per bar
    total_h = len(ranked) * row_h + 0.35

    lines = [
        "% Auto-generated by paper/generate_tables.py -- DO NOT EDIT MANUALLY",
        r"\begin{figure}[tbp]",
        r"\centering",
        r"\begin{tikzpicture}[font=\scriptsize]",
        # Subtle gridlines
    ]

    # Choose nice tick interval
    step = 1
    for cand in (1, 2, 5, 10, 20):
        if x_max / cand <= 8:
            step = cand
            break

    for tv in range(0, x_max + 1, step):
        tx = tv / x_max * bar_w_max
        lines.append(rf"\draw[black!12, thin] ({tx:.3f},0) -- ({tx:.3f},{total_h:.2f});")
        lines.append(rf"\draw ({tx:.3f},0) -- ({tx:.3f},-0.08) node[below] {{{tv}}};")

    # Vertical baseline SMI = 1.0
    ref_x = 1.0 / x_max * bar_w_max
    lines.append(rf"\draw[black!65, densely dashed, semithick] ({ref_x:.3f},0) -- ({ref_x:.3f},{total_h:.2f});")
    lines.append(
        rf"\node[above, font=\scriptsize, text=black!75] at ({ref_x:.3f},{total_h:.2f}) {{$\mathrm{{SMI}}=1$}};"
    )

    for idx, rec in enumerate(ranked):
        y = total_h - 0.30 - idx * row_h
        bw = rec["SMI"] / x_max * bar_w_max
        col = REGION_COLORS.get(rec["region"], "black")
        name_tex = latex_escape(rec["bone_name"])
        if rec["is_axial_ref"]:
            name_tex += r"$^\dagger$"
        lines.append(
            rf"\fill[{col}, opacity=0.88] (0,{y-0.13:.3f}) rectangle ({bw:.3f},{y+0.13:.3f});"
        )
        lines.append(
            rf"\node[anchor=east] at (-0.12,{y:.3f}) {{{name_tex}}};"
        )
        lines.append(
            rf"\node[anchor=west, font=\tiny, text=black!80] at ({bw+0.08:.3f},{y:.3f}) {{{rec['SMI']:.2f}}};"
        )

    lines.extend([
        rf"\draw[black!85, semithick] (0,0) -- ({bar_w_max:.2f},0);",
        rf"\draw[black!85, semithick] (0,0) -- (0,{total_h:.2f});",
        rf"\node[below=12pt, font=\footnotesize] at ({bar_w_max/2:.2f},0) {{Skeletal Mobility Index ($\mathrm{{SMI}} = \lambda / \lambda_{{\mathrm{{ref}}}}$)}};",
        r"\end{tikzpicture}",
        r"\caption{Hierarchy of Skeletal Mobility Index ($\mathrm{SMI}$) across all \NumBones{} analyzed human skeletal elements, color-coded by anatomical region (same legend as Fig.~\ref{fig:tradeoff}). Dashed vertical line indicates the axial reference baseline ($\mathrm{SMI} = 1.0$; axial reference elements marked $\dagger$).}",
        r"\label{fig:ranking}",
        r"\end{figure}",
        "",
    ])
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    script_dir = Path(__file__).resolve().parent
    default_csv = script_dir.parent / "data" / "skeletal_metrics.csv"
    default_out = script_dir / "tables"

    parser = argparse.ArgumentParser(
        description="Generate LaTeX booktabs tables, macros, and TikZ figures from skeletal_metrics.csv."
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=default_csv,
        help=f"Path to skeletal_metrics.csv (default: {default_csv})",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=default_out,
        help=f"Output directory for generated .tex files (default: {default_out})",
    )
    args = parser.parse_args(argv)

    rows = load_metrics(args.csv)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "skeletal_metrics_table.tex": generate_skeletal_metrics_table(rows),
        "regional_summary_table.tex": generate_regional_summary_table(rows),
        "comparative_ratios_table.tex": generate_comparative_ratios_table(rows),
        "metrics_macros.tex": generate_macros(rows),
        "fig_tradeoff.tex": generate_tradeoff_figure(rows),
        "fig_bone_ranking.tex": generate_ranking_figure(rows),
    }

    for filename, content in outputs.items():
        target = args.out_dir / filename
        with target.open("w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print(f"Wrote {target}")

    max_err = max(abs(r["SMI"] * r["SSI"] - 1.0) for r in rows)
    print(
        f"Generated {len(outputs)} LaTeX artifacts from {len(rows)} bones "
        f"(max |SMI*SSI - 1| = {max_err:.3e})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
