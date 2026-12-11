/**
 * app.js
 * Interactive 3D Three.js Computational Skeletal Biomechanics Viewer (Phase 3)
 * Renders real BodyParts3D MRI anatomical human bone meshes with welded smooth
 * vertex normals, exact MRI articulation, real-time shaft-aligned osteological
 * deformity synthesis, multi-database / Published Human CT literature benchmarks,
 * and STL/OBJ/CSV dataset exports — 100% locally with zero CDN dependencies.
 */

import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { STLLoader } from "./vendor/STLLoader.js";
import { OBJLoader } from "./vendor/OBJLoader.js";
import { STLExporter } from "./vendor/STLExporter.js";
import { OBJExporter } from "./vendor/OBJExporter.js";
import {
  METRIC_CONFIG,
  applyVertexDeformationInPCABasis,
  buildCSSGradient,
  buildDeformedCSV,
  canonicalizeGeometryPCA,
  computeAxialReference,
  computeDeformedMetrics,
  computePCABasis,
  estimateMetricsFromGeometry,
  formatMetric,
  inferCorticalConvention,
  normalizeMetricValue,
  parseMetricsCSV,
  sampleMetricColor,
  weldBufferGeometry,
} from "./biomechanics.js";

const DEFAULT_CSV_URL = "../../data/skeletal_metrics.csv";
const PROVENANCE_JSON_URL = "../../data/database_provenance.json";
const VALIDATION_CSV_URL = "../../data/multi_database_validation.csv";
const SUMMARY_STATS_URL = "../../data/validation_summary_stats.json";

// Fallback anatomical poses (mm) if a custom CSV is loaded without database_provenance.json
const FALLBACK_ANATOMICAL_POSES = {
  cervical_c4: [0, 710, 14],
  thoracic_t7: [-1, 510, -23],
  lumbar_l3: [0, 275, 17],
  sacrum: [2, 141, -8],
  sternum: [0, 535, 109],
  rib_vii: [-76, 468, 34],
  clavicle: [-80, 626, 39],
  scapula: [-113, 558, -14],
  pelvis_ilium: [-67, 140, 25],
  humerus: [-190, 470, 14],
  radius: [-250, 208, 32],
  ulna: [-222, 216, 22],
  metacarpal_iii: [-262, 40, 66],
  femur: [-88, -100, 20],
  tibia: [-76, -490, 12],
  fibula: [-109, -507, -2],
  metatarsal_i: [-73, -700, 91],
};

// Non-tubular bones that remain in upright anatomical orientation during Comparative Lineup
const UPRIGHT_LINEUP_BONES = new Set([
  "cervical_c4",
  "thoracic_t7",
  "lumbar_l3",
  "sacrum",
  "scapula",
  "pelvis_ilium",
]);

const REGION_ORDER = {
  axial: 0,
  girdle: 1,
  upper_limb: 2,
  lower_limb: 3,
  custom: 4,
};

const REGION_LABELS = {
  axial: "Axial",
  girdle: "Girdle",
  upper_limb: "Upper Limb",
  lower_limb: "Lower Limb",
  custom: "Custom",
};

const COHORT_DISPLAY = {
  BodyParts3D_CT_Cortical: { label: "BodyParts3D (CT)", color: "#38bdf8", order: 0 },
  Published_Human_CT_Lit: { label: "Human CT Lit", color: "#10b981", order: 1, isLit: true },
  OpenSim_NMBL_CT_Cortical: { label: "OpenSim NMBL (CT)", color: "#a78bfa", order: 2 },
  Imperial_ICL_35_MR_CT_Cortical: { label: "Imperial MR (CT)", color: "#f59e0b", order: 3 },
  BodyParts3D_Subperiosteal: { label: "BodyParts3D (Subperi)", color: "#60a5fa", order: 4 },
  OpenSim_NMBL_Subperiosteal: { label: "OpenSim (Subperi)", color: "#818cf8", order: 5 },
  Imperial_ICL_35_MR_Subperiosteal: { label: "Imperial MR (Subperi)", color: "#fbbf24", order: 6 },
  VerSe_BP3D_Remeshed: { label: "VerSe Remeshed", color: "#fb7185", order: 7 },
};

const CLINICAL_PRESETS = {
  healthy: { bowingPct: 0, shorteningPct: 0, thinningPct: 0 },
  rickets: { bowingPct: 28, shorteningPct: 10, thinningPct: 20 },
  osteoporosis: { bowingPct: 8, shorteningPct: 4, thinningPct: 48 },
  dysplasia: { bowingPct: 6, shorteningPct: 30, thinningPct: 12 },
};

const METRIC_TABLE_SPEC = [
  { key: "L_mm", label: "L_mm", unit: "mm", digits: 2 },
  { key: "A_mm2", label: "A_mm2", unit: "mm²", digits: 2 },
  { key: "I_mm4", label: "I_mm4", unit: "mm⁴", digits: 1 },
  { key: "I_min_mm4", label: "I_min_mm4", unit: "mm⁴", digits: 1 },
  { key: "I_max_mm4", label: "I_max_mm4", unit: "mm⁴", digits: 1 },
  { key: "I_anisotropy", label: "I_max / I_min", unit: "×", digits: 2 },
  { key: "r_g_mm", label: "r_g_mm", unit: "mm", digits: 3 },
  { key: "slenderness", label: "slenderness", unit: "λ", digits: 3 },
  { key: "SMI", label: "SMI", unit: "—", digits: 4 },
  { key: "SSI", label: "SSI", unit: "—", digits: 4 },
  { key: "SMI_SSI_product", label: "SMI * SSI", unit: "≡1", digits: 6, isInvariant: true },
  { key: "HBCSR", label: "HBCSR", unit: "—", digits: 4 },
  { key: "HBCSR_axial", label: "HBCSR_axial", unit: "—", digits: 4 },
  { key: "HBCSR_flexural", label: "HBCSR_flexural", unit: "—", digits: 4 },
  { key: "cortical_ratio", label: "cortical_ratio", unit: "%CA", digits: 3 },
];

// DOM References
const dom = {
  canvas: document.getElementById("viewport-canvas"),
  viewportWrap: document.getElementById("viewport-wrap"),
  loadingOverlay: document.getElementById("loading-overlay"),
  loadingMessage: document.getElementById("loading-message"),
  dropOverlay: document.getElementById("drop-overlay"),
  fileInput: document.getElementById("file-input"),
  btnUploadFiles: document.getElementById("btn-upload-files"),
  btnFocusSelected: document.getElementById("btn-focus-selected"),
  btnFocusInline: document.getElementById("btn-focus-inline"),
  btnResetCamera: document.getElementById("btn-reset-camera"),
  btnWireframe: document.getElementById("btn-wireframe"),
  viewModeSwitch: document.getElementById("view-mode-switch"),
  corticalModeSwitch: document.getElementById("cortical-mode-switch"),
  colorModeSwitch: document.getElementById("color-mode-switch"),
  regionFilterBar: document.getElementById("region-filter-bar"),
  boneList: document.getElementById("bone-list"),
  listCountBadge: document.getElementById("list-count-badge"),
  statBoneCount: document.getElementById("stat-bone-count"),
  statLambdaRef: document.getElementById("stat-lambda-ref"),
  statReciprocityErr: document.getElementById("stat-reciprocity-err"),
  hudModeText: document.getElementById("hud-mode-text"),
  hoverTooltip: document.getElementById("hover-tooltip"),
  viewportDeformBadge: document.getElementById("viewport-deform-badge"),
  colorbarTitle: document.getElementById("colorbar-title"),
  colorbarFormula: document.getElementById("colorbar-formula"),
  colorbarGradient: document.getElementById("colorbar-gradient"),
  colorbarRefMarker: document.getElementById("colorbar-ref-marker"),
  colorbarSelectedMarker: document.getElementById("colorbar-selected-marker"),
  colorbarMin: document.getElementById("colorbar-min"),
  colorbarMid: document.getElementById("colorbar-mid"),
  colorbarMax: document.getElementById("colorbar-max"),
  colorbarLowDesc: document.getElementById("colorbar-low-desc"),
  colorbarHighDesc: document.getElementById("colorbar-high-desc"),
  inspBoneName: document.getElementById("insp-bone-name"),
  inspBoneId: document.getElementById("insp-bone-id"),
  inspRegion: document.getElementById("insp-region"),
  inspAxialBadge: document.getElementById("insp-axial-badge"),
  provFma: document.getElementById("prov-fma"),
  provSource: document.getElementById("prov-source"),
  provFaces: document.getElementById("prov-faces"),
  provAnisotropy: document.getElementById("prov-anisotropy"),
  kpiSmi: document.getElementById("kpi-smi"),
  kpiSmiDelta: document.getElementById("kpi-smi-delta"),
  kpiSsi: document.getElementById("kpi-ssi"),
  kpiSsiDelta: document.getElementById("kpi-ssi-delta"),
  kpiProduct: document.getElementById("kpi-product"),
  kpiProductCheck: document.getElementById("kpi-product-check"),
  kpiHbcsr: document.getElementById("kpi-hbcsr"),
  kpiHbcsrDelta: document.getElementById("kpi-hbcsr-delta"),
  metricsTbody: document.getElementById("metrics-tbody"),
  benchmarkCard: document.getElementById("benchmark-card"),
  benchmarkConcordance: document.getElementById("benchmark-concordance"),
  benchmarkCountBadge: document.getElementById("benchmark-count-badge"),
  benchmarkTbody: document.getElementById("benchmark-tbody"),
  ctProfileNote: document.getElementById("ct-profile-note"),
  deformScopeSwitch: document.getElementById("deform-scope-switch"),
  sliderBowing: document.getElementById("slider-bowing"),
  sliderShortening: document.getElementById("slider-shortening"),
  sliderThinning: document.getElementById("slider-thinning"),
  valBowing: document.getElementById("val-bowing"),
  valShortening: document.getElementById("val-shortening"),
  valThinning: document.getElementById("val-thinning"),
  btnResetSelected: document.getElementById("btn-reset-selected"),
  btnResetAll: document.getElementById("btn-reset-all"),
  exportScopeSwitch: document.getElementById("export-scope-switch"),
  btnExportStl: document.getElementById("btn-export-stl"),
  btnExportObj: document.getElementById("btn-export-obj"),
  btnExportCsv: document.getElementById("btn-export-csv"),
  exportStatus: document.getElementById("export-status"),
};

// Application State
const state = {
  bones: [],
  boneById: new Map(),
  primaryCsvRows: new Map(), // bone_id -> original skeletal_metrics.csv row
  provenance: null,
  validationRows: [],
  validationByBone: new Map(), // bone_id -> Array<validationRow>
  summaryStats: null,
  axialRef: null,
  corticalConvention: "cortical_fraction",
  corticalMode: "ct_cortical", // "ct_cortical" | "subperiosteal"
  selectedBoneId: null,
  hoveredBoneId: null,
  viewMode: "anatomical", // "anatomical" | "lineup"
  colorMode: "SMI", // "SMI" | "SSI" | "HBCSR"
  regionFilter: "all",
  deformScope: "selected", // "selected" | "all"
  exportScope: "selected", // "selected" | "scene"
  wireframe: false,
  colorDomain: { min: 0.8, max: 16.9 },
  ready: false,
  lastExport: null,
};

// Three.js Globals
let renderer;
let scene;
let camera;
let controls;
let bonesGroup;
let floorGrid;
let midlineGuide;
let selectionBoxHelper = null;

const stlLoader = new STLLoader();
const objLoader = new OBJLoader();
const stlExporter = new STLExporter();
const objExporter = new OBJExporter();
const raycaster = new THREE.Raycaster();
const pointerNDC = new THREE.Vector2();

const cameraAnim = {
  active: false,
  targetPos: new THREE.Vector3(),
  targetLook: new THREE.Vector3(),
};

let pointerDownPos = { x: 0, y: 0 };

/**
 * Initialize Three.js WebGLRenderer, scene, balanced anatomical studio lighting, and controls.
 */
function initThree() {
  renderer = new THREE.WebGLRenderer({
    canvas: dom.canvas,
    antialias: true,
    alpha: false,
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(0x070d19, 1);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x070d19);

  camera = new THREE.PerspectiveCamera(38, 1, 1, 15000);
  camera.position.set(-420, 120, 2100);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 40;
  controls.maxDistance = 6500;
  controls.addEventListener("start", () => {
    cameraAnim.active = false;
  });

  // High-definition osteology studio 4-light rig to bring out condyles, fossae, and processes
  const hemi = new THREE.HemisphereLight(0xf1f5f9, 0x1e293b, 0.95);
  scene.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xfffaf0, 1.55);
  keyLight.position.set(-650, 950, 1050);
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight(0x93c5fd, 0.78);
  fillLight.position.set(800, 320, 620);
  scene.add(fillLight);

  const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.72);
  rimLight.position.set(-120, 480, -1050);
  scene.add(rimLight);

  // Calibrated floor grid (100 mm squares)
  floorGrid = new THREE.GridHelper(2400, 24, 0x334155, 0x1e293b);
  floorGrid.position.y = -740;
  floorGrid.material.opacity = 0.42;
  floorGrid.material.transparent = true;
  scene.add(floorGrid);

  // Subtle vertical sagittal midline guide at x=0
  const axisGeo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(0, -730, 0),
    new THREE.Vector3(0, 760, 0),
  ]);
  const axisMat = new THREE.LineBasicMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.22,
  });
  midlineGuide = new THREE.Line(axisGeo, axisMat);
  scene.add(midlineGuide);

  bonesGroup = new THREE.Group();
  bonesGroup.name = "SkeletalAssembly";
  scene.add(bonesGroup);

  handleResize();
  const ro = new ResizeObserver(handleResize);
  ro.observe(dom.viewportWrap);
  window.addEventListener("resize", handleResize);

  animate();
}

function handleResize() {
  const rect = dom.viewportWrap.getBoundingClientRect();
  const width = Math.max(1, Math.floor(rect.width));
  const height = Math.max(1, Math.floor(rect.height));
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  renderer.setSize(width, height, false);
}

/**
 * Extract a clean single BufferGeometry from an STL BufferGeometry or OBJLoader Group.
 */
function extractMergedBufferGeometry(loaded) {
  if (loaded && loaded.isBufferGeometry) {
    return loaded.clone();
  }

  const arrays = [];
  let totalFloats = 0;

  loaded.traverse((child) => {
    if (child.isMesh && child.geometry) {
      child.updateMatrixWorld(true);
      const g = child.geometry.index ? child.geometry.toNonIndexed() : child.geometry.clone();
      g.applyMatrix4(child.matrixWorld);
      const pos = g.getAttribute("position");
      if (pos && pos.array && pos.array.length > 0) {
        arrays.push(pos.array);
        totalFloats += pos.array.length;
      }
      g.dispose();
    }
  });

  if (totalFloats === 0) {
    throw new Error("Loaded mesh contains no vertex positions.");
  }

  const merged = new Float32Array(totalFloats);
  let offset = 0;
  for (const arr of arrays) {
    merged.set(arr, offset);
    offset += arr.length;
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(merged, 3));
  return geometry;
}

/**
 * Load a mesh URL (.stl or .obj) into a raw BufferGeometry.
 */
async function loadMeshGeometryFromUrl(url) {
  const lower = url.toLowerCase();
  if (lower.endsWith(".obj")) {
    const objGroup = await objLoader.loadAsync(url);
    return extractMergedBufferGeometry(objGroup);
  }
  const geom = await stlLoader.loadAsync(url);
  return extractMergedBufferGeometry(geom);
}

/**
 * Fetch optional JSON/CSV enrichment files cleanly without throwing hard failures.
 */
async function fetchOptionalJson(url) {
  try {
    const resp = await fetch(url, { cache: "no-store" });
    if (!resp.ok) return null;
    return await resp.json();
  } catch {
    return null;
  }
}

async function fetchOptionalText(url) {
  try {
    const resp = await fetch(url, { cache: "no-store" });
    if (!resp.ok) return null;
    return await resp.text();
  } catch {
    return null;
  }
}

/**
 * Create a Three.js Mesh and managed bone entry with welded smooth normals.
 * Preserves native MRI anatomical orientation when provenance metadata is present;
 * otherwise aligns via canonical PCA for custom uploaded meshes.
 */
function createBoneEntry(baseline, rawGeometry, boneProvenance = null) {
  const geometry = weldBufferGeometry(rawGeometry, THREE, 10000);
  rawGeometry.dispose();

  const hasNativeMRI = Boolean(
    boneProvenance &&
      Array.isArray(boneProvenance.anatomical_world_pos_mm) &&
      boneProvenance.anatomical_world_pos_mm.length === 3
  );

  let basePositions;
  let pcaBasis;
  let anatomicalWorldPos = null;

  if (hasNativeMRI) {
    // Preserve exact BodyParts3D right-handed anatomical Y-up (+X=left, +Y=superior, +Z=anterior)
    basePositions = new Float32Array(geometry.getAttribute("position").array);
    pcaBasis = computePCABasis(geometry);
    anatomicalWorldPos = new THREE.Vector3(...boneProvenance.anatomical_world_pos_mm);
  } else {
    const canon = canonicalizeGeometryPCA(geometry);
    basePositions = canon.basePositions;
    pcaBasis = canon.pcaBasis;
    const fallbackPos = FALLBACK_ANATOMICAL_POSES[(baseline.bone_id || "").toLowerCase()];
    if (fallbackPos) {
      anatomicalWorldPos = new THREE.Vector3(...fallbackPos);
    }
  }

  const faceCount = geometry.index
    ? Math.floor(geometry.index.count / 3)
    : Math.floor(geometry.getAttribute("position").count / 3);

  const material = new THREE.MeshStandardMaterial({
    color: 0x38bdf8,
    roughness: 0.46,
    metalness: 0.05,
    emissive: 0x000000,
    emissiveIntensity: 0.0,
    wireframe: state.wireframe,
    flatShading: false,
    side: THREE.DoubleSide,
  });

  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = baseline.bone_id;
  mesh.userData.boneId = baseline.bone_id;

  const deformity = { bowingPct: 0, shorteningPct: 0, thinningPct: 0 };
  const deformed = computeDeformedMetrics(
    baseline,
    deformity,
    state.axialRef,
    state.corticalConvention
  );

  return {
    id: baseline.bone_id,
    baseline,
    deformity,
    deformed,
    mesh,
    geometry,
    material,
    basePositions,
    pcaBasis,
    hasNativeMRI,
    anatomicalWorldPos,
    provenance: boneProvenance,
    faceCount,
    targetPosition: new THREE.Vector3(),
    targetQuaternion: new THREE.Quaternion(),
    colorHex: "#38bdf8",
  };
}

/**
 * Compute target transforms for all bones in the active viewMode ("anatomical" | "lineup").
 */
function computeLayoutTransforms(snapImmediately = false) {
  if (state.bones.length === 0) return;

  if (state.viewMode === "anatomical") {
    let customIdx = 0;
    const identityQuat = new THREE.Quaternion();

    for (const entry of state.bones) {
      if (entry.anatomicalWorldPos) {
        entry.targetPosition.copy(entry.anatomicalWorldPos);
        entry.targetQuaternion.copy(identityQuat);
      } else {
        // Place custom uploaded meshes neatly on the anatomical left (+X) side
        entry.targetPosition.set(160 + customIdx * 115, 120, 0);
        entry.targetQuaternion.copy(identityQuat);
        customIdx++;
      }
    }

    const tmpBox = computeTargetAssemblyBounds();
    floorGrid.position.y = tmpBox.min.y - 16;
    midlineGuide.visible = true;
  } else {
    // Comparative Lineup: sorted by region then descending length, standing upright on y = 0
    const ordered = [...state.bones].sort((a, b) => {
      const ra = REGION_ORDER[a.baseline.region] ?? 9;
      const rb = REGION_ORDER[b.baseline.region] ?? 9;
      if (ra !== rb) return ra - rb;
      return b.baseline.L_mm - a.baseline.L_mm;
    });

    const upVec = new THREE.Vector3(0, 1, 0);
    const gap = 46;
    const layouts = ordered.map((entry) => {
      const id = (entry.id || "").toLowerCase();
      const quat = new THREE.Quaternion();
      if (!UPRIGHT_LINEUP_BONES.has(id) && entry.hasNativeMRI) {
        const pc1Vec = new THREE.Vector3(...entry.pcaBasis.pc1).normalize();
        quat.setFromUnitVectors(pc1Vec, upVec);
      }

      // Compute rotated bounding box for exact ground contact and horizontal spacing
      const nb = entry.pcaBasis.nativeBounds;
      const box = new THREE.Box3();
      const corner = new THREE.Vector3();
      const scaleY = entry.hasNativeMRI ? 1.0 : 1 - entry.deformity.shorteningPct / 100;
      for (const x of [nb.minX, nb.maxX]) {
        for (const y of [nb.minY * scaleY, nb.maxY * scaleY]) {
          for (const z of [nb.minZ, nb.maxZ]) {
            corner.set(x, y, z).applyQuaternion(quat);
            box.expandByPoint(corner);
          }
        }
      }
      const size = box.getSize(new THREE.Vector3());
      return {
        entry,
        quat,
        width: Math.max(size.x, 32),
        minY: box.min.y,
      };
    });

    const totalWidth =
      layouts.reduce((s, item) => s + item.width, 0) + gap * Math.max(0, layouts.length - 1);
    let cursorX = -0.5 * totalWidth;

    for (const item of layouts) {
      item.entry.targetPosition.set(cursorX + 0.5 * item.width, -item.minY, 0);
      item.entry.targetQuaternion.copy(item.quat);
      cursorX += item.width + gap;
    }

    floorGrid.position.y = -2;
    midlineGuide.visible = false;
  }

  if (snapImmediately) {
    for (const entry of state.bones) {
      entry.mesh.position.copy(entry.targetPosition);
      entry.mesh.quaternion.copy(entry.targetQuaternion);
      entry.mesh.updateMatrixWorld(true);
    }
  }
}

/**
 * Compute world-space bounding box of all bones at their target layout transforms.
 */
function computeTargetAssemblyBounds() {
  const box = new THREE.Box3();
  const corner = new THREE.Vector3();

  for (const entry of state.bones) {
    const nb = entry.pcaBasis.nativeBounds;
    for (const x of [nb.minX, nb.maxX]) {
      for (const y of [nb.minY, nb.maxY]) {
        for (const z of [nb.minZ, nb.maxZ]) {
          corner.set(x, y, z).applyQuaternion(entry.targetQuaternion).add(entry.targetPosition);
          box.expandByPoint(corner);
        }
      }
    }
  }

  if (box.isEmpty()) {
    box.set(new THREE.Vector3(-200, -200, -200), new THREE.Vector3(200, 200, 200));
  }
  return box;
}

/**
 * Smoothly frame the entire skeletal assembly in the viewport.
 */
function frameFullScene(immediate = false) {
  const box = computeTargetAssemblyBounds();
  const center = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3());
  const maxDim = Math.max(size.x, size.y, size.z, 200);
  const fovRad = THREE.MathUtils.degToRad(camera.fov);
  const aspect = Math.max(camera.aspect, 0.55);

  const distY = (size.y * 0.54) / Math.tan(fovRad * 0.5);
  const distX = (size.x * 0.58) / (Math.tan(fovRad * 0.5) * aspect);
  const dist = Math.max(distY, distX, maxDim * 0.88) * 1.14;

  // Slight 3/4 anterior-right anatomical vantage showcases ribcage depth, spinal S-curve & limbs
  const offset =
    state.viewMode === "anatomical"
      ? new THREE.Vector3(-dist * 0.22, dist * 0.05, dist * 0.97)
      : new THREE.Vector3(0, dist * 0.14, dist * 0.92);

  const nextPos = center.clone().add(offset);
  if (immediate) {
    camera.position.copy(nextPos);
    controls.target.copy(center);
    controls.update();
    cameraAnim.active = false;
  } else {
    cameraAnim.targetPos.copy(nextPos);
    cameraAnim.targetLook.copy(center);
    cameraAnim.active = true;
  }
}

/**
 * Smoothly focus the camera on the currently selected bone.
 */
function focusSelectedBone() {
  const entry = state.boneById.get(state.selectedBoneId);
  if (!entry) return;

  const center = entry.targetPosition.clone();
  const nb = entry.pcaBasis.nativeBounds;
  const radius = Math.max(nb.extentX, nb.extentY, nb.extentZ) * 0.58;
  const fovRad = THREE.MathUtils.degToRad(camera.fov);
  const dist = Math.max(88, (radius * 1.6) / Math.tan(fovRad * 0.5));

  cameraAnim.targetLook.copy(center);
  cameraAnim.targetPos.copy(center).add(new THREE.Vector3(-dist * 0.36, dist * 0.14, dist * 0.92));
  cameraAnim.active = true;
}

/**
 * Update dynamic color gradient scale across all bones for the active metric (SMI/SSI/HBCSR).
 */
function updateBoneColorsAndLegend() {
  if (state.bones.length === 0) return;

  const metricKey = state.colorMode;
  const cfg = METRIC_CONFIG[metricKey] || METRIC_CONFIG.SMI;
  const values = state.bones.map((b) => b.deformed[metricKey]).filter(Number.isFinite);

  let minVal = Math.min(...values, 1.0);
  let maxVal = Math.max(...values, 1.0);
  if (maxVal - minVal < 1e-4) {
    minVal = Math.max(0, minVal - 0.5);
    maxVal = maxVal + 0.5;
  }
  state.colorDomain = { min: minVal, max: maxVal };

  for (const entry of state.bones) {
    const val = entry.deformed[metricKey];
    const t = normalizeMetricValue(metricKey, val, minVal, maxVal);
    const sampled = sampleMetricColor(metricKey, t);
    entry.colorHex = sampled.hex;
    entry.material.color.setHex(sampled.hexInt);

    const isSelected = entry.id === state.selectedBoneId;
    const isHovered = entry.id === state.hoveredBoneId;
    if (isSelected) {
      entry.material.emissive.setHex(sampled.hexInt);
      entry.material.emissiveIntensity = 0.28;
      entry.material.roughness = 0.32;
    } else if (isHovered) {
      entry.material.emissive.setHex(0x38bdf8);
      entry.material.emissiveIntensity = 0.22;
      entry.material.roughness = 0.38;
    } else {
      entry.material.emissive.setHex(0x000000);
      entry.material.emissiveIntensity = 0.0;
      entry.material.roughness = 0.46;
    }
  }

  updateSelectionBox();

  // Update floating Colorbar Legend
  dom.colorbarTitle.textContent = cfg.title;
  dom.colorbarFormula.textContent = cfg.formula;
  dom.colorbarGradient.style.background = buildCSSGradient(metricKey);
  dom.colorbarMin.textContent = formatMetric(minVal, 2);
  dom.colorbarMax.textContent = formatMetric(maxVal, 2);
  dom.colorbarLowDesc.textContent = cfg.lowDesc;
  dom.colorbarHighDesc.textContent = cfg.highDesc;

  const refFrac = normalizeMetricValue(metricKey, 1.0, minVal, maxVal);
  dom.colorbarRefMarker.style.left = `${(refFrac * 100).toFixed(1)}%`;
  const midVal =
    cfg.useLogScale && minVal > 0 && maxVal > 0
      ? Math.sqrt(minVal * maxVal)
      : 0.5 * (minVal + maxVal);
  dom.colorbarMid.textContent = `ref 1.0 · mid ${formatMetric(midVal, 2)}`;

  const selected = state.boneById.get(state.selectedBoneId);
  if (selected) {
    const selVal = selected.deformed[metricKey];
    const selFrac = normalizeMetricValue(metricKey, selVal, minVal, maxVal);
    dom.colorbarSelectedMarker.classList.remove("hidden");
    dom.colorbarSelectedMarker.style.left = `${(selFrac * 100).toFixed(1)}%`;
    dom.colorbarSelectedMarker.title = `${selected.baseline.bone_name}: ${formatMetric(selVal, 3)}`;
  } else {
    dom.colorbarSelectedMarker.classList.add("hidden");
  }

  const viewLabel = state.viewMode === "anatomical" ? "Anatomical MRI Atlas" : "Comparative Lineup";
  const modeLabel = state.corticalMode === "ct_cortical" ? "CT-Cortical" : "Subperiosteal";
  dom.hudModeText.textContent = `${viewLabel} · ${modeLabel} · ${metricKey}`;

  refreshBoneListValues();
}

/**
 * Maintain a crisp, non-obscuring 3D ROI bounding box indicator around the selected bone
 * so the real anatomical surface stays smooth and crisp.
 */
function updateSelectionBox() {
  if (selectionBoxHelper) {
    scene.remove(selectionBoxHelper);
    selectionBoxHelper.geometry.dispose();
    selectionBoxHelper.material.dispose();
    selectionBoxHelper = null;
  }

  const selected = state.boneById.get(state.selectedBoneId);
  if (!selected) return;

  selected.mesh.updateMatrixWorld(true);
  selectionBoxHelper = new THREE.BoxHelper(selected.mesh, 0x38bdf8);
  selectionBoxHelper.material.transparent = true;
  selectionBoxHelper.material.opacity = 0.42;
  selectionBoxHelper.raycast = () => {};
  scene.add(selectionBoxHelper);
}

/**
 * Update global summary stats in left panel.
 */
function updateGlobalStats() {
  dom.statBoneCount.textContent = String(state.bones.length);
  dom.statLambdaRef.textContent = state.axialRef ? formatMetric(state.axialRef.lambda_ref, 3) : "—";

  let maxErr = 0;
  let deformedCount = 0;
  for (const entry of state.bones) {
    const err = Math.abs(entry.deformed.SMI * entry.deformed.SSI - 1.0);
    if (err > maxErr) maxErr = err;
    if (entry.deformed.isDeformed) deformedCount++;
  }
  dom.statReciprocityErr.textContent = maxErr === 0 ? "0.00e+0" : maxErr.toExponential(2);

  if (deformedCount > 0) {
    dom.viewportDeformBadge.classList.remove("hidden");
    dom.viewportDeformBadge.textContent =
      deformedCount === 1 ? "Deformity Active · 1 Bone" : `Deformity Active · ${deformedCount} Bones`;
  } else {
    dom.viewportDeformBadge.classList.add("hidden");
  }
}

/**
 * Render clickable bone inventory sidebar filtered by region.
 */
function renderBoneList() {
  dom.boneList.innerHTML = "";

  const filtered = state.bones.filter(
    (b) => state.regionFilter === "all" || b.baseline.region === state.regionFilter
  );
  dom.listCountBadge.textContent = `${filtered.length} shown`;

  for (const entry of filtered) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "bone-item" + (entry.id === state.selectedBoneId ? " selected" : "");
    btn.dataset.boneId = entry.id;
    btn.dataset.testid = `bone-item-${entry.id}`;
    btn.setAttribute("role", "option");
    btn.setAttribute("aria-selected", entry.id === state.selectedBoneId ? "true" : "false");

    const regionLabel = REGION_LABELS[entry.baseline.region] || entry.baseline.region;
    const metricVal = formatMetric(entry.deformed[state.colorMode], 3);
    const refTag = entry.baseline.is_axial_ref ? `<span class="badge badge-ref">REF</span>` : "";
    const defDot = entry.deformed.isDeformed ? `<span class="deform-dot" title="Deformed"></span>` : "";

    btn.innerHTML = `
      <div class="bone-item-left">
        <span class="bone-swatch" style="background:${entry.colorHex}"></span>
        <div class="bone-meta">
          <div class="bone-name-row">
            <span class="bone-name">${entry.baseline.bone_name}</span>
            ${refTag}
            ${defDot}
          </div>
          <div class="bone-sub">
            <span>${regionLabel}</span>
            <span>·</span>
            <span class="mono">L ${formatMetric(entry.deformed.L_mm, 1)} mm</span>
          </div>
        </div>
      </div>
      <span class="bone-metric-pill mono">${metricVal}</span>
    `;

    btn.addEventListener("click", () => selectBone(entry.id));
    btn.addEventListener("dblclick", () => {
      selectBone(entry.id);
      focusSelectedBone();
    });

    dom.boneList.appendChild(btn);
  }
}

function refreshBoneListValues() {
  const items = dom.boneList.querySelectorAll(".bone-item");
  for (const item of items) {
    const id = item.dataset.boneId;
    const entry = state.boneById.get(id);
    if (!entry) continue;

    const isSelected = id === state.selectedBoneId;
    item.classList.toggle("selected", isSelected);
    item.setAttribute("aria-selected", isSelected ? "true" : "false");

    const swatch = item.querySelector(".bone-swatch");
    if (swatch) swatch.style.background = entry.colorHex;

    const pill = item.querySelector(".bone-metric-pill");
    if (pill) pill.textContent = formatMetric(entry.deformed[state.colorMode], 3);

    const subMono = item.querySelector(".bone-sub .mono");
    if (subMono) subMono.textContent = `L ${formatMetric(entry.deformed.L_mm, 1)} mm`;

    const nameRow = item.querySelector(".bone-name-row");
    if (nameRow) {
      let dot = nameRow.querySelector(".deform-dot");
      if (entry.deformed.isDeformed && !dot) {
        dot = document.createElement("span");
        dot.className = "deform-dot";
        dot.title = "Deformed";
        nameRow.appendChild(dot);
      } else if (!entry.deformed.isDeformed && dot) {
        dot.remove();
      }
    }
  }
}

/**
 * Update the Right Inspector Card (Provenance, Anisotropy, KPIs, and Full Morphometrics Table).
 */
function renderInspector() {
  const entry = state.boneById.get(state.selectedBoneId);
  if (!entry) {
    dom.inspBoneName.textContent = "Select a Bone";
    dom.inspBoneId.textContent = "Click any mesh or sidebar item";
    dom.inspRegion.textContent = "—";
    dom.inspAxialBadge.classList.add("hidden");
    dom.metricsTbody.innerHTML = "";
    renderBenchmarks(null);
    return;
  }

  const b = entry.baseline;
  const d = entry.deformed;
  const regionLabel = REGION_LABELS[b.region] || b.region;

  dom.inspBoneName.textContent = b.bone_name;
  dom.inspBoneId.textContent = `${b.bone_id} · ${b.mesh_file}`;
  dom.inspRegion.textContent = regionLabel;
  dom.inspAxialBadge.classList.toggle("hidden", !b.is_axial_ref);

  // Database Provenance & Principal Bending Anisotropy Strip
  const prov = entry.provenance;
  if (prov) {
    const fmaList = Array.isArray(prov.fma_ids) ? prov.fma_ids : [];
    const fmaText =
      fmaList.length > 1
        ? `${fmaList[0]} (+${fmaList.length - 1})`
        : fmaList[0] || "Custom";
    dom.provFma.textContent = fmaText;
    dom.provFma.title = prov.fma_label ? `${fmaList.join(", ")} — ${prov.fma_label}` : fmaText;
    dom.provSource.textContent = `${prov.primary_database || "BodyParts3D"} · ${prov.license ? prov.license.split(" ")[0] : "CC-BY-SA-2.1-JP"}`;
    dom.provSource.title = prov.citation || "";
  } else {
    dom.provFma.textContent = "Custom Mesh";
    dom.provSource.textContent = "Local Upload";
  }

  dom.provFaces.textContent = `${entry.faceCount.toLocaleString()} faces`;

  const aniso = d.I_anisotropy || (d.I_min_mm4 > 0 ? d.I_max_mm4 / d.I_min_mm4 : 1.0);
  dom.provAnisotropy.textContent = `Imax/Imin ${aniso.toFixed(2)}×`;
  dom.provAnisotropy.classList.toggle("prov-aniso-high", aniso >= 5.0);
  dom.provAnisotropy.title =
    aniso >= 5.0
      ? "High principal bending anisotropy (flat plate or neural-arch geometry)"
      : "Principal midshaft bending anisotropy ratio (I_max / I_min)";

  // Highlight KPI cards
  dom.kpiSmi.textContent = formatMetric(d.SMI, 4);
  dom.kpiSsi.textContent = formatMetric(d.SSI, 4);
  dom.kpiProduct.textContent = d.SMI_SSI_product.toFixed(6);
  dom.kpiHbcsr.textContent = formatMetric(d.HBCSR, 4);

  setDeltaLabel(dom.kpiSmiDelta, d.SMI, b.SMI);
  setDeltaLabel(dom.kpiSsiDelta, d.SSI, b.SSI);
  setDeltaLabel(dom.kpiHbcsrDelta, d.HBCSR, b.HBCSR);

  const err = Math.abs(d.SMI_SSI_product - 1.0);
  dom.kpiProductCheck.textContent = err < 1e-9 ? "exact ≡ 1.0" : `err ${err.toExponential(1)}`;
  dom.kpiProductCheck.className = "kpi-delta mono " + (err < 1e-9 ? "delta-ok" : "text-rose");

  // Full morphometrics baseline vs live deformed table
  const rowsHtml = METRIC_TABLE_SPEC.map((spec) => {
    const baseVal = spec.isInvariant
      ? b.SMI * b.SSI
      : spec.key === "I_anisotropy"
        ? b.I_anisotropy || (b.I_min_mm4 > 0 ? b.I_max_mm4 / b.I_min_mm4 : 1.0)
        : b[spec.key];
    const liveVal = d[spec.key];
    const diff = liveVal - baseVal;

    let deltaText = "0.0%";
    let deltaClass = "delta-zero";
    if (spec.isInvariant) {
      deltaText = "≡ 0";
      deltaClass = "delta-ok";
    } else if (Math.abs(diff) > 1e-9 && Math.abs(baseVal) > 1e-12) {
      const pct = (diff / Math.abs(baseVal)) * 100;
      const sign = pct >= 0 ? "+" : "";
      deltaText = `${sign}${pct.toFixed(1)}%`;
      deltaClass = pct > 0 ? "delta-pos" : "delta-neg";
    }

    return `
      <tr>
        <td><span class="metric-key">${spec.label}</span><span class="metric-unit">${spec.unit}</span></td>
        <td class="num">${formatMetric(baseVal, spec.digits)}</td>
        <td class="num">${formatMetric(liveVal, spec.digits)}</td>
        <td class="num ${deltaClass}">${deltaText}</td>
      </tr>
    `;
  }).join("");

  dom.metricsTbody.innerHTML = rowsHtml;

  syncSlidersFromSelected();
  renderBenchmarks(entry);
}

/**
 * Render Multi-Database & Published Human CT Benchmark Comparison Card for the selected bone.
 */
function renderBenchmarks(entry) {
  if (!entry) {
    dom.benchmarkCountBadge.textContent = "0 cohorts";
    dom.benchmarkTbody.innerHTML = "";
    return;
  }

  // Global cross-database concordance subtitle from validation_summary_stats.json
  const stats = state.summaryStats?.pairwise_concordance;
  if (stats) {
    const rhoOpenSim = stats.BodyParts3D_CT_vs_OpenSim_CT?.spearman_rho_SMI;
    const rhoCT = stats.BodyParts3D_CT_vs_Published_Human_CT_All9?.spearman_rho_SMI;
    const rCT = stats.BodyParts3D_CT_vs_Published_Human_CT_All9?.pearson_log10_r_SMI;
    if (Number.isFinite(rhoOpenSim) && Number.isFinite(rhoCT)) {
      dom.benchmarkConcordance.textContent =
        `BP3D↔OpenSim ρ=${rhoOpenSim.toFixed(3)} · vs Human CT ρ=${rhoCT.toFixed(3)} (r=${rCT.toFixed(3)})`;
    }
  }

  const rows = (state.validationByBone.get(entry.id) || []).slice().sort((a, b) => {
    const oa = COHORT_DISPLAY[a.source_database]?.order ?? 99;
    const ob = COHORT_DISPLAY[b.source_database]?.order ?? 99;
    return oa - ob;
  });

  dom.benchmarkCountBadge.textContent = `${rows.length} cohort${rows.length === 1 ? "" : "s"}`;

  if (rows.length === 0) {
    dom.benchmarkTbody.innerHTML = `
      <tr><td colspan="5" style="color:var(--text-muted);text-align:center;padding:8px;">
        No multi-database validation rows for this custom bone.
      </td></tr>
    `;
    dom.ctProfileNote.textContent = "Custom specimen loaded locally without CT literature benchmark entry.";
    return;
  }

  const activeDb =
    state.corticalMode === "ct_cortical"
      ? "BodyParts3D_CT_Cortical"
      : "BodyParts3D_Subperiosteal";

  dom.benchmarkTbody.innerHTML = rows
    .map((r) => {
      const meta = COHORT_DISPLAY[r.source_database] || {
        label: r.source_database,
        color: "#94a3b8",
      };
      const isActive = r.source_database === activeDb;
      const isLit = Boolean(meta.isLit);
      const rowCls = isActive ? "bench-row-active" : isLit ? "bench-row-ct" : "";
      const tag = isActive
        ? `<span class="cohort-tag cohort-tag-active">LIVE</span>`
        : isLit
          ? `<span class="cohort-tag cohort-tag-ct">CT LIT</span>`
          : "";
      const nStr = r.n_specimens > 1 ? ` (n=${r.n_specimens})` : "";
      const aniso = r.I_anisotropy || (r.I_min_mm4 > 0 ? r.I_max_mm4 / r.I_min_mm4 : 1.0);

      return `
        <tr class="${rowCls}" data-source="${r.source_database}">
          <td>
            <div class="cohort-cell" title="${r.source_database} · ${r.cortical_mode} · n=${r.n_specimens}">
              <span class="cohort-dot" style="background:${meta.color}"></span>
              <span class="cohort-name">${meta.label}${nStr}</span>
              ${tag}
            </div>
          </td>
          <td class="num">${formatMetric(r.SMI, 2)}</td>
          <td class="num">${formatMetric(r.SSI, 3)}</td>
          <td class="num">${formatMetric(r.HBCSR, 2)}</td>
          <td class="num">${aniso.toFixed(1)}×</td>
        </tr>
      `;
    })
    .join("");

  // Empirical CT cortical profile citation from database_provenance.json
  const ctProfile = state.provenance?.empirical_ct_cortical_profiles?.[entry.id];
  if (ctProfile) {
    const pctCa = (ctProfile.pct_ca * 100).toFixed(1);
    const kind = ctProfile.is_tubular_diaphysis ? `CT %CA = ${pctCa}%` : "Non-tubular / solid trabecular (100%)";
    const pmc = ctProfile.pmcid ? ` (${ctProfile.pmcid})` : "";
    dom.ctProfileNote.innerHTML = `<strong>${kind}:</strong> ${ctProfile.citation}${pmc}`;
  } else {
    dom.ctProfileNote.textContent = "Empirical CT medullary profile unavailable for this element.";
  }
}

function setDeltaLabel(el, live, base) {
  const diff = live - base;
  if (Math.abs(diff) < 1e-9 || Math.abs(base) < 1e-12) {
    el.textContent = "baseline";
    el.className = "kpi-delta mono delta-zero";
    return;
  }
  const pct = (diff / Math.abs(base)) * 100;
  const sign = pct >= 0 ? "+" : "";
  el.textContent = `${sign}${pct.toFixed(1)}% (base ${formatMetric(base, 3)})`;
  el.className = "kpi-delta mono " + (pct > 0 ? "delta-pos" : "delta-neg");
}

function syncSlidersFromSelected() {
  const entry = state.boneById.get(state.selectedBoneId);
  const p = entry ? entry.deformity : { bowingPct: 0, shorteningPct: 0, thinningPct: 0 };
  const angleDeg = entry ? entry.deformed.bowingAngleDeg : 0;

  dom.sliderBowing.value = String(p.bowingPct);
  dom.sliderShortening.value = String(p.shorteningPct);
  dom.sliderThinning.value = String(p.thinningPct);

  dom.valBowing.textContent = `${p.bowingPct.toFixed(1)}% · ${angleDeg.toFixed(1)}°`;
  dom.valShortening.textContent = `${p.shorteningPct.toFixed(1)}%`;
  dom.valThinning.textContent = `${p.thinningPct.toFixed(1)}%`;
}

/**
 * Switch active baseline metrics between BodyParts3D_CT_Cortical (default skeletal_metrics.csv)
 * and BodyParts3D_Subperiosteal (raw outer surface scan) to illustrate medullary sensitivity.
 */
function setCorticalMode(mode) {
  if (mode === state.corticalMode) return;
  state.corticalMode = mode;

  dom.corticalModeSwitch.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.cortical === mode);
  });

  const targetDb =
    mode === "ct_cortical" ? "BodyParts3D_CT_Cortical" : "BodyParts3D_Subperiosteal";

  const activeRows = [];
  for (const entry of state.bones) {
    const primary = state.primaryCsvRows.get(entry.id);
    if (mode === "ct_cortical" && primary) {
      entry.baseline = { ...primary };
    } else {
      const valList = state.validationByBone.get(entry.id) || [];
      const match = valList.find((r) => r.source_database === targetDb);
      if (match) {
        entry.baseline = {
          ...entry.baseline,
          ...match,
          mesh_file: primary ? primary.mesh_file : entry.baseline.mesh_file,
        };
      }
    }
    activeRows.push(entry.baseline);
  }

  state.axialRef = computeAxialReference(activeRows);
  state.corticalConvention = inferCorticalConvention(activeRows);

  for (const entry of state.bones) {
    entry.deformed = computeDeformedMetrics(
      entry.baseline,
      entry.deformity,
      state.axialRef,
      state.corticalConvention
    );
  }

  updateGlobalStats();
  renderInspector();
  updateBoneColorsAndLegend();
  syncTelemetry();
}

/**
 * Select a bone by ID and refresh highlights, inspector, benchmarks, and colorbar pin.
 */
function selectBone(boneId) {
  if (!state.boneById.has(boneId)) return;
  state.selectedBoneId = boneId;
  renderInspector();
  updateBoneColorsAndLegend();
  syncTelemetry();
}

/**
 * Apply deformation parameters to selected bone or all bones in their local PCA basis,
 * updating 3D welded vertex buffers, smooth normals, live metrics, and colors in real time.
 */
function applyDeformityParams(params, scope = state.deformScope) {
  const targets =
    scope === "all"
      ? state.bones
      : state.boneById.has(state.selectedBoneId)
        ? [state.boneById.get(state.selectedBoneId)]
        : [];

  if (targets.length === 0) return;

  for (const entry of targets) {
    entry.deformity = {
      bowingPct: Math.max(0, Math.min(40, Number(params.bowingPct) || 0)),
      shorteningPct: Math.max(0, Math.min(40, Number(params.shorteningPct) || 0)),
      thinningPct: Math.max(0, Math.min(60, Number(params.thinningPct) || 0)),
    };

    const posAttr = entry.geometry.getAttribute("position");
    applyVertexDeformationInPCABasis(
      entry.basePositions,
      entry.pcaBasis,
      entry.deformity,
      posAttr.array
    );
    posAttr.needsUpdate = true;
    entry.geometry.computeVertexNormals();
    entry.geometry.computeBoundingBox();
    entry.geometry.computeBoundingSphere();

    entry.deformed = computeDeformedMetrics(
      entry.baseline,
      entry.deformity,
      state.axialRef,
      state.corticalConvention
    );
  }

  if (selectionBoxHelper) {
    selectionBoxHelper.update();
  }

  updateGlobalStats();
  renderInspector();
  updateBoneColorsAndLegend();
  syncTelemetry();
}

/**
 * Download a Blob cleanly and record export metadata.
 */
function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 2500);

  state.lastExport = {
    filename,
    bytes: blob.size,
    timestamp: new Date().toISOString(),
  };
  dom.exportStatus.textContent = `Exported ${filename} (${(blob.size / 1024).toFixed(1)} KB)`;
  dom.exportStatus.classList.add("text-emerald");
  syncTelemetry();
}

function buildExportObject() {
  if (state.exportScope === "scene") {
    const group = new THREE.Group();
    group.name = "DeformedSkeletonScene";
    for (const entry of state.bones) {
      const m = new THREE.Mesh(entry.geometry.clone(), new THREE.MeshStandardMaterial());
      m.name = entry.id;
      m.position.copy(entry.mesh.position);
      m.quaternion.copy(entry.mesh.quaternion);
      m.scale.copy(entry.mesh.scale);
      m.updateMatrixWorld(true);
      group.add(m);
    }
    group.updateMatrixWorld(true);
    return { object: group, stem: "skeletal_scene_deformed" };
  }

  const selected = state.boneById.get(state.selectedBoneId) || state.bones[0];
  if (!selected) return null;
  const clone = new THREE.Mesh(selected.geometry.clone(), new THREE.MeshStandardMaterial());
  clone.name = `${selected.id}_deformed`;
  clone.updateMatrixWorld(true);
  return { object: clone, stem: `${selected.id}_deformed` };
}

function exportDeformedSTL() {
  const built = buildExportObject();
  if (!built) return;
  const dataView = stlExporter.parse(built.object, { binary: true });
  const blob = new Blob([dataView], { type: "application/octet-stream" });
  triggerDownload(blob, `${built.stem}.stl`);
  disposeExportObject(built.object);
}

function exportDeformedOBJ() {
  const built = buildExportObject();
  if (!built) return;
  const objText = objExporter.parse(built.object);
  const blob = new Blob([objText], { type: "text/plain;charset=utf-8" });
  triggerDownload(blob, `${built.stem}.obj`);
  disposeExportObject(built.object);
}

function exportDeformedCSV() {
  if (state.bones.length === 0) return;
  const csvText = buildDeformedCSV(state.bones);
  const blob = new Blob([csvText], { type: "text/csv;charset=utf-8" });
  triggerDownload(blob, "skeletal_metrics_deformed.csv");
}

function disposeExportObject(obj) {
  obj.traverse((child) => {
    if (child.isMesh) {
      if (child.geometry) child.geometry.dispose();
      if (child.material) child.material.dispose();
    }
  });
}

/**
 * Load primary dataset (skeletal_metrics.csv) + optional provenance & multi-database benchmarks.
 */
async function loadDefaultDataset() {
  dom.loadingOverlay.classList.remove("hidden");
  dom.loadingMessage.textContent = "Loading real anatomical 3D bone meshes & CT benchmarks…";

  try {
    const [csvResp, provenance, validationCsvText, summaryStats] = await Promise.all([
      fetch(DEFAULT_CSV_URL, { cache: "no-store" }),
      fetchOptionalJson(PROVENANCE_JSON_URL),
      fetchOptionalText(VALIDATION_CSV_URL),
      fetchOptionalJson(SUMMARY_STATS_URL),
    ]);

    if (!csvResp.ok) {
      throw new Error(`HTTP ${csvResp.status} while fetching ${DEFAULT_CSV_URL}`);
    }
    const csvText = await csvResp.text();

    state.provenance = provenance;
    state.summaryStats = summaryStats;
    state.validationRows = [];
    state.validationByBone.clear();

    if (validationCsvText) {
      const valRows = parseMetricsCSV(validationCsvText);
      state.validationRows = valRows;
      for (const r of valRows) {
        if (!state.validationByBone.has(r.bone_id)) {
          state.validationByBone.set(r.bone_id, []);
        }
        state.validationByBone.get(r.bone_id).push(r);
      }
    }

    await loadFromCSVText(csvText, "../../");
  } catch (err) {
    dom.loadingMessage.textContent = `Could not auto-load default dataset (${err.message}). Drag & drop local STL/OBJ/CSV files to begin.`;
    state.ready = false;
    syncTelemetry();
  }
}

/**
 * Clear scene and populate all bones from CSV text + relative mesh base path.
 */
async function loadFromCSVText(csvText, basePrefix = "../../") {
  const rows = parseMetricsCSV(csvText);
  clearAllBones();

  state.primaryCsvRows.clear();
  for (const r of rows) {
    state.primaryCsvRows.set(r.bone_id, { ...r });
  }

  state.axialRef = computeAxialReference(rows);
  state.corticalConvention = inferCorticalConvention(rows);

  // Fetch all 17 meshes concurrently for snappy load time on local/GitHub Pages
  dom.loadingMessage.textContent = `Loading ${rows.length} BodyParts3D anatomical bone meshes…`;
  const rawGeometries = await Promise.all(
    rows.map((row) => loadMeshGeometryFromUrl(`${basePrefix}${row.mesh_file.replace(/^\/+/, "")}`))
  );

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    const provBone = state.provenance?.bones?.[row.bone_id] || null;
    const entry = createBoneEntry(row, rawGeometries[i], provBone);
    state.bones.push(entry);
    state.boneById.set(entry.id, entry);
    bonesGroup.add(entry.mesh);
  }

  computeLayoutTransforms(true);
  frameFullScene(true);

  const defaultBone =
    state.boneById.get("femur") || state.bones.find((b) => !b.baseline.is_axial_ref) || state.bones[0];
  state.selectedBoneId = defaultBone ? defaultBone.id : null;

  updateGlobalStats();
  renderBoneList();
  renderInspector();
  updateBoneColorsAndLegend();

  state.ready = true;
  dom.loadingOverlay.classList.add("hidden");
  syncTelemetry();
}

/**
 * Handle local user-uploaded STL, OBJ, or CSV files via file picker or drag-and-drop.
 */
async function handleUserFiles(fileList) {
  const files = Array.from(fileList || []);
  if (files.length === 0) return;

  const csvFiles = files.filter((f) => f.name.toLowerCase().endsWith(".csv"));
  const meshFiles = files.filter((f) => {
    const n = f.name.toLowerCase();
    return n.endsWith(".stl") || n.endsWith(".obj");
  });

  const uploadedRowsById = new Map();
  if (csvFiles.length > 0) {
    const csvText = await csvFiles[0].text();
    const rows = parseMetricsCSV(csvText);
    state.axialRef = computeAxialReference(rows);
    state.corticalConvention = inferCorticalConvention(rows);
    for (const r of rows) {
      uploadedRowsById.set(r.bone_id.toLowerCase(), r);
      const existing = state.boneById.get(r.bone_id);
      if (existing) {
        existing.baseline = r;
        state.primaryCsvRows.set(r.bone_id, { ...r });
        existing.deformed = computeDeformedMetrics(
          existing.baseline,
          existing.deformity,
          state.axialRef,
          state.corticalConvention
        );
      }
    }
    dom.exportStatus.textContent = `Loaded CSV metrics (${rows.length} rows)`;
  }

  let lastAddedId = null;
  for (const file of meshFiles) {
    const lower = file.name.toLowerCase();
    const stem = file.name.replace(/\.(stl|obj)$/i, "");
    const boneId = stem.toLowerCase().replace(/[^a-z0-9_]+/g, "_");
    const boneName = stem.replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

    let rawGeometry;
    if (lower.endsWith(".obj")) {
      const text = await file.text();
      rawGeometry = extractMergedBufferGeometry(objLoader.parse(text));
    } else {
      const buffer = await file.arrayBuffer();
      rawGeometry = extractMergedBufferGeometry(stlLoader.parse(buffer));
    }

    if (state.boneById.has(boneId)) {
      const prev = state.boneById.get(boneId);
      bonesGroup.remove(prev.mesh);
      prev.geometry.dispose();
      prev.material.dispose();
      state.bones = state.bones.filter((b) => b.id !== boneId);
      state.boneById.delete(boneId);
    }

    const tempWelded = weldBufferGeometry(rawGeometry, THREE, 10000);
    const basis = computePCABasis(tempWelded);
    const csvRow = uploadedRowsById.get(boneId);
    const baseline =
      csvRow || estimateMetricsFromGeometry(tempWelded, basis, boneId, boneName, state.axialRef);
    tempWelded.dispose();

    if (!state.axialRef) {
      state.axialRef = computeAxialReference([baseline]);
    }

    const entry = createBoneEntry(baseline, rawGeometry, null);
    state.bones.push(entry);
    state.boneById.set(entry.id, entry);
    bonesGroup.add(entry.mesh);
    lastAddedId = entry.id;
  }

  computeLayoutTransforms(false);
  updateGlobalStats();
  renderBoneList();

  if (lastAddedId) {
    selectBone(lastAddedId);
    focusSelectedBone();
    dom.exportStatus.textContent = `Loaded custom mesh: ${meshFiles.map((f) => f.name).join(", ")}`;
  } else {
    renderInspector();
    updateBoneColorsAndLegend();
  }

  state.ready = state.bones.length > 0;
  dom.loadingOverlay.classList.add("hidden");
  syncTelemetry();
}

function clearAllBones() {
  if (selectionBoxHelper) {
    scene.remove(selectionBoxHelper);
    selectionBoxHelper.geometry.dispose();
    selectionBoxHelper.material.dispose();
    selectionBoxHelper = null;
  }
  for (const entry of state.bones) {
    bonesGroup.remove(entry.mesh);
    entry.geometry.dispose();
    entry.material.dispose();
  }
  state.bones = [];
  state.boneById.clear();
  state.selectedBoneId = null;
  state.hoveredBoneId = null;
}

function raycastBone(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  pointerNDC.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  pointerNDC.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointerNDC, camera);
  const meshes = state.bones.map((b) => b.mesh);
  const hits = raycaster.intersectObjects(meshes, false);
  return hits.length > 0 ? hits[0].object.userData.boneId : null;
}

function bindEvents() {
  // View Mode Toggle
  dom.viewModeSwitch.addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-view]");
    if (!btn) return;
    const mode = btn.dataset.view;
    if (mode === state.viewMode) return;
    state.viewMode = mode;
    dom.viewModeSwitch.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === mode);
    });
    computeLayoutTransforms(false);
    frameFullScene(false);
    updateBoneColorsAndLegend();
    syncTelemetry();
  });

  // Cortical Section Mode Toggle (CT-Cortical vs Subperiosteal)
  dom.corticalModeSwitch.addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-cortical]");
    if (!btn) return;
    setCorticalMode(btn.dataset.cortical);
  });

  // Color Metric Mode Selector
  dom.colorModeSwitch.addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-metric]");
    if (!btn) return;
    const metric = btn.dataset.metric;
    if (metric === state.colorMode) return;
    state.colorMode = metric;
    dom.colorModeSwitch.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.metric === metric);
    });
    updateBoneColorsAndLegend();
    syncTelemetry();
  });

  // Region Filter Pills
  dom.regionFilterBar.addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-region]");
    if (!btn) return;
    state.regionFilter = btn.dataset.region;
    dom.regionFilterBar.querySelectorAll(".pill").forEach((p) => {
      p.classList.toggle("active", p.dataset.region === state.regionFilter);
    });
    renderBoneList();
  });

  // Camera & Display Actions
  dom.btnFocusSelected.addEventListener("click", focusSelectedBone);
  dom.btnFocusInline.addEventListener("click", focusSelectedBone);
  dom.btnResetCamera.addEventListener("click", () => frameFullScene(false));
  dom.btnWireframe.addEventListener("click", () => {
    state.wireframe = !state.wireframe;
    dom.btnWireframe.classList.toggle("active", state.wireframe);
    for (const entry of state.bones) {
      entry.material.wireframe = state.wireframe;
    }
  });

  // Upload Button & File Input
  dom.btnUploadFiles.addEventListener("click", () => dom.fileInput.click());
  dom.fileInput.addEventListener("change", (ev) => {
    handleUserFiles(ev.target.files);
    dom.fileInput.value = "";
  });

  // Window Drag & Drop for STL/OBJ/CSV
  let dragDepth = 0;
  window.addEventListener("dragenter", (ev) => {
    ev.preventDefault();
    dragDepth++;
    dom.dropOverlay.classList.remove("hidden");
  });
  window.addEventListener("dragover", (ev) => {
    ev.preventDefault();
  });
  window.addEventListener("dragleave", (ev) => {
    ev.preventDefault();
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) dom.dropOverlay.classList.add("hidden");
  });
  window.addEventListener("drop", (ev) => {
    ev.preventDefault();
    dragDepth = 0;
    dom.dropOverlay.classList.add("hidden");
    if (ev.dataTransfer && ev.dataTransfer.files) {
      handleUserFiles(ev.dataTransfer.files);
    }
  });

  // Deformity Scope Toggle
  dom.deformScopeSwitch.addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-scope]");
    if (!btn) return;
    state.deformScope = btn.dataset.scope;
    dom.deformScopeSwitch.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.scope === state.deformScope);
    });
  });

  // Clinical Presets
  document.querySelectorAll(".chip-btn[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = CLINICAL_PRESETS[btn.dataset.preset];
      if (preset) applyDeformityParams(preset, state.deformScope);
    });
  });

  // Real-time Deformity Sliders
  const onSliderInput = () => {
    applyDeformityParams(
      {
        bowingPct: Number.parseFloat(dom.sliderBowing.value),
        shorteningPct: Number.parseFloat(dom.sliderShortening.value),
        thinningPct: Number.parseFloat(dom.sliderThinning.value),
      },
      state.deformScope
    );
  };
  dom.sliderBowing.addEventListener("input", onSliderInput);
  dom.sliderShortening.addEventListener("input", onSliderInput);
  dom.sliderThinning.addEventListener("input", onSliderInput);

  // Reset Deformity Buttons
  dom.btnResetSelected.addEventListener("click", () => {
    applyDeformityParams({ bowingPct: 0, shorteningPct: 0, thinningPct: 0 }, "selected");
  });
  dom.btnResetAll.addEventListener("click", () => {
    applyDeformityParams({ bowingPct: 0, shorteningPct: 0, thinningPct: 0 }, "all");
  });

  // Export Scope & Export Actions
  dom.exportScopeSwitch.addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-export-scope]");
    if (!btn) return;
    state.exportScope = btn.dataset.exportScope;
    dom.exportScopeSwitch.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.exportScope === state.exportScope);
    });
  });

  dom.btnExportStl.addEventListener("click", exportDeformedSTL);
  dom.btnExportObj.addEventListener("click", exportDeformedOBJ);
  dom.btnExportCsv.addEventListener("click", exportDeformedCSV);

  // 3D Canvas Raycast Hover & Click-to-Inspect
  dom.canvas.addEventListener("pointerdown", (ev) => {
    pointerDownPos = { x: ev.clientX, y: ev.clientY };
  });

  dom.canvas.addEventListener("pointermove", (ev) => {
    if (state.bones.length === 0) return;
    const hitId = raycastBone(ev.clientX, ev.clientY);
    if (hitId !== state.hoveredBoneId) {
      state.hoveredBoneId = hitId;
      dom.canvas.style.cursor = hitId ? "pointer" : "grab";
      if (hitId) {
        const entry = state.boneById.get(hitId);
        const fma = entry.provenance?.fma_ids?.[0] ? ` · ${entry.provenance.fma_ids[0]}` : "";
        dom.hoverTooltip.textContent = `${entry.baseline.bone_name}${fma} · SMI ${formatMetric(entry.deformed.SMI, 2)} · SSI ${formatMetric(entry.deformed.SSI, 3)} · HBCSR ${formatMetric(entry.deformed.HBCSR, 2)}`;
        dom.hoverTooltip.classList.remove("hidden");
      } else {
        dom.hoverTooltip.classList.add("hidden");
      }
      updateBoneColorsAndLegend();
    }
  });

  dom.canvas.addEventListener("pointerup", (ev) => {
    const moved = Math.hypot(ev.clientX - pointerDownPos.x, ev.clientY - pointerDownPos.y);
    if (moved < 5) {
      const hitId = raycastBone(ev.clientX, ev.clientY);
      if (hitId) {
        selectBone(hitId);
      }
    }
  });
}

function animate() {
  requestAnimationFrame(animate);

  let anyMoved = false;
  for (const entry of state.bones) {
    if (entry.mesh.position.distanceToSquared(entry.targetPosition) > 0.01) {
      entry.mesh.position.lerp(entry.targetPosition, 0.22);
      anyMoved = true;
    } else {
      entry.mesh.position.copy(entry.targetPosition);
    }
    if (entry.mesh.quaternion.angleTo(entry.targetQuaternion) > 0.001) {
      entry.mesh.quaternion.slerp(entry.targetQuaternion, 0.22);
      anyMoved = true;
    } else {
      entry.mesh.quaternion.copy(entry.targetQuaternion);
    }
  }

  if (anyMoved && selectionBoxHelper) {
    selectionBoxHelper.update();
  }

  if (cameraAnim.active) {
    camera.position.lerp(cameraAnim.targetPos, 0.18);
    controls.target.lerp(cameraAnim.targetLook, 0.18);
    if (
      camera.position.distanceTo(cameraAnim.targetPos) < 1.5 &&
      controls.target.distanceTo(cameraAnim.targetLook) < 1.0
    ) {
      camera.position.copy(cameraAnim.targetPos);
      controls.target.copy(cameraAnim.targetLook);
      cameraAnim.active = false;
    }
  }

  controls.update();
  renderer.render(scene, camera);
}

/**
 * Expose clean diagnostic telemetry hook on window for automated headless verification.
 */
function syncTelemetry() {
  const selected = state.boneById.get(state.selectedBoneId) || null;
  const selectedBenchmarks = selected
    ? (state.validationByBone.get(selected.id) || []).map((r) => ({
        source_database: r.source_database,
        cortical_mode: r.cortical_mode,
        n_specimens: r.n_specimens,
        SMI: r.SMI,
        SSI: r.SSI,
        HBCSR: r.HBCSR,
        I_anisotropy: r.I_anisotropy,
      }))
    : [];

  window.__SKELETAL_VIEWER__ = {
    ready: state.ready,
    loadedCount: state.bones.length,
    viewMode: state.viewMode,
    corticalMode: state.corticalMode,
    colorMode: state.colorMode,
    selectedBoneId: state.selectedBoneId,
    axialRef: state.axialRef,
    provenanceLoaded: Boolean(state.provenance),
    validationRowCount: state.validationRows.length,
    lastExport: state.lastExport,
    selectedBone: selected
      ? {
          id: selected.id,
          faceCount: selected.faceCount,
          fmaIds: selected.provenance?.fma_ids || [],
          baseline: { ...selected.baseline },
          deformity: { ...selected.deformity },
          deformed: { ...selected.deformed },
        }
      : null,
    selectedBoneBenchmarks: selectedBenchmarks,
    bones: state.bones.map((b) => ({
      id: b.id,
      bone_name: b.baseline.bone_name,
      region: b.baseline.region,
      faceCount: b.faceCount,
      SMI: b.deformed.SMI,
      SSI: b.deformed.SSI,
      HBCSR: b.deformed.HBCSR,
      I_anisotropy: b.deformed.I_anisotropy,
      product: b.deformed.SMI * b.deformed.SSI,
      isDeformed: b.deformed.isDeformed,
    })),
    selectBone,
    setCorticalMode,
    focusSelectedBone,
    applyDeformityParams,
    buildDeformedCSVText: () => buildDeformedCSV(state.bones),
  };
}

// Bootstrap Application
initThree();
bindEvents();
syncTelemetry();
loadDefaultDataset();
