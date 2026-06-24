import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const app = document.getElementById("dream-maze-app");
const container = document.getElementById("scene");
const assetStatus = document.getElementById("asset-status");
const playerStatus = document.getElementById("player-status");
const goalStatus = document.getElementById("goal-status");
const victory = document.getElementById("victory");
const prefersReducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const requestedCharacterId = new URLSearchParams(location.search).get("character") || "aria";
let activeCharacterId = "aria";
let activeCharacterName = "Aria";

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0xd8c9e9, 0.025);

const camera = new THREE.OrthographicCamera(-9, 9, 6, -6, 0.1, 120);
const cameraTarget = new THREE.Vector3(0, 0.5, 0);
let cameraAngle = Math.PI / 4;
const cameraRadius = 16;

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(container.clientWidth, container.clientHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.domElement.tabIndex = 0;
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.copy(cameraTarget);
controls.enableDamping = true;
controls.enablePan = false;
controls.minZoom = 0.75;
controls.maxZoom = 1.8;
controls.minPolarAngle = Math.PI * 0.22;
controls.maxPolarAngle = Math.PI * 0.42;

scene.add(new THREE.HemisphereLight(0xfff4da, 0x6e6590, 2.5));
const keyLight = new THREE.DirectionalLight(0xffe0ad, 3.4);
keyLight.position.set(-9, 14, 8);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.camera.left = -14;
keyLight.shadow.camera.right = 14;
keyLight.shadow.camera.top = 14;
keyLight.shadow.camera.bottom = -14;
scene.add(keyLight);
const rimLight = new THREE.DirectionalLight(0xa6cfff, 1.5);
rimLight.position.set(8, 7, -11);
scene.add(rimLight);

const palette = [0xf0b9b4, 0xaed9dc, 0xf1d58b, 0xb8cfa5, 0xc7b2df];
const pathCells = new Map();
const orderedCells = [];
const addRun = (cells, height) => cells.forEach(([x, z]) => {
  const cell = { x, z, height };
  pathCells.set(`${x},${z}`, cell);
  orderedCells.push(cell);
});
addRun([[-5,4],[-4,4],[-3,4],[-2,4],[-1,4]], 0);
addRun([[0,4]], .35);
addRun([[1,4],[1,3],[1,2],[1,1],[1,0],[2,0],[3,0],[4,0],[5,0],[5,-1],[5,-2],[5,-3],[5,-4],[4,-4],[3,-4],[2,-4],[1,-4]], .7);
addRun([[0,-4]], .35);
addRun([[-1,-4],[-2,-4]], 0);
const startCell = orderedCells[0];
const goalCell = orderedCells[orderedCells.length - 1];

const modelManifestUrl = "/static/assets/dream_maze/manifest.json";
const modelRoot = "/static/assets/dream_maze/models/";
const loader = new GLTFLoader();
const templates = {};
const mechanisms = [];
const mechanismObjects = new Map();

function createMechanismState(id, type, position, {
  state = "idle",
  direction = null,
  collision = true,
  timing = {},
  animation = "idle",
  version = 1,
} = {}) {
  return {
    id,
    type,
    position: [...position],
    state,
    direction,
    collision,
    timing: { ...timing },
    animation,
    version,
  };
}

function initMechanismStates() {
  mechanisms.splice(0, mechanisms.length,
    createMechanismState("patrol_gate:dream", "patrol_gate", [3, 0], {
      state: "idle",
      direction: "E",
      collision: false,
      timing: { cycle_ms: 4800, warning_ms: 800 },
    }),
    createMechanismState("timer_wall:dream", "timer_wall", [5, -2], {
      state: "closed",
      collision: true,
      timing: { cycle_ms: 5600, open_ms: 2800 },
      animation: "close",
    }),
    createMechanismState("goal_gate:main", "goal_gate", [goalCell.x, goalCell.z], {
      state: "ready",
      collision: false,
      animation: "idle",
    }),
  );
}

function createEnergyMaterial(color, opacity = 1) {
  return new THREE.MeshStandardMaterial({
    color,
    emissive: color,
    emissiveIntensity: 1.5,
    transparent: opacity < 1,
    opacity,
    roughness: .28,
    metalness: .12,
  });
}

function publishMechanismDebug() {
  const snapshot = mechanisms.map(item => ({
    ...item,
    position: [...item.position],
    timing: { ...item.timing },
  }));
  window.__dreamMazeDebug = {
    ...(window.__dreamMazeDebug || {}),
    mechanisms: snapshot,
  };
  app.dataset.mechanismCount = String(snapshot.length);
  app.dataset.mechanismVersion = String(Math.max(...snapshot.map(item => item.version), 1));
  app.dataset.mechanisms = JSON.stringify(snapshot);
}

function buildMechanismVisuals() {
  initMechanismStates();

  const patrol = new THREE.Group();
  const patrolBody = templates.moving_block
    ? cloneAndTint(templates.moving_block, 0x9a8a80)
    : createFallbackBlock(0x9a8a80);
  patrolBody.scale.set(.72, 1.15, .72);
  const patrolCore = new THREE.Mesh(
    new THREE.OctahedronGeometry(.16),
    createEnergyMaterial(0x00ffff),
  );
  patrolCore.position.y = .72;
  patrol.add(patrolBody, patrolCore);
  patrol.position.set(3, surfaceY(pathCells.get("3,0")) + .02, 0);
  patrol.userData.core = patrolCore;
  scene.add(patrol);
  mechanismObjects.set("patrol_gate:dream", patrol);

  const timerWall = new THREE.Group();
  const wallMaterial = createEnergyMaterial(0x66d9ff, .48);
  wallMaterial.depthWrite = false;
  const wall = new THREE.Mesh(new THREE.BoxGeometry(.82, 1.18, .12), wallMaterial);
  wall.position.y = .58;
  const timerFrame = new THREE.LineSegments(
    new THREE.EdgesGeometry(wall.geometry),
    new THREE.LineBasicMaterial({ color: 0xd8f8ff, transparent: true, opacity: .92 }),
  );
  timerFrame.position.copy(wall.position);
  timerWall.add(wall, timerFrame);
  timerWall.position.set(5, surfaceY(pathCells.get("5,-2")) + .02, -2);
  timerWall.userData.wall = wall;
  timerWall.userData.frame = timerFrame;
  scene.add(timerWall);
  mechanismObjects.set("timer_wall:dream", timerWall);

  const goalGate = new THREE.Group();
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(.48, .075, 10, 32),
    createEnergyMaterial(0xffd36b),
  );
  ring.rotation.x = Math.PI / 2;
  ring.position.y = .72;
  goalGate.add(ring);
  goalGate.position.set(goalCell.x, surfaceY(goalCell), goalCell.z);
  goalGate.userData.ring = ring;
  scene.add(goalGate);
  mechanismObjects.set("goal_gate:main", goalGate);

  publishMechanismDebug();
}

function setMechanismState(mechanism, nextState, collision, animation) {
  if (mechanism.state === nextState && mechanism.collision === collision) return;
  mechanism.state = nextState;
  mechanism.collision = collision;
  mechanism.animation = animation;
  mechanism.version += 1;
  publishMechanismDebug();
}

function updateMechanisms(now) {
  const patrol = mechanisms.find(item => item.id === "patrol_gate:dream");
  const patrolObject = mechanismObjects.get(patrol?.id);
  if (patrol && patrolObject) {
    const phase = now % patrol.timing.cycle_ms;
    if (phase < 800) {
      setMechanismState(patrol, "warning", false, "warning");
      patrolObject.userData.core.material.color.set(0xffcc00);
      patrolObject.userData.core.material.emissive.set(0xffcc00);
      patrolObject.position.x = 3;
    } else if (phase < 2800) {
      setMechanismState(patrol, "moving", true, "move");
      patrolObject.userData.core.material.color.set(0xff3333);
      patrolObject.userData.core.material.emissive.set(0xff3333);
      patrolObject.position.x = 3 + Math.sin((phase - 800) / 2000 * Math.PI) * .36;
    } else {
      setMechanismState(patrol, "idle", false, "idle");
      patrolObject.userData.core.material.color.set(0x00ffff);
      patrolObject.userData.core.material.emissive.set(0x00ffff);
      patrolObject.position.x = 3;
    }
    patrolObject.userData.core.rotation.y += prefersReducedMotion ? 0 : .025;
  }

  const timerWall = mechanisms.find(item => item.id === "timer_wall:dream");
  const timerObject = mechanismObjects.get(timerWall?.id);
  if (timerWall && timerObject) {
    const closed = now % timerWall.timing.cycle_ms < timerWall.timing.open_ms;
    setMechanismState(timerWall, closed ? "closed" : "open", closed, closed ? "close" : "open");
    const targetOpacity = closed ? .48 : .06;
    timerObject.userData.wall.material.opacity += (targetOpacity - timerObject.userData.wall.material.opacity) * .12;
    timerObject.userData.frame.material.opacity += ((closed ? .92 : .12) - timerObject.userData.frame.material.opacity) * .12;
  }

  const goal = mechanisms.find(item => item.id === "goal_gate:main");
  const goalObject = mechanismObjects.get(goal?.id);
  if (goal && goalObject) {
    if (completed) setMechanismState(goal, "victory", false, "victory");
    const pulse = prefersReducedMotion ? 1 : 1 + Math.sin(now * .003) * .08;
    goalObject.userData.ring.scale.setScalar(pulse);
    goalObject.userData.ring.rotation.z += prefersReducedMotion ? 0 : .004;
  }
}

function blockingMechanismAt(cell) {
  return mechanisms.find(item =>
    item.collision &&
    item.position[0] === cell.x &&
    item.position[1] === cell.z
  );
}

function cloneAndTint(source, color) {
  const clone = source.clone(true);
  clone.traverse(child => {
    if (!child.isMesh) return;
    child.castShadow = true;
    child.receiveShadow = true;
    child.material = child.material.clone();
    child.material.color.lerp(new THREE.Color(color), .58);
    child.material.roughness = .82;
    child.material.metalness = 0;
  });
  return clone;
}

function normalizeModel(object, target = 1) {
  const box = new THREE.Box3().setFromObject(object);
  const size = box.getSize(new THREE.Vector3());
  const scale = target / Math.max(size.x, size.y, size.z, .001);
  object.scale.multiplyScalar(scale);
  const normalized = new THREE.Box3().setFromObject(object);
  const center = normalized.getCenter(new THREE.Vector3());
  object.position.x -= center.x;
  object.position.z -= center.z;
  object.position.y -= normalized.min.y;
  return object;
}

async function loadModels() {
  const manifest = await fetch(modelManifestUrl).then(response => {
    if (!response.ok) throw new Error(`manifest ${response.status}`);
    return response.json();
  });
  await Promise.all(Object.entries(manifest.assets).map(async ([id, entry]) => {
    try {
      const gltf = await loader.loadAsync(modelRoot + encodeURIComponent(entry.file));
      templates[id] = normalizeModel(gltf.scene, id === "tower" ? 4.6 : 1);
    } catch (error) {
      console.warn(`[DreamMaze] optional model failed: ${id}`, error);
    }
  }));
  return manifest;
}

function createFallbackBlock(color) {
  const material = new THREE.MeshStandardMaterial({ color, roughness: .86, flatShading: true });
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(.9, .58, .9, 1, 1, 1), material);
  mesh.position.y = .29;
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function placePath() {
  const group = new THREE.Group();
  orderedCells.forEach((cell, index) => {
    const color = palette[(index + Math.round(cell.height * 3)) % palette.length];
    const block = templates.path_block
      ? cloneAndTint(templates.path_block, color)
      : createFallbackBlock(color);
    block.scale.multiplyScalar(.94);
    block.position.x += cell.x;
    block.position.y += cell.height;
    block.position.z += cell.z;
    group.add(block);
  });
  scene.add(group);
}

function placeModel(id, position, scale = 1, color = 0xffffff, rotationY = 0) {
  const template = templates[id];
  if (!template) return null;
  const object = cloneAndTint(template, color);
  object.scale.multiplyScalar(scale);
  object.position.add(position);
  object.rotation.y = rotationY;
  scene.add(object);
  return object;
}

function buildDreamArchitecture() {
  const islandMaterial = new THREE.MeshStandardMaterial({ color: 0x8b78a9, roughness: .92, flatShading: true });
  [[-3,4,3.5],[3,-1,5.1],[-.5,-4,2.5]].forEach(([x,z,radius], index) => {
    const island = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius * .68, .9, 7), islandMaterial.clone());
    island.material.color.set(palette[(index + 1) % palette.length]).multiplyScalar(.72);
    island.position.set(x, -.72, z);
    island.receiveShadow = true;
    scene.add(island);
  });
  placeModel("tower", new THREE.Vector3(-1.3, -.42, .7), 1.05, 0xe6c1ca, -.3);
  placeModel("small_bridge", new THREE.Vector3(2.6, -.25, -4), 2.8, 0xb8c7df, Math.PI / 2);
  placeModel("moving_block", new THREE.Vector3(-3, 1.7, .8), 1.1, 0x91c9d6, .25);
  placeModel("rock", new THREE.Vector3(-4.2, -.18, 2.5), 1.2, 0xc2b1d1, 1.1);
  placeModel("rock", new THREE.Vector3(3.8, -.18, 1.8), .9, 0xd5b8b0, -.6);
  placeModel("goal_flag", new THREE.Vector3(goalCell.x, .58, goalCell.z), 1.25, 0xffd27d, 0);
  [[-5,6,-5],[5,8,3],[-1,10,-7]].forEach(([x,y,z], index) => {
    placeModel("cloud", new THREE.Vector3(x,y,z), 1.6 + index * .25, 0xffffff, index);
  });
}

let aria;
let ariaTexture;
let ariaConfig;
let ariaDirection = "S";
let ariaMoving = false;
let ariaFrame = 0;
let ariaLastFrameAt = 0;
let currentCell = startCell;
let moveTween = null;
let completed = false;

function surfaceY(cell) { return cell.height + .62; }

async function createAria() {
  const manifest = await fetch("/static/assets/characters/manifest.json").then(response => response.json());
  const resolved = manifest.aliases?.[requestedCharacterId] || requestedCharacterId;
  const candidate = manifest.characters?.[resolved];
  const selected = candidate?.status === "mvp_ready" && candidate.maze2d?.atlas
    ? candidate
    : manifest.characters.aria;
  activeCharacterId = selected === candidate ? resolved : "aria";
  activeCharacterName = selected.display_name || activeCharacterId;
  const assetRoot = "/static/assets/characters/";
  const [texture, config] = await Promise.all([
    new THREE.TextureLoader().loadAsync(assetRoot + selected.maze2d.atlas),
    fetch(assetRoot + selected.maze2d.animation).then(response => response.json()),
  ]);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.magFilter = THREE.NearestFilter;
  texture.minFilter = THREE.NearestFilter;
  texture.generateMipmaps = false;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(1 / 6, 1 / 8);
  ariaTexture = texture;
  ariaConfig = config;
  const material = new THREE.SpriteMaterial({ map: texture, transparent: true, alphaTest: .04, depthWrite: false });
  aria = new THREE.Sprite(material);
  aria.center.set(.5, .04);
  aria.scale.set(1.55, 1.55, 1);
  aria.position.set(currentCell.x, surfaceY(currentCell), currentCell.z);
  aria.renderOrder = 5;
  updateAriaFrame(0);
  scene.add(aria);
  document.title = `${activeCharacterName} · 幻境迷宫`;
  document.getElementById("dream-character-name").textContent = activeCharacterName;
  document.getElementById("victory-character-name").textContent = activeCharacterName;
  playerStatus.textContent = `${activeCharacterName} · 起点`;
}

function updateAriaFrame(frame) {
  if (!ariaTexture || !ariaConfig) return;
  const direction = ariaConfig.directions[ariaDirection] || ariaConfig.directions.S;
  const sequence = ariaMoving ? direction.walk : direction.idle;
  const absolute = sequence[frame % sequence.length];
  const row = Math.floor(absolute / 6);
  const column = absolute % 6;
  ariaTexture.offset.set(column / 6, 1 - (row + 1) / 8);
  ariaTexture.needsUpdate = true;
}

const directionDelta = {
  N: [0, -1], S: [0, 1], W: [-1, 0], E: [1, 0],
};

function tryMove(direction) {
  if (!app.dataset.ready || app.dataset.ready !== "true" || moveTween || completed) return;
  const [dx, dz] = directionDelta[direction];
  const target = pathCells.get(`${currentCell.x + dx},${currentCell.z + dz}`);
  ariaDirection = direction;
  if (!target || Math.abs(target.height - currentCell.height) > .36) {
    playerStatus.textContent = "前方路径并不存在";
    updateAriaFrame(0);
    return;
  }
  const blocker = blockingMechanismAt(target);
  if (blocker) {
    playerStatus.textContent = blocker.type === "timer_wall"
      ? "计时光墙关闭中，请等待"
      : "巡逻门正在通过，请稍候";
    updateAriaFrame(0);
    return;
  }
  const start = aria.position.clone();
  const end = new THREE.Vector3(target.x, surfaceY(target), target.z);
  const duration = prefersReducedMotion ? 1 : 190;
  moveTween = { start, end, target, startedAt: performance.now(), duration };
  ariaMoving = true;
  ariaFrame = 0;
  playerStatus.textContent = `${activeCharacterName} · (${target.x}, ${target.z})`;
}

function finishMove() {
  currentCell = moveTween.target;
  aria.position.copy(moveTween.end);
  moveTween = null;
  ariaMoving = false;
  ariaFrame = 0;
  updateAriaFrame(0);
  if (currentCell === goalCell) completeMaze();
}

function completeMaze() {
  completed = true;
  const goal = mechanisms.find(item => item.id === "goal_gate:main");
  if (goal) setMechanismState(goal, "victory", false, "victory");
  app.dataset.complete = "true";
  goalStatus.textContent = "目标：已抵达 ✓";
  playerStatus.textContent = `${activeCharacterName} · 幻境终点`;
  victory.hidden = false;
  createVictoryBurst();
}

function createVictoryBurst() {
  const material = new THREE.PointsMaterial({ color: 0xffe397, size: .14, transparent: true, opacity: .9 });
  const points = [];
  for (let i = 0; i < 80; i++) {
    const angle = i * 2.399;
    const radius = .4 + (i % 12) * .075;
    points.push(Math.cos(angle) * radius + goalCell.x, surfaceY(goalCell) + .4 + (i % 9) * .09, Math.sin(angle) * radius + goalCell.z);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  scene.add(new THREE.Points(geometry, material));
}

function resetPlayer() {
  completed = false;
  app.dataset.complete = "false";
  victory.hidden = true;
  currentCell = startCell;
  moveTween = null;
  ariaMoving = false;
  ariaDirection = "S";
  aria.position.set(startCell.x, surfaceY(startCell), startCell.z);
  playerStatus.textContent = `${activeCharacterName} · 起点`;
  goalStatus.textContent = "目标：未抵达";
  const goal = mechanisms.find(item => item.id === "goal_gate:main");
  if (goal) setMechanismState(goal, "ready", false, "idle");
  updateAriaFrame(0);
}

function setCameraAngle(angle, immediate = false) {
  cameraAngle = angle;
  const y = 12;
  camera.position.set(Math.cos(angle) * cameraRadius, y, Math.sin(angle) * cameraRadius);
  camera.lookAt(cameraTarget);
  controls.target.copy(cameraTarget);
  if (immediate) controls.update();
}

function rotateCamera(delta) { setCameraAngle(cameraAngle + delta, true); }

function resize() {
  const width = container.clientWidth;
  const height = container.clientHeight;
  const aspect = width / Math.max(height, 1);
  const viewHeight = 12;
  camera.left = -viewHeight * aspect / 2;
  camera.right = viewHeight * aspect / 2;
  camera.top = viewHeight / 2;
  camera.bottom = -viewHeight / 2;
  camera.updateProjectionMatrix();
  renderer.setSize(width, height);
}

function animate(now) {
  requestAnimationFrame(animate);
  updateMechanisms(now);
  if (moveTween) {
    const progress = Math.min(1, (now - moveTween.startedAt) / moveTween.duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    aria.position.lerpVectors(moveTween.start, moveTween.end, eased);
    aria.position.y += Math.sin(progress * Math.PI) * .13;
    if (progress >= 1) finishMove();
  } else if (aria && !prefersReducedMotion) {
    aria.position.y = surfaceY(currentCell) + Math.sin(now * .0025) * .025;
  }
  if (aria && now - ariaLastFrameAt > (ariaMoving ? 110 : 420)) {
    ariaLastFrameAt = now;
    ariaFrame += 1;
    updateAriaFrame(ariaFrame);
  }
  controls.update();
  renderer.render(scene, camera);
}

function bindInput() {
  const keyMap = { w: "N", arrowup: "N", s: "S", arrowdown: "S", a: "W", arrowleft: "W", d: "E", arrowright: "E" };
  addEventListener("keydown", event => {
    const key = event.key.toLowerCase();
    if (keyMap[key]) {
      event.preventDefault();
      tryMove(keyMap[key]);
    } else if (key === "q") {
      event.preventDefault(); rotateCamera(-Math.PI / 2);
    } else if (key === "e") {
      event.preventDefault(); rotateCamera(Math.PI / 2);
    }
  });
  document.querySelectorAll("[data-move]").forEach(button => {
    button.addEventListener("click", () => tryMove(button.dataset.move));
  });
  document.getElementById("rotate-left").addEventListener("click", () => rotateCamera(-Math.PI / 2));
  document.getElementById("rotate-right").addEventListener("click", () => rotateCamera(Math.PI / 2));
  document.getElementById("reset-camera").addEventListener("click", () => setCameraAngle(Math.PI / 4, true));
  document.getElementById("restart").addEventListener("click", resetPlayer);
  addEventListener("resize", resize);
}

async function boot() {
  try {
    await loadModels();
    assetStatus.textContent = "低模资产：已加载";
  } catch (error) {
    console.warn("[DreamMaze] GLB assets unavailable; using geometry fallback", error);
    assetStatus.textContent = "低模资产：几何回退模式";
  }
  placePath();
  buildDreamArchitecture();
  buildMechanismVisuals();
  await createAria();
  setCameraAngle(cameraAngle, true);
  resize();
  bindInput();
  app.dataset.ready = "true";
  renderer.domElement.focus();
  requestAnimationFrame(animate);
}

boot().catch(error => {
  console.error("[DreamMaze] startup failed", error);
  assetStatus.textContent = "加载失败，请检查运行时资源";
});
