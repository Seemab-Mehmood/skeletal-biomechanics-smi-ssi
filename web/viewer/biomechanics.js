/**
 * biomechanics.js
 * Pure mathematical utilities for skeletal morphometrics, vertex-welded smooth shading,
 * PCA basis extraction, real-time osteological deformation, scientific color gradients,
 * multi-database validation CSV parsing, and AI dataset CSV export.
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
  "n_specimens",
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
 * Parse skeletal_metrics.csv or multi_database_validation.csv text into typed records.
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

    // Defensive derived fields if omitted by a custom CSV
    if (!record.r_g_mm && record.I_mm4 > 0 && record.A_mm2 > 0) {
      record.r_g_mm = Math.sqrt(record.I_mm4 / record.A_mm2);
    }
    if (!record.slenderness && record.L_mm > 0 && record.r_g_mm > 0) {
      record.slenderness = record.L_mm / record.r_g_mm;
    }
    if (!record.I_anisotropy && record.I_max_mm4 > 0 && record.I_min_mm4 > 0) {
      record.I_anisotropy = record.I_max_mm4 / record.I_min_mm4;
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
 * - "cortical_fraction": A_cortical / A_outer (solid = 1.0, hollow long bones ~0.35-0.78)
 * - "medullary_ratio": r_in / r_out (solid = 0.0, hollow ~0.5-0.8)
 */
export function inferCorticalConvention(rows) {
  const axial = rows.filter((r) => r.is_axial_ref);
  const appendicular = rows.filter((r) => !r.is_axial_ref);
  if (axial.length > 0 && appendicular.length > 0) {
    const meanAx = axial.reduce((s, r) => s + (r.cortical_ratio || 0), 0) / axial.length;
    const meanApp = appendicular.reduce((s, r) => s + (r.cortical_ratio || 0), 0) / appendicular.length;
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

  const baseAniso =
    baseline.I_anisotropy ||
    (baseline.I_min_mm4 > 0 ? baseline.I_max_mm4 / baseline.I_min_mm4 : 1.0);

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
      I_anisotropy: baseAniso,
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
  let k0;
  if (corticalConvention === "medullary_ratio") {
    k0 = Math.max(0, Math.min(0.92, rawKappa));
  } else {
    k0 = rawKappa >= 0.98 ? 0.05 : Math.sqrt(Math.max(0.01, 1 - rawKappa));
  }

  const wall0 = Math.max(0.08, 1 - k0);
  const wallNew = Math.max(0.05, wall0 * (1 - 0.85 * t));
  const kNew = Math.min(0.95, 1 - wallNew);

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
  const I_anisotropy = I_max_mm4 / Math.max(I_min_mm4, 1e-12);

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

  const bowingAngleDeg = (2 * Math.atan(0.7 * b) * 180) / Math.PI;

  return {
    L_mm,
    A_mm2,
    I_mm4,
    I_min_mm4,
    I_max_mm4,
    I_anisotropy,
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
 * Weld coincident vertices in a raw STL/OBJ triangle-soup BufferGeometry into a
 * shared-vertex indexed BufferGeometry, then compute smooth vertex normals.
 * Dramatically improves shading quality on real anatomical meshes AND speeds up
 * real-time slider deformation ~6x.
 */
export function weldBufferGeometry(rawGeometry, THREE, precision = 10000) {
  const srcPos = rawGeometry.getAttribute("position");
  const srcIndex = rawGeometry.getIndex();
  const srcArr = srcPos.array;
  const totalRefs = srcIndex ? srcIndex.count : srcPos.count;

  const vertMap = new Map();
  const uniqueCoords = [];
  const indices = new Uint32Array(totalRefs);
  let uniqueCount = 0;

  for (let i = 0; i < totalRefs; i++) {
    const vi = srcIndex ? srcIndex.getX(i) : i;
    const j = vi * 3;
    const x = srcArr[j];
    const y = srcArr[j + 1];
    const z = srcArr[j + 2];

    const kx = Math.round(x * precision);
    const ky = Math.round(y * precision);
    const kz = Math.round(z * precision);
    const key = `${kx}_${ky}_${kz}`;

    let mapped = vertMap.get(key);
    if (mapped === undefined) {
      mapped = uniqueCount++;
      vertMap.set(key, mapped);
      uniqueCoords.push(x, y, z);
    }
    indices[i] = mapped;
  }

  const welded = new THREE.BufferGeometry();
  welded.setAttribute("position", new THREE.BufferAttribute(new Float32Array(uniqueCoords), 3));
  welded.setIndex(new THREE.BufferAttribute(indices, 1));
  welded.computeVertexNormals();
  welded.computeBoundingBox();
  welded.computeBoundingSphere();
  return welded;
}

/**
 * Compute right-handed PCA basis (pc1, pc2, pc3) and local bounding extents
 * WITHOUT mutating vertex positions (preserves real anatomical MRI orientation!).
 *   pc1: principal longitudinal shaft axis (deterministic sign preferring +Y/+Z/+X)
 *   pc2: primary transverse axis (bowing direction)
 *   pc3: secondary transverse axis
 */
export function computePCABasis(geometry) {
  const posAttr = geometry.getAttribute("position");
  const arr = posAttr.array;
  const count = posAttr.count;

  // Centroid & axis-aligned native bounds
  let cx = 0, cy = 0, cz = 0;
  let minAX = Infinity, maxAX = -Infinity;
  let minAY = Infinity, maxAY = -Infinity;
  let minAZ = Infinity, maxAZ = -Infinity;

  for (let i = 0; i < count; i++) {
    const j = i * 3;
    const x = arr[j];
    const y = arr[j + 1];
    const z = arr[j + 2];
    cx += x;
    cy += y;
    cz += z;
    if (x < minAX) minAX = x;
    if (x > maxAX) maxAX = x;
    if (y < minAY) minAY = y;
    if (y > maxAY) maxAY = y;
    if (z < minAZ) minAZ = z;
    if (z > maxAZ) maxAZ = z;
  }
  const invN = 1 / Math.max(1, count);
  cx *= invN;
  cy *= invN;
  cz *= invN;

  // Covariance matrix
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
  let pc1 = [...eig[0].vec];
  let pc2 = [...eig[1].vec];
  let pc3 = [...eig[2].vec];

  // Deterministic superior/anterior sign for pc1 so Comparative Lineup puts proximal end UP
  const absX = Math.abs(pc1[0]);
  const absY = Math.abs(pc1[1]);
  const absZ = Math.abs(pc1[2]);
  if ((absY >= absX && absY >= absZ && pc1[1] < 0) ||
      (absZ > absY && absZ >= absX && pc1[2] < 0) ||
      (absX > absY && absX > absZ && pc1[0] < 0)) {
    pc1 = [-pc1[0], -pc1[1], -pc1[2]];
  }

  // Prefer pc2 pointing anteriorly (+Z) or laterally (-X) for realistic bowing plane
  if (Math.abs(pc2[2]) >= Math.abs(pc2[0])) {
    if (pc2[2] < 0) pc2 = [-pc2[0], -pc2[1], -pc2[2]];
  } else if (pc2[0] > 0) {
    pc2 = [-pc2[0], -pc2[1], -pc2[2]];
  }

  // Enforce right-handed basis (X=pc2, Y=pc1, Z=pc3): cross(pc2, pc1) . pc3 > 0
  const crossX = pc2[1] * pc1[2] - pc2[2] * pc1[1];
  const crossY = pc2[2] * pc1[0] - pc2[0] * pc1[2];
  const crossZ = pc2[0] * pc1[1] - pc2[1] * pc1[0];
  if (crossX * pc3[0] + crossY * pc3[1] + crossZ * pc3[2] < 0) {
    pc3 = [-pc3[0], -pc3[1], -pc3[2]];
  }

  // Compute principal bounding extents along pc1, pc2, pc3
  let min1 = Infinity, max1 = -Infinity;
  let min2 = Infinity, max2 = -Infinity;
  let min3 = Infinity, max3 = -Infinity;

  for (let i = 0; i < count; i++) {
    const j = i * 3;
    const x = arr[j];
    const y = arr[j + 1];
    const z = arr[j + 2];
    const u1 = x * pc1[0] + y * pc1[1] + z * pc1[2];
    const u2 = x * pc2[0] + y * pc2[1] + z * pc2[2];
    const u3 = x * pc3[0] + y * pc3[1] + z * pc3[2];
    if (u1 < min1) min1 = u1;
    if (u1 > max1) max1 = u1;
    if (u2 < min2) min2 = u2;
    if (u2 > max2) max2 = u2;
    if (u3 < min3) min3 = u3;
    if (u3 > max3) max3 = u3;
  }

  return {
    pc1,
    pc2,
    pc3,
    mid1: 0.5 * (min1 + max1),
    mid2: 0.5 * (min2 + max2),
    mid3: 0.5 * (min3 + max3),
    extent1: Math.max(1e-3, max1 - min1),
    extent2: Math.max(1e-3, max2 - min2),
    extent3: Math.max(1e-3, max3 - min3),
    nativeBounds: {
      minX: minAX,
      maxX: maxAX,
      minY: minAY,
      maxY: maxAY,
      minZ: minAZ,
      maxZ: maxAZ,
      extentX: Math.max(1e-3, maxAX - minAX),
      extentY: Math.max(1e-3, maxAY - minAY),
      extentZ: Math.max(1e-3, maxAZ - minAZ),
    },
  };
}

/**
 * Legacy helper for custom uploaded STL/OBJ meshes without anatomical provenance:
 * centers and aligns geometry into canonical PCA frame (local +Y = PC1).
 */
export function canonicalizeGeometryPCA(geometry) {
  const basis = computePCABasis(geometry);
  const posAttr = geometry.getAttribute("position");
  const arr = posAttr.array;
  const count = posAttr.count;
  const { pc1, pc2, pc3, mid1, mid2, mid3 } = basis;

  const basePositions = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const j = i * 3;
    const x = arr[j];
    const y = arr[j + 1];
    const z = arr[j + 2];

    const lx = x * pc2[0] + y * pc2[1] + z * pc2[2] - mid2;
    const ly = x * pc1[0] + y * pc1[1] + z * pc1[2] - mid1;
    const lz = x * pc3[0] + y * pc3[1] + z * pc3[2] - mid3;

    basePositions[j] = lx;
    basePositions[j + 1] = ly;
    basePositions[j + 2] = lz;
    arr[j] = lx;
    arr[j + 1] = ly;
    arr[j + 2] = lz;
  }

  posAttr.needsUpdate = true;
  geometry.computeVertexNormals();
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();

  return {
    basePositions,
    pcaBasis: {
      pc1: [0, 1, 0],
      pc2: [1, 0, 0],
      pc3: [0, 0, 1],
      mid1: 0,
      mid2: 0,
      mid3: 0,
      extent1: basis.extent1,
      extent2: basis.extent2,
      extent3: basis.extent3,
      nativeBounds: {
        minX: -0.5 * basis.extent2,
        maxX: 0.5 * basis.extent2,
        minY: -0.5 * basis.extent1,
        maxY: 0.5 * basis.extent1,
        minZ: -0.5 * basis.extent3,
        maxZ: 0.5 * basis.extent3,
        extentX: basis.extent2,
        extentY: basis.extent1,
        extentZ: basis.extent3,
      },
    },
  };
}

/**
 * Apply real-time 3D vertex deformation non-destructively from basePositions
 * along the bone's true PCA principal axis frame (pc1 = shaft, pc2 = bow plane, pc3 = lateral),
 * preserving the bone's native anatomical coordinate frame!
 */
export function applyVertexDeformationInPCABasis(basePositions, pcaBasis, params, outPositions) {
  const b = Math.max(0, Math.min(40, Number(params.bowingPct) || 0)) / 100;
  const s = Math.max(0, Math.min(40, Number(params.shorteningPct) || 0)) / 100;
  const t = Math.max(0, Math.min(60, Number(params.thinningPct) || 0)) / 100;

  if (b === 0 && s === 0 && t === 0) {
    outPositions.set(basePositions);
    return;
  }

  const { pc1, pc2, pc3, mid1, mid2, mid3, extent1, extent2 } = pcaBasis;
  const L0 = extent1;
  const halfL = Math.max(1e-4, 0.5 * L0);
  const widthEst = Math.max(1e-4, extent2);
  const Lshort = L0 * (1 - s);
  const bowAmp = 0.35 * b * Lshort;
  const maxTilt = Math.min(0.40, (0.32 * Lshort) / widthEst);

  const p1x = pc1[0], p1y = pc1[1], p1z = pc1[2];
  const p2x = pc2[0], p2y = pc2[1], p2z = pc2[2];
  const p3x = pc3[0], p3y = pc3[1], p3z = pc3[2];

  for (let i = 0; i < basePositions.length; i += 3) {
    const x0 = basePositions[i];
    const y0 = basePositions[i + 1];
    const z0 = basePositions[i + 2];

    // Project into bone's principal axis frame
    const u1 = x0 * p1x + y0 * p1y + z0 * p1z - mid1; // longitudinal
    const u2 = x0 * p2x + y0 * p2y + z0 * p2z - mid2; // bowing transverse
    const u3 = x0 * p3x + y0 * p3y + z0 * p3z - mid3; // orthogonal transverse

    const xi = Math.max(-1, Math.min(1, u1 / halfL));
    const cosHalfPi = Math.cos(0.5 * Math.PI * xi);
    const diaphysealWeight = cosHalfPi * cosHalfPi;

    // 1. Shortening along PC1
    let d1 = u1 * (1 - s);

    // 2. Cortical radial thinning (strongest along diaphysis, preserves articular ends)
    const rScale = 1 - 0.36 * t * (0.28 + 0.72 * diaphysealWeight);
    let d2 = u2 * rScale;
    const d3 = u3 * rScale;

    // 3. Smooth shaft bowing along PC2 with tangent-consistent section tilt
    if (b > 0) {
      const bowOffset = bowAmp * cosHalfPi;
      const slope = -((Math.PI * bowAmp) / Math.max(Lshort, 1e-4)) * Math.sin(0.5 * Math.PI * xi);
      const rawTilt = Math.atan(slope);
      const tilt = Math.max(-maxTilt, Math.min(maxTilt, rawTilt));
      const cosT = Math.cos(tilt);
      const sinT = Math.sin(tilt);

      const newD2 = bowOffset + d2 * cosT;
      const newD1 = d1 - d2 * sinT;
      d2 = newD2;
      d1 = newD1;
    }

    // Reconstruct back into bone's anatomical local frame
    const q1 = d1 + mid1;
    const q2 = d2 + mid2;
    const q3 = d3 + mid3;

    outPositions[i] = q1 * p1x + q2 * p2x + q3 * p3x;
    outPositions[i + 1] = q1 * p1y + q2 * p2y + q3 * p3y;
    outPositions[i + 2] = q1 * p1z + q2 * p2z + q3 * p3z;
  }
}

/**
 * Estimate baseline morphometrics directly from an uploaded custom STL/OBJ mesh
 * when no matching row exists in skeletal_metrics.csv.
 */
export function estimateMetricsFromGeometry(geometry, pcaBasis, boneId, boneName, ref) {
  const pos = geometry.getAttribute("position").array;
  const L_mm = pcaBasis.extent1;
  const { pc1, pc2, pc3, mid1, mid2, mid3 } = pcaBasis;

  let rSum = 0;
  let rCount = 0;
  let r2Max = 0;
  let r3Max = 0;
  for (let i = 0; i < pos.length; i += 3) {
    const x = pos[i], y = pos[i + 1], z = pos[i + 2];
    const u1 = x * pc1[0] + y * pc1[1] + z * pc1[2] - mid1;
    if (Math.abs(u1) <= 0.14 * L_mm) {
      const u2 = x * pc2[0] + y * pc2[1] + z * pc2[2] - mid2;
      const u3 = x * pc3[0] + y * pc3[1] + z * pc3[2] - mid3;
      rSum += Math.hypot(u2, u3);
      r2Max = Math.max(r2Max, Math.abs(u2));
      r3Max = Math.max(r3Max, Math.abs(u3));
      rCount++;
    }
  }
  const rx = rCount > 10 ? r2Max : 0.5 * pcaBasis.extent2;
  const rz = rCount > 10 ? r3Max : 0.5 * pcaBasis.extent3;
  const rMean = rCount > 10 ? rSum / rCount : 0.5 * (rx + rz);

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
    lambda_ref: 6.0,
    I_over_A2_ref: 0.41,
    A_over_L2_ref: 0.067,
    I_over_L4_ref: 0.0019,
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
    I_anisotropy: I_max_mm4 / Math.max(I_min_mm4, 1e-12),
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
      { t: 0.0, rgb: [37, 99, 235] },
      { t: 0.25, rgb: [6, 182, 212] },
      { t: 0.5, rgb: [16, 185, 129] },
      { t: 0.75, rgb: [245, 158, 11] },
      { t: 1.0, rgb: [244, 63, 94] },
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
      { t: 0.0, rgb: [244, 63, 94] },
      { t: 0.25, rgb: [245, 158, 11] },
      { t: 0.5, rgb: [16, 185, 129] },
      { t: 0.75, rgb: [6, 182, 212] },
      { t: 1.0, rgb: [37, 99, 235] },
    ],
  },
  HBCSR: {
    key: "HBCSR",
    title: "Comparative Structural Ratio (HBCSR)",
    formula: "(I/A²) / (I_ref/A_ref²)",
    useLogScale: false,
    lowDesc: "Compact Section",
    highDesc: "High Structural Ratio",
    stops: [
      { t: 0.0, rgb: [99, 102, 241] },
      { t: 0.3, rgb: [56, 189, 248] },
      { t: 0.55, rgb: [20, 184, 166] },
      { t: 0.8, rgb: [250, 204, 21] },
      { t: 1.0, rgb: [249, 115, 22] },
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
