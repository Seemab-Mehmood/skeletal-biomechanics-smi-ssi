/**
 * biomechanics.js
 * Pure mathematical utilities for skeletal morphometrics, PCA mesh alignment,
 * real-time osteological deformation, scientific color gradients, and CSV I/O.
 */

export const SCHEMA_COLUMNS = [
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
];

export const DEFORMED_EXTRA_COLUMNS = [
  "bowing_pct",
  "shortening_pct",
  "cortical_thinning_pct",
  "deformed_L_mm",
  "deformed_A_mm2",
  "deformed_I_mm4",
  "deformed_SMI",
  "deformed_SSI",
  "deformed_HBCSR",
];

const NUMERIC_FIELDS = new Set([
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
]);

/**
 * Parse a CSV line supporting standard RFC-4180 double-quoted fields.
 */
function splitCSVLine(line) {
  const out = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      out.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  out.push(cur.trim());
  return out;
}

/**
 * Parse skeletal_metrics.csv text into typed bone metric records.
 */
export function parseMetricsCSV(csvText) {
  const lines = csvText
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => l.length > 0);

  if (lines.length < 2) {
    throw new Error("CSV contains no data rows.");
  }

  const headers = splitCSVLine(lines[0]);
  const rows = [];

  for (let r = 1; r < lines.length; r++) {
    const cells = splitCSVLine(lines[r]);
    if (cells.length < headers.length) continue;

    const record = {};
    for (let c = 0; c < headers.length; c++) {
      const key = headers[c];
      const raw = cells[c];
      if (key === "is_axial_ref") {
        record[key] = raw.toLowerCase() === "true" || raw === "1" || raw.toLowerCase() === "yes";
      } else if (NUMERIC_FIELDS.has(key)) {
        const val = Number.parseFloat(raw);
        record[key] = Number.isFinite(val) ? val : 0;
      } else {
        record[key] = raw;
      }
    }

    // Defensive derived fallback if a custom CSV omits a derived column
    if (!record.r_g_mm && record.I_mm4 > 0 && record.A_mm2 > 0) {
      record.r_g_mm = Math.sqrt(record.I_mm4 / record.A_mm2);
    }
    if (!record.slenderness && record.L_mm > 0 && record.r_g_mm > 0) {
      record.slenderness = record.L_mm / record.r_g_mm;
    }
    if (!record.cortical_ratio || record.cortical_ratio <= 0) {
      record.cortical_ratio = 0.5;
    }
    rows.push(record);
  }

  return rows;
}

/**
 * Compute axial reference constants (L_ref, A_ref, I_ref, lambda_ref) from
 * baseline axial reference elements (is_axial_ref === true).
 */
export function computeAxialReference(rows) {
  let refRows = rows.filter((r) => r.is_axial_ref === true);
  if (refRows.length === 0) {
    refRows = rows.filter((r) => r.region === "axial");
  }
  if (refRows.length === 0) {
    refRows = rows;
  }

  const n = Math.max(1, refRows.length);
  const L_ref = refRows.reduce((s, r) => s + r.L_mm, 0) / n;
  const A_ref = refRows.reduce((s, r) => s + r.A_mm2, 0) / n;
  const I_ref = refRows.reduce((s, r) => s + r.I_mm4, 0) / n;
  const lambda_ref = L_ref * Math.sqrt(A_ref / Math.max(I_ref, 1e-12));

  return {
    count: refRows.length,
    L_ref,
    A_ref,
    I_ref,
    lambda_ref,
    I_over_A2_ref: I_ref / Math.max(A_ref * A_ref, 1e-12),
    A_over_L2_ref: A_ref / Math.max(L_ref * L_ref, 1e-12),
    I_over_L4_ref: I_ref / Math.max(L_ref ** 4, 1e-12),
  };
}

/**
 * Infer whether cortical_ratio in the loaded dataset represents:
 * - "thickness_or_area": higher value = thicker/denser cortex (e.g. axial/solid >= 0.85, long bones ~0.3-0.7)
 * - "hollow_ratio": r_in / r_out where solid = 0 and hollow = 0.5-0.8
 */
export function inferCorticalConvention(rows) {
  const axial = rows.filter((r) => r.is_axial_ref);
  const appendicular = rows.filter((r) => !r.is_axial_ref);
  if (axial.length > 0 && appendicular.length > 0) {
    const meanAx = axial.reduce((s, r) => s + (r.cortical_ratio || 0), 0) / axial.length;
    const meanApp = appendicular.reduce((s, r) => s + (r.cortical_ratio || 0), 0) / appendicular.length;
    // If axial solid bones have LOWER cortical_ratio than hollow long bones, it's r_in/r_out.
    if (meanAx < 0.25 && meanApp > meanAx + 0.15) {
      return "medullary_ratio";
    }
  }
  return "cortical_fraction";
}

/**
 * Recompute all deformed morphometric properties analytically from baseline metrics
 * and deformation parameters, strictly preserving SMI * SSI === 1.0.
 */
export function computeDeformedMetrics(baseline, params, ref, corticalConvention = "cortical_fraction") {
  const bowingPct = Math.max(0, Math.min(40, Number(params.bowingPct) || 0));
  const shorteningPct = Math.max(0, Math.min(40, Number(params.shorteningPct) || 0));
  const thinningPct = Math.max(0, Math.min(60, Number(params.thinningPct) || 0));

  // Exact identity at zero deformation so baseline matches CSV to machine precision
  if (bowingPct === 0 && shorteningPct === 0 && thinningPct === 0) {
    const smi = baseline.SMI;
    const ssi = baseline.SSI;
    return {
      L_mm: baseline.L_mm,
      A_mm2: baseline.A_mm2,
      I_mm4: baseline.I_mm4,
      I_min_mm4: baseline.I_min_mm4,
      I_max_mm4: baseline.I_max_mm4,
      r_g_mm: baseline.r_g_mm,
      slenderness: baseline.slenderness,
      SMI: smi,
      SSI: ssi,
      SMI_SSI_product: smi * ssi,
      HBCSR: baseline.HBCSR,
      HBCSR_axial: baseline.HBCSR_axial,
      HBCSR_flexural: baseline.HBCSR_flexural,
      cortical_ratio: baseline.cortical_ratio,
      bowingAngleDeg: 0,
      isDeformed: false,
    };
  }

  const b = bowingPct / 100;
  const s = shorteningPct / 100;
  const t = thinningPct / 100;

  // 1. Longitudinal shortening + curved midline arc length from midshaft bowing
  const chordScale = Math.max(0.1, 1 - s);
  const bowArcFactor = Math.sqrt(1 + 0.5 * ((Math.PI * 0.35 * b) / 2) ** 2);
  const L_mm = baseline.L_mm * chordScale * bowArcFactor;

  // 2. Cortical wall thinning (hollow annulus scaling + modest periosteal narrowing)
  const rawKappa = Math.max(0.02, Math.min(0.999, baseline.cortical_ratio || 0.5));
  let k0; // inner/outer radius ratio r_i / r_o in [0, 0.94]
  if (corticalConvention === "medullary_ratio") {
    k0 = Math.max(0, Math.min(0.92, rawKappa));
  } else {
    // cortical_ratio = cortical area fraction (1 - k^2) or wall fraction (1 - k)
    // Treat >= 0.98 as nearly solid (k0 = 0.05)
    k0 = rawKappa >= 0.98 ? 0.05 : Math.sqrt(Math.max(0.01, 1 - rawKappa));
  }

  const wall0 = Math.max(0.08, 1 - k0);
  const wallNew = Math.max(0.05, wall0 * (1 - 0.85 * t));
  const kNew = Math.min(0.95, 1 - wallNew);

  // Periosteal outer diameter narrows modestly alongside endosteal thinning
  const alphaR = 1 - 0.28 * t;
  const areaScale = (alphaR ** 2) * ((1 - kNew ** 2) / Math.max(1 - k0 ** 2, 1e-6));
  const thinIScale = (alphaR ** 4) * ((1 - kNew ** 4) / Math.max(1 - k0 ** 4, 1e-6));

  // 3. Eccentric curvature flexural reduction (P-delta / curved beam effect)
  const bowIScale = 1 / (1 + 1.35 * b + 1.9 * b * b);

  const A_mm2 = Math.max(1e-6, baseline.A_mm2 * areaScale);
  const iFactor = Math.max(1e-6, thinIScale * bowIScale);
  const I_mm4 = Math.max(1e-6, baseline.I_mm4 * iFactor);
  const I_min_mm4 = Math.max(1e-6, baseline.I_min_mm4 * iFactor);
  const I_max_mm4 = Math.max(1e-6, baseline.I_max_mm4 * iFactor);

  // 4. Dimensionless biomechanics indices relative to healthy axial reference
  const r_g_mm = Math.sqrt(I_mm4 / A_mm2);
  const slenderness = L_mm / r_g_mm;
  const SMI = slenderness / ref.lambda_ref;
  const SSI = 1.0 / SMI; // Exact mathematical reciprocity SMI * SSI === 1.0

  const HBCSR = (I_mm4 / (A_mm2 * A_mm2)) / ref.I_over_A2_ref;
  const HBCSR_axial = (A_mm2 / (L_mm * L_mm)) / ref.A_over_L2_ref;
  const HBCSR_flexural = (I_mm4 / (L_mm ** 4)) / ref.I_over_L4_ref;

  let cortical_ratio;
  if (corticalConvention === "medullary_ratio") {
    cortical_ratio = kNew;
  } else {
    cortical_ratio = Math.max(0.05, 1 - kNew * kNew);
  }

  // Approximate total midshaft curvature angle (degrees) for clinician readout
  const bowingAngleDeg = (2 * Math.atan(0.7 * b) * 180) / Math.PI;

  return {
    L_mm,
    A_mm2,
    I_mm4,
    I_min_mm4,
    I_max_mm4,
    r_g_mm,
    slenderness,
    SMI,
    SSI,
    SMI_SSI_product: SMI * SSI,
    HBCSR,
    HBCSR_axial,
    HBCSR_flexural,
    cortical_ratio,
    bowingAngleDeg,
    isDeformed: true,
  };
}

/**
 * 3x3 symmetric eigen-decomposition via Jacobi rotations.
 * Returns eigenvectors sorted by descending eigenvalue.
 */
function eigenSymmetric3x3(m00, m01, m02, m11, m12, m22) {
  const A = [
    [m00, m01, m02],
    [m01, m11, m12],
    [m02, m12, m22],
  ];
  const V = [
    [1, 0, 0],
    [0, 1, 0],
    [0, 0, 1],
  ];

  for (let iter = 0; iter < 24; iter++) {
    // Find largest off-diagonal element
    let p = 0;
    let q = 1;
    let maxOff = Math.abs(A[0][1]);
    if (Math.abs(A[0][2]) > maxOff) {
      p = 0;
      q = 2;
      maxOff = Math.abs(A[0][2]);
    }
    if (Math.abs(A[1][2]) > maxOff) {
      p = 1;
      q = 2;
      maxOff = Math.abs(A[1][2]);
    }
    if (maxOff < 1e-12) break;

    const app = A[p][p];
    const aqq = A[q][q];
    const apq = A[p][q];
    const tau = (aqq - app) / (2 * apq);
    const t = tau >= 0 ? 1 / (tau + Math.sqrt(1 + tau * tau)) : -1 / (-tau + Math.sqrt(1 + tau * tau));
    const c = 1 / Math.sqrt(1 + t * t);
    const s = t * c;

    A[p][p] = app - t * apq;
    A[q][q] = aqq + t * apq;
    A[p][q] = 0;
    A[q][p] = 0;

    for (let r = 0; r < 3; r++) {
      if (r !== p && r !== q) {
        const arp = A[r][p];
        const arq = A[r][q];
        A[r][p] = c * arp - s * arq;
        A[p][r] = A[r][p];
        A[r][q] = s * arp + c * arq;
        A[q][r] = A[r][q];
      }
    }

    for (let r = 0; r < 3; r++) {
      const vrp = V[r][p];
      const vrq = V[r][q];
      V[r][p] = c * vrp - s * vrq;
      V[r][q] = s * vrp + c * vrq;
    }
  }

  const pairs = [0, 1, 2].map((i) => ({
    value: A[i][i],
    vec: [V[0][i], V[1][i], V[2][i]],
  }));
  pairs.sort((a, b) => b.value - a.value);
  return pairs;
}

/**
 * Align a Three.js BufferGeometry into its canonical local PCA frame:
 *   local Y = PC1 (principal longitudinal axis)
 *   local X = PC2 (primary transverse axis)
 *   local Z = PC3 (secondary transverse axis, right-handed frame)
 * Centered around the bounding-box midpoint so y in [-extentY/2, +extentY/2].
 * Mutates geometry positions in place and returns { basePositions, bounds }.
 */
export function canonicalizeGeometryPCA(geometry) {
  const posAttr = geometry.getAttribute("position");
  const count = posAttr.count;
  const arr = posAttr.array;

  // 1. Centroid
  let cx = 0;
  let cy = 0;
  let cz = 0;
  for (let i = 0; i < count; i++) {
    const j = i * 3;
    cx += arr[j];
    cy += arr[j + 1];
    cz += arr[j + 2];
  }
  const invN = 1 / Math.max(1, count);
  cx *= invN;
  cy *= invN;
  cz *= invN;

  // 2. Covariance matrix
  let m00 = 0, m01 = 0, m02 = 0, m11 = 0, m12 = 0, m22 = 0;
  for (let i = 0; i < count; i++) {
    const j = i * 3;
    const dx = arr[j] - cx;
    const dy = arr[j + 1] - cy;
    const dz = arr[j + 2] - cz;
    m00 += dx * dx;
    m01 += dx * dy;
    m02 += dx * dz;
    m11 += dy * dy;
    m12 += dy * dz;
    m22 += dz * dz;
  }

  const eig = eigenSymmetric3x3(m00, m01, m02, m11, m12, m22);
  const pc1 = eig[0].vec; // longitudinal -> local Y
  const pc2 = eig[1].vec; // transverse -> local X
  let pc3 = eig[2].vec;   // transverse -> local Z

  // Enforce right-handed basis (X=pc2, Y=pc1, Z=pc3): cross(X, Y) . Z > 0
  const crossX = pc2[1] * pc1[2] - pc2[2] * pc1[1];
  const crossY = pc2[2] * pc1[0] - pc2[0] * pc1[2];
  const crossZ = pc2[0] * pc1[1] - pc2[1] * pc1[0];
  const det = crossX * pc3[0] + crossY * pc3[1] + crossZ * pc3[2];
  if (det < 0) {
    pc3 = [-pc3[0], -pc3[1], -pc3[2]];
  }

  // Deterministic vertical sign: align pc1 with +Z or +Y if largely aligned
  if (pc1[2] < -0.5 || (Math.abs(pc1[2]) <= 0.5 && pc1[1] < 0)) {
    pc1[0] = -pc1[0];
    pc1[1] = -pc1[1];
    pc1[2] = -pc1[2];
    pc3 = [-pc3[0], -pc3[1], -pc3[2]];
  }

  // 3. Project vertices into canonical frame
  const projected = new Float32Array(count * 3);
  let minX = Infinity, maxX = -Infinity;
  let minY = Infinity, maxY = -Infinity;
  let minZ = Infinity, maxZ = -Infinity;

  for (let i = 0; i < count; i++) {
    const j = i * 3;
    const dx = arr[j] - cx;
    const dy = arr[j + 1] - cy;
    const dz = arr[j + 2] - cz;

    const lx = dx * pc2[0] + dy * pc2[1] + dz * pc2[2];
    const ly = dx * pc1[0] + dy * pc1[1] + dz * pc1[2];
    const lz = dx * pc3[0] + dy * pc3[1] + dz * pc3[2];

    projected[j] = lx;
    projected[j + 1] = ly;
    projected[j + 2] = lz;

    if (lx < minX) minX = lx;
    if (lx > maxX) maxX = lx;
    if (ly < minY) minY = ly;
    if (ly > maxY) maxY = ly;
    if (lz < minZ) minZ = lz;
    if (lz > maxZ) maxZ = lz;
  }

  // Center around bounding-box midpoint
  const midX = 0.5 * (minX + maxX);
  const midY = 0.5 * (minY + maxY);
  const midZ = 0.5 * (minZ + maxZ);
  const basePositions = new Float32Array(count * 3);

  for (let i = 0; i < count; i++) {
    const j = i * 3;
    const x = projected[j] - midX;
    const y = projected[j + 1] - midY;
    const z = projected[j + 2] - midZ;
    basePositions[j] = x;
    basePositions[j + 1] = y;
    basePositions[j + 2] = z;
    arr[j] = x;
    arr[j + 1] = y;
    arr[j + 2] = z;
  }

  posAttr.needsUpdate = true;
  geometry.computeVertexNormals();
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();

  return {
    basePositions,
    bounds: {
      extentX: Math.max(1e-3, maxX - minX),
      extentY: Math.max(1e-3, maxY - minY),
      extentZ: Math.max(1e-3, maxZ - minZ),
    },
  };
}

/**
 * Apply real-time 3D vertex deformation non-destructively from basePositions
 * into outPositions (Float32Array).
 *   - Shortening: compresses local Y (PC1)
 *   - Cortical thinning: smooth diaphyseal radial slimming in (X, Z)
 *   - Shaft bowing: smooth half-cosine transverse curvature along +X (PC2)
 */
export function applyVertexDeformation(basePositions, bounds, params, outPositions) {
  const b = Math.max(0, Math.min(40, Number(params.bowingPct) || 0)) / 100;
  const s = Math.max(0, Math.min(40, Number(params.shorteningPct) || 0)) / 100;
  const t = Math.max(0, Math.min(60, Number(params.thinningPct) || 0)) / 100;

  if (b === 0 && s === 0 && t === 0) {
    outPositions.set(basePositions);
    return;
  }

  const L0 = bounds.extentY;
  const halfL = Math.max(1e-4, 0.5 * L0);
  const widthEst = Math.max(1e-4, bounds.extentX);
  const Lshort = L0 * (1 - s);
  const bowAmp = 0.35 * b * Lshort;
  const maxTilt = Math.min(0.42, (0.35 * Lshort) / widthEst);

  for (let i = 0; i < basePositions.length; i += 3) {
    const x0 = basePositions[i];
    const y0 = basePositions[i + 1];
    const z0 = basePositions[i + 2];

    const xi = Math.max(-1, Math.min(1, y0 / halfL));
    const cosHalfPi = Math.cos(0.5 * Math.PI * xi);
    const diaphysealWeight = cosHalfPi * cosHalfPi; // 1 at midshaft, 0 at epiphyses

    // 1. Shortening along PC1
    const yShort = y0 * (1 - s);

    // 2. Cortical radial thinning (strongest along diaphysis, preserves articular ends)
    const rScale = 1 - 0.36 * t * (0.28 + 0.72 * diaphysealWeight);
    const xThin = x0 * rScale;
    const zThin = z0 * rScale;

    // 3. Smooth shaft bowing along +X with gentle tangent-consistent section tilt
    if (b > 0) {
      const bowOffset = bowAmp * cosHalfPi;
      const slope = -((Math.PI * bowAmp) / Math.max(Lshort, 1e-4)) * Math.sin(0.5 * Math.PI * xi);
      const rawTilt = Math.atan(slope);
      const tilt = Math.max(-maxTilt, Math.min(maxTilt, rawTilt));
      const cosT = Math.cos(tilt);
      const sinT = Math.sin(tilt);

      outPositions[i] = bowOffset + xThin * cosT;
      outPositions[i + 1] = yShort - xThin * sinT;
      outPositions[i + 2] = zThin;
    } else {
      outPositions[i] = xThin;
      outPositions[i + 1] = yShort;
      outPositions[i + 2] = zThin;
    }
  }
}

/**
 * Estimate baseline morphometrics directly from an uploaded custom STL/OBJ mesh
 * when no matching row exists in skeletal_metrics.csv.
 */
export function estimateMetricsFromGeometry(geometry, bounds, boneId, boneName, ref) {
  const pos = geometry.getAttribute("position").array;
  const L_mm = bounds.extentY;
  const halfL = 0.5 * L_mm;

  // Collect vertices within midshaft band (|y| <= 0.12 * L)
  let rSum = 0;
  let rCount = 0;
  let rxMax = 0;
  let rzMax = 0;
  for (let i = 0; i < pos.length; i += 3) {
    if (Math.abs(pos[i + 1]) <= 0.14 * L_mm) {
      const x = pos[i];
      const z = pos[i + 2];
      rSum += Math.hypot(x, z);
      rxMax = Math.max(rxMax, Math.abs(x));
      rzMax = Math.max(rzMax, Math.abs(z));
      rCount++;
    }
  }
  const rx = rCount > 10 ? rxMax : 0.5 * bounds.extentX;
  const rz = rCount > 10 ? rzMax : 0.5 * bounds.extentZ;
  const rMean = rCount > 10 ? rSum / rCount : 0.5 * (rx + rz);

  // Assume representative cortical wall (k = r_in/r_out = 0.55 for hollow long bone)
  const k = L_mm / Math.max(2 * rMean, 1e-3) > 3.0 ? 0.55 : 0.15;
  const aSemi = Math.max(1.0, rx);
  const bSemi = Math.max(1.0, rz);
  const A_mm2 = Math.PI * aSemi * bSemi * (1 - k * k);
  const I1 = (Math.PI / 4) * aSemi * (bSemi ** 3) * (1 - k ** 4);
  const I2 = (Math.PI / 4) * (aSemi ** 3) * bSemi * (1 - k ** 4);
  const I_min_mm4 = Math.min(I1, I2);
  const I_max_mm4 = Math.max(I1, I2);
  const I_mm4 = 0.5 * (I_min_mm4 + I_max_mm4);
  const r_g_mm = Math.sqrt(I_mm4 / A_mm2);
  const slenderness = L_mm / r_g_mm;

  const activeRef = ref || {
    lambda_ref: 4.5,
    I_over_A2_ref: 0.08,
    A_over_L2_ref: 0.5,
    I_over_L4_ref: 0.02,
  };

  const SMI = slenderness / activeRef.lambda_ref;
  const SSI = 1.0 / SMI;

  return {
    bone_id: boneId,
    bone_name: boneName,
    region: "custom",
    is_axial_ref: false,
    mesh_file: `custom/${boneId}`,
    L_mm,
    A_mm2,
    I_mm4,
    I_min_mm4,
    I_max_mm4,
    r_g_mm,
    slenderness,
    SMI,
    SSI,
    HBCSR: (I_mm4 / (A_mm2 * A_mm2)) / activeRef.I_over_A2_ref,
    HBCSR_axial: (A_mm2 / (L_mm * L_mm)) / activeRef.A_over_L2_ref,
    HBCSR_flexural: (I_mm4 / (L_mm ** 4)) / activeRef.I_over_L4_ref,
    cortical_ratio: 1 - k * k,
  };
}

/**
 * Perceptually crisp multi-stop color gradient definitions for SMI, SSI, and HBCSR.
 */
export const METRIC_CONFIG = {
  SMI: {
    key: "SMI",
    title: "Skeletal Mobility Index (SMI)",
    formula: "λ / λ_ref (log scale)",
    useLogScale: true,
    lowDesc: "Axial Stability (Low SMI)",
    highDesc: "Appendicular Mobility (High SMI)",
    stops: [
      { t: 0.0, rgb: [37, 99, 235] },   // Cobalt Blue
      { t: 0.25, rgb: [6, 182, 212] },  // Cyan
      { t: 0.5, rgb: [16, 185, 129] },  // Emerald
      { t: 0.75, rgb: [245, 158, 11] }, // Amber
      { t: 1.0, rgb: [244, 63, 94] },   // Coral Crimson
    ],
  },
  SSI: {
    key: "SSI",
    title: "Skeletal Stability Index (SSI)",
    formula: "1 / SMI (log scale)",
    useLogScale: true,
    lowDesc: "Lower Axial Stability",
    highDesc: "High Axial Stability",
    stops: [
      { t: 0.0, rgb: [244, 63, 94] },   // Coral
      { t: 0.25, rgb: [245, 158, 11] }, // Amber
      { t: 0.5, rgb: [16, 185, 129] },  // Emerald
      { t: 0.75, rgb: [6, 182, 212] },  // Cyan
      { t: 1.0, rgb: [37, 99, 235] },   // Cobalt Blue
    ],
  },
  HBCSR: {
    key: "HBCSR",
    title: "Comparative Structural Ratio (HBCSR)",
    formula: "(I/A²) / (I_ref/A_ref²)",
    useLogScale: false,
    lowDesc: "Compact Section",
    highDesc: "Hollow Flexural Efficiency",
    stops: [
      { t: 0.0, rgb: [99, 102, 241] },  // Indigo
      { t: 0.3, rgb: [56, 189, 248] },  // Sky Cyan
      { t: 0.55, rgb: [20, 184, 166] }, // Teal
      { t: 0.8, rgb: [250, 204, 21] },  // Gold
      { t: 1.0, rgb: [249, 115, 22] },  // Vivid Orange
    ],
  },
};

/**
 * Normalize a metric value into [0, 1] using logarithmic scaling for multiplicative
 * ratios (SMI, SSI) and linear scaling for HBCSR.
 */
export function normalizeMetricValue(metricKey, val, minVal, maxVal) {
  const cfg = METRIC_CONFIG[metricKey] || METRIC_CONFIG.SMI;
  if (cfg.useLogScale && minVal > 0 && maxVal > 0 && val > 0) {
    const lo = Math.log(minVal);
    const hi = Math.log(maxVal);
    return Math.max(0, Math.min(1, (Math.log(val) - lo) / Math.max(hi - lo, 1e-6)));
  }
  return Math.max(0, Math.min(1, (val - minVal) / Math.max(maxVal - minVal, 1e-6)));
}

/**
 * Sample an RGB triple [r, g, b] in [0..255] and CSS hex color for normalized t in [0, 1].
 */
export function sampleMetricColor(metricKey, tRaw) {
  const cfg = METRIC_CONFIG[metricKey] || METRIC_CONFIG.SMI;
  const t = Math.max(0, Math.min(1, tRaw));
  const stops = cfg.stops;

  for (let i = 0; i < stops.length - 1; i++) {
    const a = stops[i];
    const b = stops[i + 1];
    if (t >= a.t && t <= b.t) {
      const u = (t - a.t) / Math.max(b.t - a.t, 1e-6);
      const r = Math.round(a.rgb[0] + (b.rgb[0] - a.rgb[0]) * u);
      const g = Math.round(a.rgb[1] + (b.rgb[1] - a.rgb[1]) * u);
      const bl = Math.round(a.rgb[2] + (b.rgb[2] - a.rgb[2]) * u);
      return {
        rgb: [r, g, bl],
        hex: `#${r.toString(16).padStart(2, "0")}${g.toString(16).padStart(2, "0")}${bl.toString(16).padStart(2, "0")}`,
        hexInt: (r << 16) | (g << 8) | bl,
      };
    }
  }
  const last = stops[stops.length - 1].rgb;
  return {
    rgb: last,
    hex: `#${last[0].toString(16).padStart(2, "0")}${last[1].toString(16).padStart(2, "0")}${last[2].toString(16).padStart(2, "0")}`,
    hexInt: (last[0] << 16) | (last[1] << 8) | last[2],
  };
}

/**
 * Build CSS linear-gradient string for a given metric key.
 */
export function buildCSSGradient(metricKey) {
  const cfg = METRIC_CONFIG[metricKey] || METRIC_CONFIG.SMI;
  const parts = cfg.stops.map(
    (s) => `rgb(${s.rgb[0]}, ${s.rgb[1]}, ${s.rgb[2]}) ${Math.round(s.t * 100)}%`
  );
  return `linear-gradient(90deg, ${parts.join(", ")})`;
}

/**
 * Escape a CSV cell if needed.
 */
function csvCell(val) {
  if (val === null || val === undefined) return "";
  if (typeof val === "number") {
    return Number.isFinite(val) ? String(val) : "";
  }
  const str = String(val);
  if (str.includes(",") || str.includes('"') || str.includes("\n")) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

/**
 * Export full CSV containing all baseline schema columns plus live deformity metadata.
 */
export function buildDeformedCSV(boneEntries) {
  const headers = [...SCHEMA_COLUMNS, ...DEFORMED_EXTRA_COLUMNS];
  const lines = [headers.join(",")];

  for (const entry of boneEntries) {
    const b = entry.baseline;
    const d = entry.deformed;
    const p = entry.deformity;

    const row = [
      b.bone_id,
      b.bone_name,
      b.region,
      b.is_axial_ref ? "True" : "False",
      b.mesh_file,
      b.L_mm,
      b.A_mm2,
      b.I_mm4,
      b.I_min_mm4,
      b.I_max_mm4,
      b.r_g_mm,
      b.slenderness,
      b.SMI,
      b.SSI,
      b.HBCSR,
      b.HBCSR_axial,
      b.HBCSR_flexural,
      b.cortical_ratio,
      p.bowingPct,
      p.shorteningPct,
      p.thinningPct,
      d.L_mm,
      d.A_mm2,
      d.I_mm4,
      d.SMI,
      d.SSI,
      d.HBCSR,
    ];
    lines.push(row.map(csvCell).join(","));
  }

  return lines.join("\n") + "\n";
}

/**
 * Format numeric values cleanly for scientific tables.
 */
export function formatMetric(val, digits = 3) {
  if (!Number.isFinite(val)) return "—";
  const abs = Math.abs(val);
  if (abs === 0) return (0).toFixed(digits);
  if (abs >= 100000) return val.toExponential(2);
  if (abs >= 1000) return val.toFixed(1);
  if (abs >= 100) return val.toFixed(2);
  if (abs < 0.001) return val.toExponential(2);
  return val.toFixed(digits);
}
