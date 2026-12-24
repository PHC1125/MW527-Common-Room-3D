import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { TransformControls } from 'three/examples/jsm/controls/TransformControls.js';
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

// ============================================================================
// MW 527 Common Room Constants (Blender Z-up -> Three.js Y-up)
// Blender X[-3.6..+3.6] -> Three X[-3.6..+3.6]
// Blender Y[0.0..+7.8]  -> Three Z[0.0..-7.8]
// Blender Z[0.0..+2.78] -> Three Y[0.0..+2.78]
// ============================================================================
const ROOM = { xMin: -3.6, xMax: 3.6, zMin: -6.0, zMax: 0.0, height: 2.78 };
const STAND_HEIGHT = 1.56;
const SIT_HEIGHT = 1.08;
const WALL_MARGIN = 0.28;
const EXPOSURE = -0.35;

// 4 rows (front Z=-0.9 -> back Z=-5.1) x 3 troffers lengthwise along X
const TROFFER_ROWS_POS = [
  [{ x: -2.1, z: -0.9 }, { x: 0.3, z: -0.9 }, { x: 2.4, z: -0.9 }],
  [{ x: -2.1, z: -2.4 }, { x: 0.3, z: -2.4 }, { x: 2.4, z: -2.4 }],
  [{ x: -2.1, z: -3.9 }, { x: 0.3, z: -3.9 }, { x: 2.4, z: -3.9 }],
  [{ x: -2.1, z: -5.1 }, { x: 0.3, z: -5.1 }, { x: 2.4, z: -5.1 }],
];

// 5 Curated Camera Viewpoints (true 7.2 x 6.0m layout)
const PRESETS = [
  {
    name: 'Entry & Lounge',
    pos: new THREE.Vector3(-2.85, 1.56, -0.55),
    target: new THREE.Vector3(0.35, 1.10, -4.35),
  },
  {
    name: 'Pantry & Fridge',
    pos: new THREE.Vector3(-0.55, 1.52, -2.25),
    target: new THREE.Vector3(-0.65, 1.16, -5.85),
  },
  {
    name: 'Study Desks',
    pos: new THREE.Vector3(-1.30, 1.52, -2.60),
    target: new THREE.Vector3(2.80, 1.05, -2.90),
  },
  {
    name: 'Pink Sofa',
    pos: new THREE.Vector3(1.10, 1.48, -3.20),
    target: new THREE.Vector3(0.65, 0.88, -5.60),
  },
  {
    name: 'Overview',
    pos: new THREE.Vector3(2.20, 1.56, -5.15),
    target: new THREE.Vector3(-0.85, 1.12, -1.45),
  },
];

// Smooth inset closed loop for Auto Pan (P)
const AUTO_POS_CURVE = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(-2.30, 1.54, -0.90),
    new THREE.Vector3(-2.10, 1.54, -3.40),
    new THREE.Vector3(-0.50, 1.54, -4.70),
    new THREE.Vector3(1.75, 1.54, -4.70),
    new THREE.Vector3(1.90, 1.54, -2.50),
    new THREE.Vector3(1.20, 1.54, -1.10),
  ],
  true,
  'catmullrom',
  0.5
);

const AUTO_TARGET_CURVE = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(0.30, 1.08, -4.20),
    new THREE.Vector3(-1.80, 1.16, -5.40),
    new THREE.Vector3(0.65, 0.96, -5.60),
    new THREE.Vector3(2.40, 1.05, -2.80),
    new THREE.Vector3(-0.60, 1.05, -1.40),
    new THREE.Vector3(-1.60, 1.10, -3.60),
  ],
  true,
  'catmullrom',
  0.5
);

const RENDER_MODES = ['baked', 'unlit', 'wireframe', 'random'];

// ============================================================================
// Renderer, Scene, Environment & Camera
// ============================================================================
const canvas = document.getElementById('webgl-canvas');
const renderer = new THREE.WebGLRenderer({
  canvas,
  antialias: true,
  powerPreference: 'high-performance',
});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = Math.pow(2, EXPOSURE);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x141820);

const pmrem = new THREE.PMREMGenerator(renderer);
const envRT = pmrem.fromScene(new RoomEnvironment(), 0.04);
scene.environment = envRT.texture;
scene.environmentIntensity = 0.65;

const camera = new THREE.PerspectiveCamera(62, window.innerWidth / window.innerHeight, 0.06, 80);
camera.rotation.order = 'YXZ';

const hemiLight = new THREE.HemisphereLight(0xf8fafc, 0x334155, 1.05);
scene.add(hemiLight);
const dirLight1 = new THREE.DirectionalLight(0xffffff, 0.72);
dirLight1.position.set(2.5, 5.0, -3.0);
scene.add(dirLight1);
const dirLight2 = new THREE.DirectionalLight(0xe2e8f0, 0.42);
dirLight2.position.set(-3.5, 3.0, -6.5);
scene.add(dirLight2);

const maxAniso = renderer.capabilities.getMaxAnisotropy();

// ============================================================================
// Navigation, Lighting & Co-creation State
// ============================================================================
const nav = {
  yaw: 0,
  pitch: 0,
  velocity: new THREE.Vector3(),
  keys: new Set(),
  flyMode: false,
  seated: false,
  targetEyeY: STAND_HEIGHT,
  isPointerLocked: false,
  isDragging: false,
  lastPointerX: 0,
  lastPointerY: 0,
  hudHidden: false,
  autoMode: false,
  autoT: 0,
  renderMode: 'baked',
  coCreateMode: false,
  rowStates: [true, true, true, true],
};

const sharedRowUniforms = {
  uW1: { value: 1.0 },
  uW2: { value: 1.0 },
  uW3: { value: 1.0 },
  uW4: { value: 1.0 },
};

function lookAtTarget(pos, target) {
  camera.position.copy(pos);
  const dir = new THREE.Vector3().subVectors(target, pos).normalize();
  nav.yaw = Math.atan2(-dir.x, -dir.z);
  nav.pitch = Math.asin(THREE.MathUtils.clamp(dir.y, -0.99, 0.99));
  camera.rotation.set(nav.pitch, nav.yaw, 0, 'YXZ');
}

function goToPreset(idx) {
  const p = PRESETS[idx];
  if (!p) return;
  if (nav.autoMode) toggleAutoMode(false);
  lookAtTarget(p.pos, p.target);
  nav.targetEyeY = p.pos.y;
  nav.velocity.set(0, 0, 0);
  document.querySelectorAll('.preset-btn').forEach((btn, i) => {
    btn.classList.toggle('active', i === idx);
  });
}

lookAtTarget(PRESETS[0].pos, PRESETS[0].target);

// ============================================================================
// Additive HDR Lightmap Shader (matches Blender AgX Cycles output)
// ============================================================================
const LIGHTMAP_VERT = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const LIGHTMAP_FRAG = /* glsl */ `
  uniform sampler2D tBase;
  uniform sampler2D tRow1;
  uniform sampler2D tRow2;
  uniform sampler2D tRow3;
  uniform sampler2D tRow4;
  uniform float uW1;
  uniform float uW2;
  uniform float uW3;
  uniform float uW4;
  uniform float uMaxRad;
  varying vec2 vUv;

  vec3 decodeRad(vec3 c) {
    return pow(max(c, vec3(0.0)), vec3(2.2)) * uMaxRad;
  }

  void main() {
    vec3 lin = decodeRad(texture2D(tBase, vUv).rgb)
             + uW1 * decodeRad(texture2D(tRow1, vUv).rgb)
             + uW2 * decodeRad(texture2D(tRow2, vUv).rgb)
             + uW3 * decodeRad(texture2D(tRow3, vUv).rgb)
             + uW4 * decodeRad(texture2D(tRow4, vUv).rgb);
    gl_FragColor = vec4(lin, 1.0);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

function createAdditiveLightmapMaterial(passTextures, maxRad) {
  return new THREE.ShaderMaterial({
    uniforms: {
      tBase: { value: passTextures.base },
      tRow1: { value: passTextures.row1 },
      tRow2: { value: passTextures.row2 },
      tRow3: { value: passTextures.row3 },
      tRow4: { value: passTextures.row4 },
      uW1: sharedRowUniforms.uW1,
      uW2: sharedRowUniforms.uW2,
      uW3: sharedRowUniforms.uW3,
      uW4: sharedRowUniforms.uW4,
      uMaxRad: { value: maxRad },
    },
    vertexShader: LIGHTMAP_VERT,
    fragmentShader: LIGHTMAP_FRAG,
    side: THREE.DoubleSide,
    toneMapped: true,
  });
}

// ============================================================================
// Material Variants (Unlit / Wireframe / Random)
// ============================================================================
function getUnlitMaterial(objName, matName) {
  if (matName.includes('Glass_Frosted')) {
    return new THREE.MeshBasicMaterial({ color: 0xa4c4ba, transparent: true, opacity: 0.55, side: THREE.DoubleSide, depthWrite: false, toneMapped: false });
  }
  if (matName.includes('Glass_Obs')) {
    return new THREE.MeshBasicMaterial({ color: 0x7fa098, transparent: true, opacity: 0.42, side: THREE.DoubleSide, depthWrite: false, toneMapped: false });
  }
  if (matName.includes('Glass_Smoked')) {
    return new THREE.MeshBasicMaterial({ color: 0x1c1917, transparent: true, opacity: 0.65, side: THREE.DoubleSide, depthWrite: false, toneMapped: false });
  }
  let hex = 0xcfc4b4;
  if (objName.includes('Sofa_Blue') || objName.includes('Armchair_Blue')) hex = 0x1d4ed8;
  else if (objName.includes('Sofa_Pink')) hex = 0xb57282;
  else if (objName.startsWith('Floor_')) hex = 0xdad8d2;
  else if (objName.startsWith('Baseboard_')) hex = 0x261d19;
  else if (objName.includes('Door')) hex = 0x3b261e;
  else if (objName.startsWith('Ceiling_') || objName.startsWith('HVAC_')) hex = 0xe2e2de;
  else if (objName.startsWith('Troffer_')) hex = 0xffffff;
  else if (objName.startsWith('Pantry_')) hex = 0xcfb084;
  else if (objName.includes('Refrigerator') || objName.includes('Water_Dispenser')) hex = 0x9aa0a6;
  else if (objName.includes('Desk_Chair_')) hex = 0x26292e;
  else if (objName.includes('Study_Desk_') || objName.includes('Coffee_Table')) hex = 0xe6e4de;
  else if (objName.includes('Wet_Floor')) hex = 0xeab308;
  else if (objName.includes('Trash_Bin')) hex = 0x6b7280;
  else if (objName.includes('Bookshelf') || objName.includes('Cubby')) hex = 0xc4a47c;
  return new THREE.MeshBasicMaterial({ color: hex, side: THREE.FrontSide, toneMapped: false });
}

function getWireframeMaterial(objName, matName) {
  let hex = 0x94a3b8;
  if (matName.includes('Glass')) hex = 0x2dd4bf;
  else if (objName.startsWith('Movable_')) hex = 0x38bdf8;
  else if (objName.startsWith('Pantry_') || objName.includes('Refrigerator') || objName.includes('Water_Dispenser')) hex = 0xfbbf24;
  else if (objName.startsWith('Troffer_') || objName.startsWith('HVAC_')) hex = 0xe2e8f0;
  return new THREE.MeshBasicMaterial({ color: hex, wireframe: true, transparent: true, opacity: 0.85, toneMapped: false });
}

function getRandomMaterial(index, matName) {
  const hue = (index * 0.618033988749895) % 1.0;
  const col = new THREE.Color().setHSL(hue, 0.68, 0.52);
  const isGlass = matName.includes('Glass');
  return new THREE.MeshLambertMaterial({
    color: col, transparent: isGlass, opacity: isGlass ? 0.45 : 1.0,
    side: isGlass ? THREE.DoubleSide : THREE.FrontSide, depthWrite: !isGlass,
  });
}

// ============================================================================
// Asset Loading & Scene Preparation
// ============================================================================
const loadingOverlay = document.getElementById('loading-overlay');
const progressFill = document.getElementById('progress-fill');
const progressText = document.getElementById('progress-text');
const sceneToast = document.getElementById('scene-toast');
const sceneToastText = document.getElementById('scene-toast-text');
const sceneToastSpinner = document.getElementById('scene-toast-spinner');
const brandMetaEl = document.getElementById('brand-meta');

let toastTimer = null;
function showToast(msg, spin = false, ms = 2600) {
  sceneToastText.textContent = msg;
  sceneToastSpinner.style.display = spin ? 'block' : 'none';
  sceneToast.classList.remove('hidden');
  clearTimeout(toastTimer);
  if (ms > 0) toastTimer = setTimeout(() => sceneToast.classList.add('hidden'), ms);
}

const dracoLoader = new DRACOLoader();
dracoLoader.setDecoderPath('./draco/');
const gltfLoader = new GLTFLoader();
gltfLoader.setDRACOLoader(dracoLoader);
const textureLoader = new THREE.TextureLoader();

let roomState = null;

async function loadAllAssets() {
  const res = await fetch('./lightmaps/manifest.json');
  if (!res.ok) throw new Error(`Manifest HTTP ${res.status}`);
  const manifest = await res.json();
  const { passes, atlases, maxRad, coCreateFloorAtlas } = manifest;
  const allAtlases = coCreateFloorAtlas ? [...atlases, coCreateFloorAtlas] : [...atlases];
  const totalTex = passes.length * allAtlases.length;
  let loadedTex = 0;

  const updatePct = (val) => {
    const pct = Math.min(100, Math.round(val));
    progressFill.style.width = `${pct}%`;
    progressText.textContent = `${pct}%`;
  };

  const atlasTextures = {};
  allAtlases.forEach((a) => { atlasTextures[a] = {}; });

  const texPromises = [];
  for (const p of passes) {
    for (const a of allAtlases) {
      texPromises.push(new Promise((resolve, reject) => {
        textureLoader.load(
          `./lightmaps/${p}/${a}.webp`,
          (tex) => {
            tex.flipY = false;
            tex.colorSpace = THREE.NoColorSpace;
            tex.anisotropy = maxAniso;
            tex.wrapS = THREE.ClampToEdgeWrapping;
            tex.wrapT = THREE.ClampToEdgeWrapping;
            tex.needsUpdate = true;
            atlasTextures[a][p] = tex;
            loadedTex += 1;
            updatePct((loadedTex / totalTex) * 70);
            resolve();
          },
          undefined,
          reject
        );
      }));
    }
  }

  const glbPromise = new Promise((resolve, reject) => {
    gltfLoader.load(
      './models/mw527_common_room.glb',
      (gltf) => { updatePct(98); resolve(gltf); },
      (evt) => { if (evt.lengthComputable) updatePct(70 + (evt.loaded / evt.total) * 28); },
      reject
    );
  });

  const [, gltf] = await Promise.all([Promise.all(texPromises), glbPromise]);

  const atlasMaterials = {};
  for (const a of allAtlases) {
    atlasMaterials[a] = createAdditiveLightmapMaterial(atlasTextures[a], maxRad);
  }

  const meshes = [];
  const movableMeshes = [];
  const wallsFloorMeshes = [];
  const inspectables = [];
  const frostedGlassMeshes = [];
  const templates = {};
  let idx = 0;

  gltf.scene.traverse((obj) => {
    if (!obj.isMesh) return;
    const matName = obj.material?.name || '';
    const objName = obj.name || '';
    let bakedMat = obj.material;

    if (matName.includes('Mat_Baked_')) {
      const key = matName.replace(/^Mat_Baked_/, '');
      if (atlasMaterials[key]) {
        bakedMat = atlasMaterials[key];
        if (key === 'Atlas_WallsFloor') wallsFloorMeshes.push(obj);
      }
    } else if (matName.includes('Glass_Frosted')) {
      const frostTex = obj.material.map || obj.material.emissiveMap;
      if (frostTex) {
        frostTex.colorSpace = THREE.SRGBColorSpace;
        frostTex.anisotropy = maxAniso;
      }
      bakedMat = new THREE.MeshBasicMaterial({
        map: frostTex, color: 0xffffff, transparent: true, opacity: 0.94,
        side: THREE.DoubleSide, depthWrite: false, toneMapped: false,
      });
      frostedGlassMeshes.push(obj);
    } else if (matName.includes('Glass_ObsUpper')) {
      bakedMat = new THREE.MeshBasicMaterial({
        color: 0x6f8c84, transparent: true, opacity: 0.34,
        side: THREE.DoubleSide, depthWrite: false, toneMapped: false,
      });
    } else if (matName.includes('Glass_ObsLower')) {
      bakedMat = new THREE.MeshBasicMaterial({
        color: 0x9db0ab, transparent: true, opacity: 0.68,
        side: THREE.DoubleSide, depthWrite: false, toneMapped: false,
      });
    } else if (matName.includes('Glass_Smoked')) {
      bakedMat = new THREE.MeshBasicMaterial({
        color: 0x221f1c, transparent: true, opacity: 0.72,
        side: THREE.DoubleSide, depthWrite: false, toneMapped: false,
      });
    }

    obj.material = bakedMat;
    obj.userData.materials = {
      baked: bakedMat,
      bakedNoc: (atlasMaterials[coCreateFloorAtlas] && matName.includes('Atlas_WallsFloor'))
        ? atlasMaterials[coCreateFloorAtlas]
        : bakedMat,
      unlit: getUnlitMaterial(objName, matName),
      wireframe: getWireframeMaterial(objName, matName),
      random: getRandomMaterial(idx++, matName),
    };
    meshes.push(obj);
    inspectables.push(obj);
    if (objName.startsWith('Movable_')) movableMeshes.push(obj);

    // Save clean template references for Co-creation default spawns
    if (objName.startsWith('Movable_Armchair_Blue_01')) templates.blue_armchair = obj;
    if (objName.startsWith('Movable_Sofa_Blue_3Seat')) templates.blue_sofa = obj;
    if (objName.startsWith('Movable_Sofa_Pink_2Seat')) templates.pink_sofa = obj;
    if (objName.startsWith('Movable_Coffee_Table_White')) templates.coffee_table = obj;
    if (objName.startsWith('Movable_Study_Desk_02')) templates.study_desk = obj;
    if (objName.startsWith('Movable_Desk_Chair_02')) templates.desk_chair = obj;
  });

  scene.add(gltf.scene);
  roomState = {
    root: gltf.scene,
    meshes,
    movableMeshes,
    wallsFloorMeshes,
    inspectables,
    frostedGlassMeshes,
    templates,
    atlasMaterials,
    coCreateFloorAtlas,
  };

  updatePct(100);
  setTimeout(() => loadingOverlay.classList.add('hidden'), 260);
  updateBrandMeta();

  // Optional URL query deep-links (?preset=1&rows=0011&mode=wireframe&cocreate=1&spawn=whiteboard,plant)
  const qp = new URLSearchParams(window.location.search);
  if (qp.has('preset')) goToPreset(Number(qp.get('preset')));
  if (qp.has('rows')) {
    const bits = qp.get('rows').padEnd(4, '1').slice(0, 4);
    nav.rowStates = [...bits].map((c) => c === '1');
    applyLightStates();
  }
  if (qp.get('cocreate') === '1') toggleCoCreateMode(true);
  if (qp.has('spawn')) {
    qp.get('spawn').split(',').filter(Boolean).forEach((k) => spawnDefaultItem(k.trim()));
  }
  if (qp.has('mode')) setRenderMode(qp.get('mode'));
}

// ============================================================================
// Lighting Toggles & Shading Modes
// ============================================================================
function updateBrandMeta() {
  const onCount = nav.rowStates.filter(Boolean).length;
  const lightLabel = onCount === 4 ? 'All Lights On' : onCount === 0 ? 'All Lights Off' : `${onCount}/4 Rows On`;
  const modeLabel = nav.coCreateMode ? 'Co-creation' : 'HKU Meng Wah';
  brandMetaEl.textContent = `${modeLabel} • ${lightLabel}`;
}

function applyLightStates() {
  sharedRowUniforms.uW1.value = nav.rowStates[0] ? 1.0 : 0.0;
  sharedRowUniforms.uW2.value = nav.rowStates[1] ? 1.0 : 0.0;
  sharedRowUniforms.uW3.value = nav.rowStates[2] ? 1.0 : 0.0;
  sharedRowUniforms.uW4.value = nav.rowStates[3] ? 1.0 : 0.0;

  document.querySelectorAll('.light-btn').forEach((btn) => {
    const r = Number(btn.dataset.row);
    btn.classList.toggle('active', nav.rowStates[r]);
  });
  const allBtn = document.getElementById('btn-lights-all');
  const anyOn = nav.rowStates.some(Boolean);
  allBtn.textContent = anyOn ? 'All Off (0)' : 'All On (0)';
  updateBrandMeta();
}

function toggleLightRow(r) {
  nav.rowStates[r] = !nav.rowStates[r];
  applyLightStates();
}

function toggleAllLights() {
  const anyOn = nav.rowStates.some(Boolean);
  nav.rowStates = [!anyOn, !anyOn, !anyOn, !anyOn];
  applyLightStates();
}

function setRenderMode(mode) {
  if (!RENDER_MODES.includes(mode)) return;
  nav.renderMode = mode;
  scene.background.set(mode === 'wireframe' ? 0x0a0e16 : 0x141820);
  if (roomState) {
    for (const m of roomState.meshes) {
      if (mode === 'baked' && nav.coCreateMode && roomState.wallsFloorMeshes.includes(m)) {
        m.material = m.userData.materials.bakedNoc;
      } else {
        m.material = m.userData.materials[mode];
      }
    }
  }
  applyRenderModeToCoCreateItems(mode);
  document.querySelectorAll('.mode-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.renderMode === mode);
  });
}

// ============================================================================
// Co-creation Studio (B) — Clear Movable Furniture, Swap to Clean Floor, Decorate
// ============================================================================
const coCreateGroup = new THREE.Group();
scene.add(coCreateGroup);
const placedItems = [];
let selectedItem = null;
let itemSeq = 1;
let pendingStickImage = null;

const transformControls = new TransformControls(camera, renderer.domElement);
transformControls.setSize(0.75);
scene.add(transformControls.getHelper());

const selectionBox = new THREE.BoxHelper(new THREE.Object3D(), 0x38bdf8);
selectionBox.visible = false;
scene.add(selectionBox);

transformControls.addEventListener('dragging-changed', (e) => {
  if (e.value) nav.keys.clear();
  nav.isDragging = e.value ? false : nav.isDragging;
});
transformControls.addEventListener('objectChange', () => {
  if (selectedItem) {
    selectionBox.setFromObject(selectedItem);
    const s = selectedItem.scale.x;
    document.getElementById('cc-scale-slider').value = THREE.MathUtils.clamp(s, 0.2, 3.5);
    document.getElementById('cc-scale-val').textContent = `${s.toFixed(2)}×`;
  }
});

function setTransformMode(tmode) {
  transformControls.setMode(tmode);
  document.querySelectorAll('.cc-tmode-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.tmode === tmode);
  });
}

function selectItem(obj) {
  selectedItem = obj;
  const selPanel = document.getElementById('cc-selection');
  if (!obj) {
    transformControls.detach();
    selectionBox.visible = false;
    selPanel.classList.add('hidden');
  } else {
    transformControls.attach(obj);
    selectionBox.setFromObject(obj);
    selectionBox.visible = true;
    selPanel.classList.remove('hidden');
    document.getElementById('cc-sel-name').textContent = obj.userData.label || obj.name;
    const s = obj.scale.x;
    document.getElementById('cc-scale-slider').value = THREE.MathUtils.clamp(s, 0.2, 3.5);
    document.getElementById('cc-scale-val').textContent = `${s.toFixed(2)}×`;
    document.getElementById('btn-restick').classList.toggle('hidden', !obj.userData.isImagePlane);
  }
  refreshPlacedList();
}

function refreshPlacedList() {
  document.getElementById('cc-count').textContent = String(placedItems.length);
  const listEl = document.getElementById('cc-items-list');
  if (placedItems.length === 0) {
    listEl.innerHTML = '<div class="cc-empty-hint">No items placed yet.</div>';
    return;
  }
  listEl.innerHTML = '';
  for (const item of placedItems) {
    const row = document.createElement('div');
    row.className = 'cc-item-row' + (item === selectedItem ? ' active' : '');
    row.textContent = item.userData.label || item.name;
    row.addEventListener('click', () => selectItem(item));
    listEl.appendChild(row);
  }
}

function applyRenderModeToCoCreateItems(mode) {
  for (const root of placedItems) {
    root.traverse((ch) => {
      if (!ch.isMesh) return;
      if (!ch.userData.origMat) ch.userData.origMat = ch.material;
      if (mode === 'baked' || mode === 'unlit') {
        ch.material = ch.userData.origMat;
      } else if (mode === 'wireframe') {
        ch.material = new THREE.MeshBasicMaterial({ color: 0x38bdf8, wireframe: true, toneMapped: false });
      } else if (mode === 'random') {
        ch.material = new THREE.MeshLambertMaterial({ color: new THREE.Color().setHSL(Math.random(), 0.7, 0.55) });
      }
    });
  }
}

function snapToFloor(obj) {
  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  if (!box.isEmpty()) obj.position.y -= box.min.y;
  selectionBox.setFromObject(obj);
}

function getSpawnPosition(dist = 2.4) {
  const fwd = new THREE.Vector3(0, 0, -1).applyEuler(new THREE.Euler(0, nav.yaw, 0));
  const p = camera.position.clone().addScaledVector(fwd, dist);
  p.x = THREE.MathUtils.clamp(p.x, ROOM.xMin + 0.65, ROOM.xMax - 0.65);
  p.z = THREE.MathUtils.clamp(p.z, ROOM.zMin + 0.65, ROOM.zMax - 0.65);
  p.y = 0;
  return p;
}

function registerPlacedItem(obj, label) {
  obj.userData.label = label;
  obj.userData.isCoCreate = true;
  obj.traverse((ch) => { if (ch.isMesh) ch.userData.origMat = ch.material; });
  coCreateGroup.add(obj);
  placedItems.push(obj);
  applyRenderModeToCoCreateItems(nav.renderMode);
  selectItem(obj);
}

function spawnDefaultItem(kind) {
  const group = new THREE.Group();
  const labelMap = {
    blue_armchair: 'Blue Armchair',
    blue_sofa: 'Blue 3-Seater',
    pink_sofa: 'Pink 2-Seater',
    coffee_table: 'Coffee Table',
    study_desk: 'Study Desk',
    desk_chair: 'Office Chair',
    whiteboard: 'Whiteboard',
    plant: 'Potted Plant',
  };

  if (kind === 'whiteboard') {
    const frameMat = new THREE.MeshStandardMaterial({ color: 0x9ca3af, metalness: 0.7, roughness: 0.3 });
    const boardMat = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.22 });
    const legMat = new THREE.MeshStandardMaterial({ color: 0x374151, metalness: 0.5, roughness: 0.4 });
    // Double-sided white dry-erase board framed by aluminum perimeter rim strips
    const board = new THREE.Mesh(new THREE.BoxGeometry(1.50, 0.96, 0.036), boardMat);
    board.position.y = 1.28;
    const topRim = new THREE.Mesh(new THREE.BoxGeometry(1.56, 0.035, 0.05), frameMat);
    topRim.position.set(0, 1.775, 0);
    const botRim = new THREE.Mesh(new THREE.BoxGeometry(1.56, 0.04, 0.09), frameMat);
    botRim.position.set(0, 0.785, 0);
    const leftRim = new THREE.Mesh(new THREE.BoxGeometry(0.035, 1.02, 0.05), frameMat);
    leftRim.position.set(-0.765, 1.28, 0);
    const rightRim = leftRim.clone();
    rightRim.position.x = 0.765;
    const legL = new THREE.Mesh(new THREE.BoxGeometry(0.04, 1.74, 0.04), legMat);
    legL.position.set(-0.78, 0.87, 0);
    const legR = legL.clone();
    legR.position.x = 0.78;
    const footL = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, 0.52), legMat);
    footL.position.set(-0.78, 0.025, 0);
    const footR = footL.clone();
    footR.position.x = 0.78;
    group.add(board, topRim, botRim, leftRim, rightRim, legL, legR, footL, footR);
  } else if (kind === 'plant') {
    const potMat = new THREE.MeshStandardMaterial({ color: 0xe7e5e4, roughness: 0.7 });
    const soilMat = new THREE.MeshStandardMaterial({ color: 0x451a03, roughness: 0.95 });
    const leafMat = new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.65 });
    const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.14, 0.34, 16), potMat);
    pot.position.y = 0.17;
    const soil = new THREE.Mesh(new THREE.CylinderGeometry(0.165, 0.165, 0.02, 16), soilMat);
    soil.position.y = 0.335;
    group.add(pot, soil);
    for (let i = 0; i < 6; i++) {
      const leaf = new THREE.Mesh(new THREE.DodecahedronGeometry(0.14, 1), leafMat);
      const a = (i / 6) * Math.PI * 2;
      leaf.position.set(Math.cos(a) * 0.11, 0.52 + (i % 2) * 0.14, Math.sin(a) * 0.11);
      leaf.scale.set(0.9, 1.35, 0.9);
      group.add(leaf);
    }
  } else {
    // Clean standalone PBR proxies matching MW 527 proportions & colors
    const makeFabric = (hex) => new THREE.MeshStandardMaterial({ color: hex, roughness: 0.88 });
    const makeWood = (hex) => new THREE.MeshStandardMaterial({ color: hex, roughness: 0.38 });
    const makeMetal = (hex) => new THREE.MeshStandardMaterial({ color: hex, metalness: 0.75, roughness: 0.28 });

    if (kind === 'blue_armchair') {
      const m = makeFabric(0x1642ad);
      const base = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.32, 0.74), m); base.position.y = 0.16;
      const armL = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.60, 0.78), m); armL.position.set(-0.33, 0.30, 0);
      const armR = armL.clone(); armR.position.x = 0.33;
      const back = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.44, 0.22), m); back.position.set(0, 0.52, -0.26);
      group.add(base, armL, armR, back);
    } else if (kind === 'blue_sofa') {
      const m = makeFabric(0x1642ad);
      const base = new THREE.Mesh(new THREE.BoxGeometry(1.58, 0.32, 0.74), m); base.position.y = 0.18;
      const armL = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.56, 0.78), m); armL.position.set(-0.86, 0.32, 0);
      const armR = armL.clone(); armR.position.x = 0.86;
      const back = new THREE.Mesh(new THREE.BoxGeometry(1.58, 0.42, 0.22), m); back.position.set(0, 0.52, -0.26);
      group.add(base, armL, armR, back);
    } else if (kind === 'pink_sofa') {
      const m = makeFabric(0xa65e6d);
      const base = new THREE.Mesh(new THREE.BoxGeometry(1.24, 0.32, 0.74), m); base.position.y = 0.16;
      const armL = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.56, 0.76), m); armL.position.set(-0.695, 0.28, 0);
      const armR = armL.clone(); armR.position.x = 0.695;
      const back = new THREE.Mesh(new THREE.BoxGeometry(1.24, 0.42, 0.22), m); back.position.set(0, 0.51, -0.26);
      group.add(base, armL, armR, back);
    } else if (kind === 'coffee_table') {
      const m = makeWood(0xebe9e2);
      const top = new THREE.Mesh(new THREE.BoxGeometry(1.18, 0.05, 0.78), m); top.position.y = 0.415;
      group.add(top);
      for (const sx of [-0.55, 0.55]) for (const sz of [-0.35, 0.35]) {
        const leg = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.39, 0.05), m);
        leg.position.set(sx, 0.195, sz);
        group.add(leg);
      }
    } else if (kind === 'study_desk') {
      const topM = makeWood(0xd8d7d2);
      const legM = makeMetal(0x64748b);
      const top = new THREE.Mesh(new THREE.BoxGeometry(1.60, 0.035, 0.72), topM); top.position.y = 0.722;
      group.add(top);
      for (const sx of [-0.72, 0.72]) {
        const leg = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.705, 0.05), legM); leg.position.set(sx, 0.352, 0);
        const foot = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.04, 0.64), legM); foot.position.set(sx, 0.02, 0);
        group.add(leg, foot);
      }
    } else if (kind === 'desk_chair') {
      const seatM = makeFabric(0x1f2937);
      const legM = makeMetal(0x334155);
      const seat = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.06, 0.44), seatM); seat.position.y = 0.45;
      const back = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.40, 0.05), seatM); back.position.set(0, 0.70, -0.20);
      group.add(seat, back);
      for (const sx of [-0.20, 0.20]) for (const sz of [-0.19, 0.19]) {
        const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.44, 8), legM);
        leg.position.set(sx, 0.22, sz);
        group.add(leg);
      }
    }
  }

  group.position.copy(getSpawnPosition(kind === 'whiteboard' ? 3.1 : 2.3));
  group.rotation.y = nav.yaw + Math.PI;
  snapToFloor(group);
  registerPlacedItem(group, `${labelMap[kind] || kind} #${itemSeq++}`);
}

function toggleCoCreateMode(force) {
  const next = typeof force === 'boolean' ? force : !nav.coCreateMode;
  nav.coCreateMode = next;
  if (next && nav.autoMode) toggleAutoMode(false);

  document.getElementById('btn-cocreate').classList.toggle('active', next);
  document.getElementById('cocreate-panel').classList.toggle('hidden', !next);

  if (roomState) {
    for (const m of roomState.movableMeshes) {
      m.visible = !next;
    }
    if (nav.renderMode === 'baked') {
      for (const m of roomState.wallsFloorMeshes) {
        m.material = next ? m.userData.materials.bakedNoc : m.userData.materials.baked;
      }
    }
  }
  if (!next) {
    selectItem(null);
    pendingStickImage = null;
    document.getElementById('cc-stick-banner').classList.add('hidden');
  }
  updateBrandMeta();
  showToast(next ? 'Co-creation Mode ON — clean floor ready!' : 'Co-creation Mode OFF', false, 2000);
}

// Import 3D models (.glb, .gltf, .obj, .stl)
const objLoader = new OBJLoader();
const stlLoader = new STLLoader();

function importModelFile(file) {
  const ext = file.name.split('.').pop().toLowerCase();
  const url = URL.createObjectURL(file);
  const done = (loadedObj) => {
    URL.revokeObjectURL(url);
    const box = new THREE.Box3().setFromObject(loadedObj);
    const size = box.getSize(new THREE.Vector3());
    const maxDim = Math.max(size.x, size.y, size.z, 0.001);
    const scale = maxDim > 2.4 ? 1.4 / maxDim : maxDim < 0.15 ? 0.8 / maxDim : 1.0;
    loadedObj.scale.multiplyScalar(scale);
    const wrap = new THREE.Group();
    wrap.add(loadedObj);
    wrap.position.copy(getSpawnPosition(2.3));
    snapToFloor(wrap);
    if (!nav.coCreateMode) toggleCoCreateMode(true);
    registerPlacedItem(wrap, `${file.name} #${itemSeq++}`);
    showToast(`Imported ${file.name}`, false, 2000);
  };
  if (ext === 'glb' || ext === 'gltf') {
    gltfLoader.load(url, (gltf) => done(gltf.scene), undefined, () => showToast('Model import failed'));
  } else if (ext === 'obj') {
    objLoader.load(url, done, undefined, () => showToast('OBJ import failed'));
  } else if (ext === 'stl') {
    stlLoader.load(url, (geom) => {
      const m = new THREE.Mesh(geom, new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.45 }));
      done(m);
    }, undefined, () => showToast('STL import failed'));
  }
}

function importImageFile(file) {
  const url = URL.createObjectURL(file);
  const img = new Image();
  img.onload = () => {
    const tex = new THREE.Texture(img);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    const aspect = img.naturalWidth / Math.max(1, img.naturalHeight);
    pendingStickImage = { tex, aspect, name: file.name };
    if (!nav.coCreateMode) toggleCoCreateMode(true);
    document.getElementById('cc-stick-banner').classList.remove('hidden');
    showToast('Click any surface to stick the image', false, 3500);
  };
  img.src = url;
}

// Raycast helper for selecting Co-creation items or sticking images
const raycaster = new THREE.Raycaster();
const ndc = new THREE.Vector2();

function handleCanvasPick(evt) {
  if (!nav.coCreateMode) return;
  const rect = canvas.getBoundingClientRect();
  ndc.x = ((evt.clientX - rect.left) / rect.width) * 2 - 1;
  ndc.y = -((evt.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(ndc, camera);

  if (pendingStickImage && roomState) {
    const targets = roomState.meshes.filter((m) => m.visible);
    const hits = raycaster.intersectObjects(targets, false);
    if (hits.length > 0) {
      const hit = hits[0];
      const h = 0.85;
      const w = h * pendingStickImage.aspect;
      const mat = new THREE.MeshBasicMaterial({
        map: pendingStickImage.tex, transparent: true, side: THREE.DoubleSide, toneMapped: false,
      });
      const plane = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
      const n = hit.face.normal.clone().transformDirection(hit.object.matrixWorld).normalize();
      plane.position.copy(hit.point).addScaledVector(n, 0.015);
      plane.lookAt(plane.position.clone().add(n));
      plane.userData.isImagePlane = true;
      registerPlacedItem(plane, `Image: ${pendingStickImage.name}`);
      pendingStickImage = null;
      document.getElementById('cc-stick-banner').classList.add('hidden');
      return;
    }
  }

  const hits = raycaster.intersectObjects(placedItems, true);
  if (hits.length > 0) {
    let curr = hits[0].object;
    while (curr && !curr.userData.isCoCreate) curr = curr.parent;
    if (curr) selectItem(curr);
  }
}

// Screenshot (K)
function captureScreenshot() {
  const prevGizmo = transformControls.getHelper().visible;
  const prevBox = selectionBox.visible;
  transformControls.getHelper().visible = false;
  selectionBox.visible = false;
  renderer.render(scene, camera);
  const dataUrl = canvas.toDataURL('image/png');
  transformControls.getHelper().visible = prevGizmo;
  selectionBox.visible = prevBox;

  const flash = document.getElementById('shutter-flash');
  flash.classList.add('flash');
  setTimeout(() => flash.classList.remove('flash'), 220);

  const stamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 15);
  const a = document.createElement('a');
  a.href = dataUrl;
  a.download = `MW527_Common_Room_${stamp}.png`;
  a.click();
  showToast('Screenshot saved!', false, 1800);
}

// ============================================================================
// Auto Pan, UI Wiring & Keyboard Controls
// ============================================================================
function toggleAutoMode(force) {
  const next = typeof force === 'boolean' ? force : !nav.autoMode;
  nav.autoMode = next;
  document.getElementById('btn-auto').classList.toggle('active', next);
  if (next) nav.velocity.set(0, 0, 0);
}

function toggleHUD(force) {
  nav.hudHidden = typeof force === 'boolean' ? force : !nav.hudHidden;
  document.getElementById('hud').classList.toggle('hidden', nav.hudHidden);
  document.getElementById('btn-show-hud').classList.toggle('hidden', !nav.hudHidden);
}

document.querySelectorAll('.preset-btn').forEach((btn) => {
  btn.addEventListener('click', () => goToPreset(Number(btn.dataset.preset)));
});
document.querySelectorAll('.mode-btn').forEach((btn) => {
  btn.addEventListener('click', () => setRenderMode(btn.dataset.renderMode));
});
document.querySelectorAll('.light-btn').forEach((btn) => {
  btn.addEventListener('click', () => toggleLightRow(Number(btn.dataset.row)));
});
document.getElementById('btn-lights-all').addEventListener('click', toggleAllLights);
document.getElementById('btn-auto').addEventListener('click', () => toggleAutoMode());
document.getElementById('btn-cocreate').addEventListener('click', () => toggleCoCreateMode());
document.getElementById('btn-screenshot').addEventListener('click', captureScreenshot);
document.getElementById('btn-hud').addEventListener('click', () => toggleHUD(true));
document.getElementById('btn-show-hud').addEventListener('click', () => toggleHUD(false));
document.getElementById('btn-mode').addEventListener('click', () => {
  nav.flyMode = !nav.flyMode;
  document.getElementById('mode-badge').textContent = nav.flyMode ? 'FLY' : 'WALK';
});
document.getElementById('btn-height').addEventListener('click', () => {
  nav.seated = !nav.seated;
  nav.targetEyeY = nav.seated ? SIT_HEIGHT : STAND_HEIGHT;
  document.getElementById('btn-height').textContent = nav.seated ? 'Stand (C)' : 'Sit (C)';
});

document.querySelectorAll('[data-spawn]').forEach((btn) => {
  btn.addEventListener('click', () => spawnDefaultItem(btn.dataset.spawn));
});
document.querySelectorAll('.cc-tmode-btn').forEach((btn) => {
  btn.addEventListener('click', () => setTransformMode(btn.dataset.tmode));
});
document.getElementById('btn-import-model').addEventListener('click', () => document.getElementById('input-import-model').click());
document.getElementById('input-import-model').addEventListener('change', (e) => {
  for (const f of e.target.files) importModelFile(f);
  e.target.value = '';
});
document.getElementById('btn-import-image').addEventListener('click', () => document.getElementById('input-import-image').click());
document.getElementById('input-import-image').addEventListener('change', (e) => {
  if (e.target.files[0]) importImageFile(e.target.files[0]);
  e.target.value = '';
});
document.getElementById('btn-cancel-stick').addEventListener('click', () => {
  pendingStickImage = null;
  document.getElementById('cc-stick-banner').classList.add('hidden');
});
document.getElementById('cc-scale-slider').addEventListener('input', (e) => {
  if (!selectedItem) return;
  const s = Number(e.target.value);
  selectedItem.scale.setScalar(s);
  document.getElementById('cc-scale-val').textContent = `${s.toFixed(2)}×`;
  selectionBox.setFromObject(selectedItem);
});
document.querySelectorAll('[data-rot]').forEach((btn) => {
  btn.addEventListener('click', () => {
    if (!selectedItem) return;
    selectedItem.rotation.y += THREE.MathUtils.degToRad(Number(btn.dataset.rot));
    selectionBox.setFromObject(selectedItem);
  });
});
document.getElementById('btn-snap-floor').addEventListener('click', () => { if (selectedItem) snapToFloor(selectedItem); });
document.getElementById('btn-duplicate').addEventListener('click', () => {
  if (!selectedItem) return;
  const clone = selectedItem.clone();
  clone.position.x += 0.35;
  registerPlacedItem(clone, `${selectedItem.userData.label} copy`);
});
document.getElementById('btn-delete').addEventListener('click', () => {
  if (!selectedItem) return;
  const idx = placedItems.indexOf(selectedItem);
  if (idx >= 0) placedItems.splice(idx, 1);
  coCreateGroup.remove(selectedItem);
  selectItem(null);
});
document.getElementById('btn-clear-all').addEventListener('click', () => {
  while (placedItems.length > 0) coCreateGroup.remove(placedItems.pop());
  selectItem(null);
});

// Drag & Drop support
canvas.addEventListener('dragover', (e) => e.preventDefault());
canvas.addEventListener('drop', (e) => {
  e.preventDefault();
  for (const f of e.dataTransfer.files) {
    if (f.type.startsWith('image/')) importImageFile(f);
    else importModelFile(f);
  }
});

// Pointer Look
let pointerDownPos = { x: 0, y: 0 };
canvas.addEventListener('pointerdown', (e) => {
  pointerDownPos = { x: e.clientX, y: e.clientY };
  nav.isDragging = true;
  nav.lastPointerX = e.clientX;
  nav.lastPointerY = e.clientY;
});
window.addEventListener('pointermove', (e) => {
  if (!nav.isDragging) return;
  const dx = e.clientX - nav.lastPointerX;
  const dy = e.clientY - nav.lastPointerY;
  nav.lastPointerX = e.clientX;
  nav.lastPointerY = e.clientY;
  if (Math.abs(dx) + Math.abs(dy) > 1 && nav.autoMode) toggleAutoMode(false);
  nav.yaw -= dx * 0.0034;
  nav.pitch = THREE.MathUtils.clamp(nav.pitch - dy * 0.0034, -1.35, 1.35);
  camera.rotation.set(nav.pitch, nav.yaw, 0, 'YXZ');
});
window.addEventListener('pointerup', (e) => {
  const moved = Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y);
  nav.isDragging = false;
  if (moved < 5 && e.target === canvas) handleCanvasPick(e);
});

window.addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT') return;
  nav.keys.add(e.code);
  const kc = document.querySelector(`.keycap[data-key="${e.code}"]`);
  if (kc) kc.classList.add('active');

  if (e.code === 'Digit1') goToPreset(0);
  else if (e.code === 'Digit2') goToPreset(1);
  else if (e.code === 'Digit3') goToPreset(2);
  else if (e.code === 'Digit4') goToPreset(3);
  else if (e.code === 'Digit5') goToPreset(4);
  else if (e.code === 'Digit6') toggleLightRow(0);
  else if (e.code === 'Digit7') toggleLightRow(1);
  else if (e.code === 'Digit8') toggleLightRow(2);
  else if (e.code === 'Digit9') toggleLightRow(3);
  else if (e.code === 'Digit0') toggleAllLights();
  else if (e.code === 'KeyP') toggleAutoMode();
  else if (e.code === 'KeyB') toggleCoCreateMode();
  else if (e.code === 'KeyK') captureScreenshot();
  else if (e.code === 'KeyH') toggleHUD();
  else if (e.code === 'KeyM') {
    const nxt = (RENDER_MODES.indexOf(nav.renderMode) + 1) % RENDER_MODES.length;
    setRenderMode(RENDER_MODES[nxt]);
  } else if (e.code === 'KeyF') {
    nav.flyMode = !nav.flyMode;
    document.getElementById('mode-badge').textContent = nav.flyMode ? 'FLY' : 'WALK';
  } else if (e.code === 'KeyC') {
    nav.seated = !nav.seated;
    nav.targetEyeY = nav.seated ? SIT_HEIGHT : STAND_HEIGHT;
    document.getElementById('btn-height').textContent = nav.seated ? 'Stand (C)' : 'Sit (C)';
  } else if (nav.coCreateMode && selectedItem) {
    if (e.code === 'KeyG') setTransformMode('translate');
    else if (e.code === 'KeyR') setTransformMode('rotate');
    else if (e.code === 'KeyU') setTransformMode('scale');
    else if (e.code === 'Delete' || e.code === 'Backspace') {
      const idx = placedItems.indexOf(selectedItem);
      if (idx >= 0) placedItems.splice(idx, 1);
      coCreateGroup.remove(selectedItem);
      selectItem(null);
    }
  }
  if (e.code === 'Escape' && pendingStickImage) {
    pendingStickImage = null;
    document.getElementById('cc-stick-banner').classList.add('hidden');
  }
});

window.addEventListener('keyup', (e) => {
  nav.keys.delete(e.code);
  const kc = document.querySelector(`.keycap[data-key="${e.code}"]`);
  if (kc) kc.classList.remove('active');
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ============================================================================
// 2D Floorplan Minimap (MW 527 Common Room)
// ============================================================================
const minimap = document.getElementById('minimap');
const mctx = minimap.getContext('2d');

function drawMinimap() {
  const W = minimap.width, H = minimap.height;
  mctx.clearRect(0, 0, W, H);
  const pad = 12;
  const toX = (x) => pad + ((x - ROOM.xMin) / (ROOM.xMax - ROOM.xMin)) * (W - pad * 2);
  const toY = (z) => pad + ((z - ROOM.zMin) / (ROOM.zMax - ROOM.zMin)) * (H - pad * 2);

  // Room floor
  mctx.fillStyle = 'rgba(30, 41, 59, 0.72)';
  mctx.fillRect(toX(ROOM.xMin), toY(ROOM.zMin), toX(ROOM.xMax) - toX(ROOM.xMin), toY(ROOM.zMax) - toY(ROOM.zMin));

  // Glass walls highlight (front X=-1.4..+3.6 + full right wall Z=0..-6.0)
  mctx.strokeStyle = 'rgba(94, 234, 212, 0.78)';
  mctx.lineWidth = 2.5;
  mctx.beginPath();
  mctx.moveTo(toX(-1.40), toY(0)); mctx.lineTo(toX(3.6), toY(0)); mctx.lineTo(toX(3.6), toY(-6.0));
  mctx.stroke();

  // Left observation window highlight
  mctx.strokeStyle = 'rgba(148, 210, 200, 0.65)';
  mctx.lineWidth = 2.5;
  mctx.beginPath();
  mctx.moveTo(toX(-3.6), toY(-2.55)); mctx.lineTo(toX(-3.6), toY(-5.20));
  mctx.stroke();

  // Fixed BACK-WALL pantry counter, water dispenser & fridge (Z = -6.0 .. -5.4)
  mctx.fillStyle = 'rgba(217, 179, 130, 0.78)';
  mctx.fillRect(toX(-3.6), toY(-6.0), toX(-1.28) - toX(-3.6), toY(-5.40) - toY(-6.0));
  mctx.fillStyle = 'rgba(180, 195, 205, 0.85)';
  mctx.fillRect(toX(-1.24), toY(-5.96), toX(-0.82) - toX(-1.24), toY(-5.52) - toY(-5.96));
  mctx.fillStyle = 'rgba(148, 163, 184, 0.90)';
  mctx.fillRect(toX(-0.78), toY(-6.0), toX(-0.18) - toX(-0.78), toY(-5.38) - toY(-6.0));

  // Movable furniture (hidden in Co-creation Mode)
  if (!nav.coCreateMode) {
    // Pink sofa & glass side table along BACK WALL right next to fridge
    mctx.fillStyle = 'rgba(217, 119, 138, 0.85)';
    mctx.fillRect(toX(-0.10), toY(-5.97), toX(1.44) - toX(-0.10), toY(-5.19) - toY(-5.97));
    mctx.fillStyle = 'rgba(100, 116, 139, 0.85)';
    mctx.fillRect(toX(1.50), toY(-5.92), toX(2.02) - toX(1.50), toY(-5.40) - toY(-5.92));

    // Blue 3-seater, white coffee table & pair of blue armchairs
    mctx.fillStyle = 'rgba(59, 130, 246, 0.80)';
    mctx.fillRect(toX(0.05), toY(-0.92), toX(1.91) - toX(0.05), toY(-0.12) - toY(-0.92));
    mctx.fillRect(toX(-0.05), toY(-3.61), toX(0.75) - toX(-0.05), toY(-2.83) - toY(-3.61));
    mctx.fillRect(toX(0.80), toY(-3.61), toX(1.60) - toX(0.80), toY(-2.83) - toY(-3.61));
    mctx.fillStyle = 'rgba(241, 245, 249, 0.86)';
    mctx.fillRect(toX(0.39), toY(-2.26), toX(1.57) - toX(0.39), toY(-1.50) - toY(-2.26));

    // Round grey table on left wall
    mctx.fillStyle = 'rgba(180, 188, 196, 0.72)';
    mctx.beginPath();
    mctx.arc(toX(-3.14), toY(-1.90), 6, 0, Math.PI * 2);
    mctx.fill();

    // 3 Study desks along right glass wall
    mctx.fillStyle = 'rgba(203, 213, 225, 0.70)';
    mctx.fillRect(toX(2.84), toY(-2.10), toX(3.56) - toX(2.84), toY(-0.50) - toY(-2.10));
    mctx.fillRect(toX(2.84), toY(-3.74), toX(3.56) - toX(2.84), toY(-2.14) - toY(-3.74));
    mctx.fillRect(toX(2.96), toY(-5.38), toX(3.56) - toX(2.96), toY(-4.18) - toY(-5.38));
  }

  // 12 live ceiling troffer indicators (horizontal along X!)
  TROFFER_ROWS_POS.forEach((row, ri) => {
    const on = nav.rowStates[ri];
    mctx.fillStyle = on ? 'rgba(254, 249, 195, 0.92)' : 'rgba(71, 85, 105, 0.45)';
    for (const t of row) {
      mctx.fillRect(toX(t.x) - 6, toY(t.z) - 2, 12, 4);
    }
  });

  // Camera position & FOV cone
  const px = toX(camera.position.x), py = toY(camera.position.z);
  const fwdX = -Math.sin(nav.yaw), fwdZ = -Math.cos(nav.yaw);
  const ang = Math.atan2(fwdZ, fwdX);
  mctx.fillStyle = 'rgba(56, 189, 248, 0.28)';
  mctx.beginPath();
  mctx.moveTo(px, py);
  mctx.arc(px, py, 24, ang - 0.5, ang + 0.5);
  mctx.closePath();
  mctx.fill();
  mctx.fillStyle = '#38bdf8';
  mctx.beginPath();
  mctx.arc(px, py, 4, 0, Math.PI * 2);
  mctx.fill();
}

// ============================================================================
// Main Animation Loop
// ============================================================================
let lastTime = performance.now();

function animate(now) {
  requestAnimationFrame(animate);
  const dt = Math.min(0.05, (now - lastTime) / 1000);
  lastTime = now;

  if (nav.autoMode) {
    nav.autoT = (nav.autoT + dt * 0.028) % 1.0;
    const pos = AUTO_POS_CURVE.getPointAt(nav.autoT);
    const tgt = AUTO_TARGET_CURVE.getPointAt(nav.autoT);
    lookAtTarget(pos, tgt);
  } else {
    const speed = nav.keys.has('ShiftLeft') || nav.keys.has('ShiftRight') ? 3.8 : 2.1;
    const move = new THREE.Vector3();
    if (nav.keys.has('KeyW') || nav.keys.has('ArrowUp')) move.z -= 1;
    if (nav.keys.has('KeyS') || nav.keys.has('ArrowDown')) move.z += 1;
    if (nav.keys.has('KeyA') || nav.keys.has('ArrowLeft')) move.x -= 1;
    if (nav.keys.has('KeyD') || nav.keys.has('ArrowRight')) move.x += 1;
    if (move.lengthSq() > 0) {
      move.normalize().applyEuler(new THREE.Euler(0, nav.yaw, 0));
      camera.position.addScaledVector(move, speed * dt);
    }
    if (nav.flyMode) {
      if (nav.keys.has('KeyE') || nav.keys.has('Space')) camera.position.y += speed * 0.8 * dt;
      if (nav.keys.has('KeyQ')) camera.position.y -= speed * 0.8 * dt;
    } else {
      camera.position.y = THREE.MathUtils.lerp(camera.position.y, nav.targetEyeY, Math.min(1, dt * 8));
    }
    camera.position.x = THREE.MathUtils.clamp(camera.position.x, ROOM.xMin + WALL_MARGIN, ROOM.xMax - WALL_MARGIN);
    camera.position.z = THREE.MathUtils.clamp(camera.position.z, ROOM.zMin + WALL_MARGIN, ROOM.zMax - WALL_MARGIN);
    camera.position.y = THREE.MathUtils.clamp(camera.position.y, 0.35, ROOM.height - 0.22);
  }

  if (selectedItem && selectionBox.visible) selectionBox.setFromObject(selectedItem);
  drawMinimap();
  renderer.render(scene, camera);
}

requestAnimationFrame(animate);

// Debug hook for automated Playwright / headless browser inspection
window.__MW527__ = {
  goToPreset,
  toggleCoCreateMode,
  toggleLightRow,
  toggleAllLights,
  setRenderMode,
  spawnDefaultItem,
  captureScreenshot,
  getReady: () => Boolean(roomState),
};

loadAllAssets().catch((err) => {
  console.error(err);
  progressText.textContent = 'Error loading scene: ' + err.message;
});
