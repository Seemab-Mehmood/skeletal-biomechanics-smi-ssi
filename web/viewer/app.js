/**
 * app.js
 * Interactive 3D Three.js Computational Skeletal Biomechanics Viewer
 * Loads local STL/OBJ bone meshes + skeletal_metrics.csv with zero CDN dependencies.
 */

import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { STLLoader } from "./vendor/STLLoader.js";
import { OBJLoader } from "./vendor/OBJLoader.js";
import { STLExporter } from "./vendor/STLExporter.js";
import { OBJExporter } from "./vendor/OBJExporter.js";
import {
  METRIC_CONFIG,
  applyVertexDeformation,
  buildCSSGradient,
  buildDeformedCSV,
  canonicalizeGeometryPCA,
  computeAxialReference,
  computeDeformedMetrics,
  estimateMetricsFromGeometry,
  formatMetric,
  inferCorticalConvention,
  normalizeMetricValue,
  parseMetricsCSV,
  sampleMetricColor,
} from "./biomechanics.js";

const DEFAULT_CSV_URL = "../../data/skeletal_metrics.csv";

// Anatomical pose presets (mm, right hemiskeleton + midline axial column, facing +Z, upright +Y)
// Rotations are Euler XYZ in radians applied to the PCA-canonicalized bone (local +Y = PC1).
const ANATOMICAL_POSES = {
  cervical_c4: { pos: [0, 585, -18], rot: [0, 0, 0] },
  thoracic_t7: { pos: [0, 445, -36], rot: [0, 0, 0] },
  lumbar_l3: { pos: [0, 275, -18], rot: [0, 0, 0] },
  sacrum: { pos: [0, 126, -30], rot: [0.10, 0, 0] },
  sternum: { pos: [0, 445, 96], rot: [-0.08, 0, 0] },
  rib_vii: { pos: [98, 418, 32], rot: [0.22, 0.28, 1.46] },
  clavicle: { pos: [118, 545, 58], rot: [0.06, -0.22, 1.48] },
  scapula: { pos: [176, 448, -62], rot: [0.12, -0.24, -0.14] },
  pelvis_ilium: { pos: [122, 118, 12], rot: [0.12, -0.32, -0.24] },
  humerus: { pos: [248, 338, -8], rot: [0.03, 0, 0.08] },
  radius: { pos: [298, 56, 18], rot: [0.04, 0, 0.06] },
  ulna: { pos: [256, 62, -10], rot: [0.02, 0, 0.04] },
  metacarpal_iii: { pos: [300, -124, 24], rot: [0.16, 0, 0.08] },
  femur: { pos: [142, -142, 8], rot: [0.02, 0, -0.09] },
  tibia: { pos: [114, -560, 8], rot: [0, 0, 0.02] },
  fibula: { pos: [162, -566, -12], rot: [0, 0, 0.03] },
  metatarsal_i: { pos: [114, -782, 64], rot: [1.22, 0, 0] },
};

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
  { key: "r_g_mm", label: "r_g_mm", unit: "mm", digits: 3 },
  { key: "slenderness", label: "slenderness", unit: "λ", digits: 3 },
  { key: "SMI", label: "SMI", unit: "—", digits: 4 },
  { key: "SSI", label: "SSI", unit: "—", digits: 4 },
  { key: "SMI_SSI_product", label: "SMI * SSI", unit: "≡1", digits: 6, isInvariant: true },
  { key: "HBCSR", label: "HBCSR", unit: "—", digits: 4 },
  { key: "HBCSR_axial", label: "HBCSR_axial", unit: "—", digits: 4 },
  { key: "HBCSR_flexural", label: "HBCSR_flexural", unit: "—", digits: 4 },
  { key: "cortical_ratio", label: "cortical_ratio", unit: "κ", digits: 3 },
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
  kpiSmi: document.getElementById("kpi-smi"),
  kpiSmiDelta: document.getElementById("kpi-smi-delta"),
  kpiSsi: document.getElementById("kpi-ssi"),
  kpiSsiDelta: document.getElementById("kpi-ssi-delta"),
  kpiProduct: document.getElementById("kpi-product"),
  kpiProductCheck: document.getElementById("kpi-product-check"),
  kpiHbcsr: document.getElementById("kpi-hbcsr"),
  kpiHbcsrDelta: document.getElementById("kpi-hbcsr-delta"),
  metricsTbody: document.getElementById("metrics-tbody"),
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
  axialRef: null,
  corticalConvention: "cortical_fraction",
  selectedBoneId: null,
  hoveredBoneId: null,
  viewMode: "anatomical", // "anatomical" | "lineup"
  colorMode: "SMI", // "SMI" | "SSI" | "HBCSR"
  regionFilter: "all",
  deformScope: "selected", // "selected" | "all"
  exportScope: "selected", // "selected" | "scene"
  wireframe: false,
  colorDomain: { min: 0.5, max: 3.0 },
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
let selectionOutline = null;

const stlLoader = new STLLoader();
const objLoader = new OBJLoader();
const stlExporter = new STLExporter();
const objExporter = new OBJExporter();
const raycaster = new THREE.Raycaster();
const pointerNDC = new THREE.Vector2();

// Smooth Camera & Bone Layout Transition State
const cameraAnim = {
  active: false,
  targetPos: new THREE.Vector3(),
  targetLook: new THREE.Vector3(),
};

let pointerDownPos = { x: 0, y: 0 };

/**
 * Initialize Three.js WebGLRenderer, scene, studio lights, grid, and OrbitControls.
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
  renderer.toneMappingExposure = 1.15;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x070d19);

  camera = new THREE.PerspectiveCamera(40, 1, 1, 15000);
  camera.position.set(160, 40, 1950);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 45;
  controls.maxDistance = 6500;
  controls.addEventListener("start", () => {
    cameraAnim.active = false;
  });

  // 3-point scientific studio lighting
  const hemi = new THREE.HemisphereLight(0xe2e8f0, 0x1e293b, 0.92);
  scene.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xffffff, 1.55);
  keyLight.position.set(700, 1000, 950);
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight(0x93c5fd, 0.72);
  fillLight.position.set(-750, 300, 600);
  scene.add(fillLight);

  const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.68);
  rimLight.position.set(0, 450, -1000);
  scene.add(rimLight);

  // Calibrated floor grid (100 mm squares)
  floorGrid = new THREE.GridHelper(2200, 22, 0x334155, 0x1e293b);
  floorGrid.position.y = -860;
  floorGrid.material.opacity = 0.45;
  floorGrid.material.transparent = true;
  scene.add(floorGrid);

  // Subtle vertical anatomical midline axis at x=0
  const axisGeo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(0, -840, -18),
    new THREE.Vector3(0, 680, -18),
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
 * Extract a clean single non-indexed BufferGeometry from either an STL BufferGeometry
 * or an OBJLoader Group.
 */
function extractMergedBufferGeometry(loaded) {
  if (loaded && loaded.isBufferGeometry) {
    const geom = loaded.index ? loaded.toNonIndexed() : loaded.clone();
    geom.computeVertexNormals();
    return geom;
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
  geometry.computeVertexNormals();
  return geometry;
}

/**
 * Load a mesh URL (.stl or .obj) into a BufferGeometry.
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
 * Determine anatomical pose for a bone ID with clean region-based fallback.
 */
function getAnatomicalPose(entry, customIndex) {
  const id = (entry.baseline.bone_id || "").toLowerCase();
  if (ANATOMICAL_POSES[id]) {
    const p = ANATOMICAL_POSES[id];
    return {
      position: new THREE.Vector3(...p.pos),
      rotation: new THREE.Euler(...p.rot, "XYZ"),
    };
  }

  // Fuzzy substring match for minor naming variants
  for (const [key, p] of Object.entries(ANATOMICAL_POSES)) {
    if (id.includes(key) || key.includes(id)) {
      return {
        position: new THREE.Vector3(...p.pos),
        rotation: new THREE.Euler(...p.rot, "XYZ"),
      };
    }
  }

  // Fallback column on the left side of the anatomical skeleton so custom meshes never overlap
  const spacing = 110;
  return {
    position: new THREE.Vector3(-220 - customIndex * spacing, 120, 0),
    rotation: new THREE.Euler(0, 0, 0, "XYZ"),
  };
}

/**
 * Create a Three.js Mesh and managed bone entry from baseline metrics + BufferGeometry.
 */
function createBoneEntry(baseline, rawGeometry) {
  const geometry = rawGeometry.index ? rawGeometry.toNonIndexed() : rawGeometry.clone();
  const { basePositions, bounds } = canonicalizeGeometryPCA(geometry);

  const material = new THREE.MeshStandardMaterial({
    color: 0x38bdf8,
    roughness: 0.42,
    metalness: 0.08,
    emissive: 0x000000,
    emissiveIntensity: 0.0,
    wireframe: state.wireframe,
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

  const entry = {
    id: baseline.bone_id,
    baseline,
    deformity,
    deformed,
    mesh,
    geometry,
    material,
    basePositions,
    bounds,
    targetPosition: new THREE.Vector3(),
    targetQuaternion: new THREE.Quaternion(),
    colorHex: "#38bdf8",
  };

  return entry;
}

/**
 * Compute target transforms for all bones in the active viewMode ("anatomical" | "lineup").
 */
function computeLayoutTransforms(snapImmediately = false) {
  if (state.bones.length === 0) return;

  if (state.viewMode === "anatomical") {
    let customIdx = 0;
    for (const entry of state.bones) {
      const pose = getAnatomicalPose(entry, customIdx);
      if (!ANATOMICAL_POSES[(entry.id || "").toLowerCase()]) {
        customIdx++;
      }

      entry.targetPosition.copy(pose.position);
      entry.targetQuaternion.setFromEuler(pose.rotation);
    }

    // Center anatomical assembly horizontally around X=0 and align floor under lowest bone
    const tmpBox = computeTargetAssemblyBounds();
    const minY = tmpBox.min.y;
    floorGrid.position.y = minY - 28;
    midlineGuide.visible = true;
  } else {
    // Comparative Lineup: sort by region then descending length, standing upright on y = 0
    const ordered = [...state.bones].sort((a, b) => {
      const ra = REGION_ORDER[a.baseline.region] ?? 9;
      const rb = REGION_ORDER[b.baseline.region] ?? 9;
      if (ra !== rb) return ra - rb;
      return b.baseline.L_mm - a.baseline.L_mm;
    });

    const gap = 52;
    const widths = ordered.map((e) => Math.max(e.bounds.extentX, e.bounds.extentZ, 34));
    const totalWidth = widths.reduce((s, w) => s + w, 0) + gap * Math.max(0, ordered.length - 1);
    let cursorX = -0.5 * totalWidth;
    const identityQuat = new THREE.Quaternion();

    for (let i = 0; i < ordered.length; i++) {
      const entry = ordered[i];
      const w = widths[i];
      const halfH = 0.5 * entry.bounds.extentY * (1 - entry.deformity.shorteningPct / 100);
      entry.targetPosition.set(cursorX + 0.5 * w, halfH, 0);
      entry.targetQuaternion.copy(identityQuat);
      cursorX += w + gap;
    }

    floorGrid.position.y = -4;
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
 * Compute bounding box of all bones at their target layout positions.
 */
function computeTargetAssemblyBounds() {
  const box = new THREE.Box3();
  const half = new THREE.Vector3();
  for (const entry of state.bones) {
    const r = Math.max(entry.bounds.extentX, entry.bounds.extentY, entry.bounds.extentZ) * 0.5;
    half.set(r, r, r);
    box.expandByPoint(entry.targetPosition.clone().add(half));
    box.expandByPoint(entry.targetPosition.clone().sub(half));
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
  const aspect = Math.max(camera.aspect, 0.6);

  const distY = (size.y * 0.56) / Math.tan(fovRad * 0.5);
  const distX = (size.x * 0.58) / (Math.tan(fovRad * 0.5) * aspect);
  const dist = Math.max(distY, distX, maxDim * 0.9) * 1.16;

  const offset =
    state.viewMode === "anatomical"
      ? new THREE.Vector3(dist * 0.14, dist * 0.05, dist)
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
  const radius = Math.max(entry.bounds.extentX, entry.bounds.extentY, entry.bounds.extentZ) * 0.6;
  const fovRad = THREE.MathUtils.degToRad(camera.fov);
  const dist = Math.max(95, (radius * 1.55) / Math.tan(fovRad * 0.5));

  cameraAnim.targetLook.copy(center);
  cameraAnim.targetPos.copy(center).add(new THREE.Vector3(dist * 0.42, dist * 0.16, dist));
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
      entry.material.emissiveIntensity = 0.42;
      entry.material.roughness = 0.28;
    } else if (isHovered) {
      entry.material.emissive.setHex(0x38bdf8);
      entry.material.emissiveIntensity = 0.24;
      entry.material.roughness = 0.36;
    } else {
      entry.material.emissive.setHex(0x000000);
      entry.material.emissiveIntensity = 0.0;
      entry.material.roughness = 0.44;
    }
  }

  // Update selection wireframe rim
  updateSelectionOutline();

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
  const midVal = cfg.useLogScale && minVal > 0 && maxVal > 0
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

  // Update top-left HUD summary
  const viewLabel = state.viewMode === "anatomical" ? "Anatomical View" : "Comparative Lineup";
  dom.hudModeText.textContent = `${viewLabel} · Colored by ${metricKey}`;

  // Update left sidebar metric pills & swatches in-place
  refreshBoneListValues();
}

/**
 * Maintain a subtle luminous outline overlay around the currently selected bone mesh.
 */
function updateSelectionOutline() {
  if (selectionOutline) {
    if (selectionOutline.parent) selectionOutline.parent.remove(selectionOutline);
    selectionOutline.material.dispose();
    selectionOutline = null;
  }

  const selected = state.boneById.get(state.selectedBoneId);
  if (!selected) return;

  const outlineMat = new THREE.MeshBasicMaterial({
    color: 0x7dd3fc,
    wireframe: true,
    transparent: true,
    opacity: 0.22,
    depthWrite: false,
  });
  selectionOutline = new THREE.Mesh(selected.geometry, outlineMat);
  selectionOutline.scale.setScalar(1.015);
  selectionOutline.raycast = () => {}; // Do not interfere with raycasting
  selected.mesh.add(selectionOutline);
}

/**
 * Update global summary stats in left panel (count, axial lambda_ref, max |SMI*SSI - 1|).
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
 * Render the clickable bone inventory sidebar filtered by region.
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

/**
 * Fast in-place update of sidebar swatches, metric pills, and deformed indicators
 * without rebuilding DOM nodes on every slider tick.
 */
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
 * Update the Right Inspector Panel (KPIs + Full Morphometrics Table) for the selected bone.
 */
function renderInspector() {
  const entry = state.boneById.get(state.selectedBoneId);
  if (!entry) {
    dom.inspBoneName.textContent = "Select a Bone";
    dom.inspBoneId.textContent = "Click any mesh or sidebar item";
    dom.inspRegion.textContent = "—";
    dom.inspAxialBadge.classList.add("hidden");
    dom.metricsTbody.innerHTML = "";
    return;
  }

  const b = entry.baseline;
  const d = entry.deformed;
  const regionLabel = REGION_LABELS[b.region] || b.region;

  dom.inspBoneName.textContent = b.bone_name;
  dom.inspBoneId.textContent = `${b.bone_id} · ${b.mesh_file}`;
  dom.inspRegion.textContent = regionLabel;
  dom.inspAxialBadge.classList.toggle("hidden", !b.is_axial_ref);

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
    const baseVal = spec.isInvariant ? b.SMI * b.SSI : b[spec.key];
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

  // Sync slider UI to selected bone's active deformity state
  syncSlidersFromSelected();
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
 * Select a bone by ID and refresh highlights, inspector, and colorbar pin.
 */
function selectBone(boneId) {
  if (!state.boneById.has(boneId)) return;
  state.selectedBoneId = boneId;
  renderInspector();
  updateBoneColorsAndLegend();
  syncTelemetry();
}

/**
 * Apply deformation parameters to either the selected bone or all bones,
 * updating 3D vertex buffers, normals, live metrics, colors, and UI in real time.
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
    applyVertexDeformation(entry.basePositions, entry.bounds, entry.deformity, posAttr.array);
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

  // Keep lineup ground alignment crisp if shortening changed in Comparative Lineup view
  if (state.viewMode === "lineup") {
    computeLayoutTransforms(false);
  }

  updateGlobalStats();
  renderInspector();
  updateBoneColorsAndLegend();
  syncTelemetry();
}

/**
 * Download a Blob or text payload cleanly to disk and report status.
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

/**
 * Build a clean clone of the export target (selected bone or full deformed scene)
 * excluding non-mesh helpers like selection outlines.
 */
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
 * Load the default dataset from ../../data/skeletal_metrics.csv and its referenced meshes.
 */
async function loadDefaultDataset() {
  dom.loadingOverlay.classList.remove("hidden");
  dom.loadingMessage.textContent = "Loading data/skeletal_metrics.csv…";

  try {
    const resp = await fetch(DEFAULT_CSV_URL, { cache: "no-store" });
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status} while fetching ${DEFAULT_CSV_URL}`);
    }
    const csvText = await resp.text();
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

  state.axialRef = computeAxialReference(rows);
  state.corticalConvention = inferCorticalConvention(rows);

  let loaded = 0;
  for (const row of rows) {
    loaded++;
    dom.loadingMessage.textContent = `Loading 3D mesh ${loaded}/${rows.length}: ${row.bone_name}…`;
    const meshUrl = `${basePrefix}${row.mesh_file.replace(/^\/+/, "")}`;
    const geometry = await loadMeshGeometryFromUrl(meshUrl);
    const entry = createBoneEntry(row, geometry);
    state.bones.push(entry);
    state.boneById.set(entry.id, entry);
    bonesGroup.add(entry.mesh);
  }

  computeLayoutTransforms(true);
  frameFullScene(true);

  // Pick a prominent default bone (femur if present, else first bone)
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

  // If a CSV is dropped alongside meshes or alone, parse metrics first
  let uploadedRowsById = new Map();
  if (csvFiles.length > 0) {
    const csvText = await csvFiles[0].text();
    const rows = parseMetricsCSV(csvText);
    state.axialRef = computeAxialReference(rows);
    state.corticalConvention = inferCorticalConvention(rows);
    for (const r of rows) {
      uploadedRowsById.set(r.bone_id.toLowerCase(), r);
      // Update existing bones if IDs match
      const existing = state.boneById.get(r.bone_id);
      if (existing) {
        existing.baseline = r;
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

    // Remove existing mesh if replacing same bone_id
    if (state.boneById.has(boneId)) {
      const prev = state.boneById.get(boneId);
      bonesGroup.remove(prev.mesh);
      prev.geometry.dispose();
      prev.material.dispose();
      state.bones = state.bones.filter((b) => b.id !== boneId);
      state.boneById.delete(boneId);
    }

    // Align and compute metrics if no CSV row matches
    const tempGeom = rawGeometry.index ? rawGeometry.toNonIndexed() : rawGeometry.clone();
    const { bounds } = canonicalizeGeometryPCA(tempGeom);
    const csvRow = uploadedRowsById.get(boneId);
    const baseline =
      csvRow || estimateMetricsFromGeometry(tempGeom, bounds, boneId, boneName, state.axialRef);

    if (!state.axialRef) {
      state.axialRef = computeAxialReference([baseline]);
    }

    const entry = createBoneEntry(baseline, rawGeometry);
    tempGeom.dispose();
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
  if (selectionOutline && selectionOutline.parent) {
    selectionOutline.parent.remove(selectionOutline);
    selectionOutline.material.dispose();
    selectionOutline = null;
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

/**
 * Raycast pointer against loaded bone meshes.
 */
function raycastBone(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  pointerNDC.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  pointerNDC.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointerNDC, camera);
  const meshes = state.bones.map((b) => b.mesh);
  const hits = raycaster.intersectObjects(meshes, false);
  return hits.length > 0 ? hits[0].object.userData.boneId : null;
}

/**
 * Bind all UI event listeners, raycasting, and drag-and-drop handlers.
 */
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
        dom.hoverTooltip.textContent = `${entry.baseline.bone_name} · SMI ${formatMetric(entry.deformed.SMI, 3)} · SSI ${formatMetric(entry.deformed.SSI, 3)} · HBCSR ${formatMetric(entry.deformed.HBCSR, 3)}`;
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

/**
 * Render loop: smoothly interpolates bone layouts & camera transitions.
 */
function animate() {
  requestAnimationFrame(animate);

  // Smooth layout transitions
  for (const entry of state.bones) {
    if (entry.mesh.position.distanceToSquared(entry.targetPosition) > 0.01) {
      entry.mesh.position.lerp(entry.targetPosition, 0.22);
    } else {
      entry.mesh.position.copy(entry.targetPosition);
    }
    entry.mesh.quaternion.slerp(entry.targetQuaternion, 0.22);
  }

  // Smooth camera transitions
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
  window.__SKELETAL_VIEWER__ = {
    ready: state.ready,
    loadedCount: state.bones.length,
    viewMode: state.viewMode,
    colorMode: state.colorMode,
    selectedBoneId: state.selectedBoneId,
    axialRef: state.axialRef,
    lastExport: state.lastExport,
    selectedBone: selected
      ? {
          id: selected.id,
          baseline: { ...selected.baseline },
          deformity: { ...selected.deformity },
          deformed: { ...selected.deformed },
        }
      : null,
    bones: state.bones.map((b) => ({
      id: b.id,
      bone_name: b.baseline.bone_name,
      region: b.baseline.region,
      SMI: b.deformed.SMI,
      SSI: b.deformed.SSI,
      HBCSR: b.deformed.HBCSR,
      product: b.deformed.SMI * b.deformed.SSI,
      isDeformed: b.deformed.isDeformed,
    })),
    selectBone,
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
