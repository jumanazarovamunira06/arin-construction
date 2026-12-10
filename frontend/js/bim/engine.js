// The 3D engine of the BIM viewer (Faza 17, split out in Faza 19): loads three.js + web-ifc from frontend/vendor/,
// turns the IFC file into meshes, and keeps what every element looks like — its 4D colour, selected, transparent,
// hidden. The card (pages/site-bim-viewer.js) and the tools (bim/tools.js) drive it; nothing here builds page UI.
//
// Every drawn element is one entry of `viewer.elements`, keyed by its IFC express id (the STEP #n): the same id
// the IFC data (bim/ifc-data.js), the model tree and the inspector use, so they always talk about one element.
const VENDOR = "/static/vendor/";
// Colour keys: the floor's 4D status (same colours as the CSS tokens --st-plan / --st-active / --st-stopped /
// --st-done) and, from Faza 20, the element's own status ("el-…"; "el-none": no row for it on the server).
export const PALETTE = {
  plan: 0x94a3b8, active: 0xf59e0b, stopped: 0xef4444, done: 0x22c55e,
  "el-not_started": 0x94a3b8, "el-in_progress": 0xf59e0b, "el-under_review": 0x8b5cf6, "el-completed": 0x22c55e,
  "el-rejected": 0xef4444, "el-none": 0xe2e8f0,
  "ch-added": 0x22c55e, "ch-changed": 0xf59e0b, "ch-attention": 0xef4444, "ch-same": 0xcbd5e1,   // Faza 21
};
const SELECTED_COLOUR = 0x2563eb;
const GHOST_OPACITY = 0.12;

let libraries = null;   // one download per page load: the browser keeps the modules, web-ifc is initialised once

/** A failure whose message is written for the user (others get a general Uzbek message). */
export class ViewerError extends Error {}

export function loadLibraries() {
  libraries ??= (async () => {
    const [THREE, controls, ifc] = await Promise.all([
      import(`${VENDOR}three/three.module.js`), import(`${VENDOR}three/OrbitControls.js`),
      import(`${VENDOR}web-ifc/web-ifc-api.js`)]);
    const ifcApi = new ifc.IfcAPI();
    ifcApi.SetWasmPath(`${VENDOR}web-ifc/`, true);
    await ifcApi.Init(undefined, true);        // single-threaded: no workers, no SharedArrayBuffer headers needed
    return { THREE, OrbitControls: controls.OrbitControls, ifcApi, ifc };
  })();
  libraries.catch(() => { libraries = null; });   // a failed download may be retried
  return libraries;
}

export function webglAvailable() {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") || canvas.getContext("webgl"));
  } catch { return false; }
}

/** Element id -> {storey, type} for every element under one of the wanted storeys (nested spaces included). */
function elementsByStorey(spatial, wanted) {
  const found = new Map();
  (function walk(node, storey) {
    const here = node.type.toUpperCase() === "IFCBUILDINGSTOREY" && wanted.has(node.expressID) ? node.expressID : storey;
    if (here !== null && node.expressID !== here) found.set(node.expressID, { storey: here, type: node.type.toUpperCase() });
    for (const child of node.children) walk(child, here);
  })(spatial, null);
  return found;
}

function meshFrom(THREE, ifcApi, model, placed, material) {
  const geometry = ifcApi.GetGeometry(model, placed.geometryExpressID);
  try {
    const verts = ifcApi.GetVertexArray(geometry.GetVertexData(), geometry.GetVertexDataSize());
    const index = ifcApi.GetIndexArray(geometry.GetIndexData(), geometry.GetIndexDataSize());
    if (!index.length) return null;
    const position = new Float32Array(verts.length / 2), normal = new Float32Array(verts.length / 2);
    for (let k = 0; k < verts.length; k += 6) {          // web-ifc packs x y z nx ny nz per vertex
      position.set(verts.subarray(k, k + 3), k / 2);
      normal.set(verts.subarray(k + 3, k + 6), k / 2);
    }
    const buffer = new THREE.BufferGeometry();
    buffer.setAttribute("position", new THREE.BufferAttribute(position, 3));
    buffer.setAttribute("normal", new THREE.BufferAttribute(normal, 3));
    buffer.setIndex(new THREE.BufferAttribute(new Uint32Array(index), 1));
    const mesh = new THREE.Mesh(buffer, material);
    mesh.matrix.fromArray(placed.flatTransformation);
    mesh.matrixAutoUpdate = false;
    mesh.userData.base = mesh.matrix.clone();            // the IFC placement: the exploded view always returns here
    return mesh;
  } finally {
    geometry.delete();                                   // the WebAssembly copy; three.js keeps its own
  }
}

/**
 * Builds the scene into `holder`. floorOf(number) gives the ARIN floor ({number, status, ...}) of floor n.
 * Returns the viewer, or throws a ViewerError with a message for the user.
 */
export async function openViewer({ THREE, OrbitControls, ifcApi, ifc }, bytes, model, floorOf, holder) {
  let colourOf = (e) => floorOf(e.floor).status;         // a PALETTE key per element; the card may change it
  const modelId = ifcApi.OpenModel(bytes);
  if (modelId < 0) throw new ViewerError("IFC faylni 3D uchun o'qib bo'lmadi.");
  const numberOfStorey = new Map(model.storeys.map((s, i) => [s.step_id, i + 1]));
  const spatial = await ifcApi.properties.getSpatialStructure(modelId);
  const found = elementsByStorey(spatial, new Set(numberOfStorey.keys()));

  const side = THREE.DoubleSide;                         // a section cut shows the inside faces too
  const solid = {}, ghost = {};
  for (const [key, colour] of Object.entries(PALETTE)) {
    solid[key] = new THREE.MeshLambertMaterial({ color: colour, side });
    ghost[key] = new THREE.MeshLambertMaterial({ color: colour, side, transparent: true, opacity: GHOST_OPACITY,
                                                 depthWrite: false });
  }
  const selectedMaterial = new THREE.MeshLambertMaterial({ color: SELECTED_COLOUR, side });
  const scene = new THREE.Scene();
  const elements = new Map();                            // express id -> {id, type, storey, floor, parts}
  ifcApi.StreamAllMeshes(modelId, (mesh) => {
    const where = found.get(mesh.expressID);
    if (!where) return;                                  // another building of the file, or no storey: not drawn
    const floor = numberOfStorey.get(where.storey);
    for (let i = 0; i < mesh.geometries.size(); i++) {
      const part = meshFrom(THREE, ifcApi, modelId, mesh.geometries.get(i), solid[floorOf(floor).status]);
      if (!part) continue;
      part.userData.id = mesh.expressID;
      scene.add(part);
      if (!elements.has(mesh.expressID)) {
        elements.set(mesh.expressID, { id: mesh.expressID, type: where.type, storey: where.storey, floor, parts: [],
                                       // the key the server's element rows use (Faza 20)
                                       globalId: ifcApi.GetLine(modelId, mesh.expressID)?.GlobalId?.value ?? null });
      }
      elements.get(mesh.expressID).parts.push(part);
    }
  });
  if (!elements.size) {
    ifcApi.CloseModel(modelId);
    throw new ViewerError("Modelda chiziladigan geometriya yo'q: elementlar faqat nomi bilan yozilgan. "
      + "Sxematik ko'rinish quyida.");
  }
  const meshes = [...elements.values()].flatMap((e) => e.parts);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  sun.position.set(1, 2, 1.5);
  scene.add(sun);
  const overlay = new THREE.Group();                     // measurement lines and points (bim/tools.js)
  overlay.renderOrder = 10;
  scene.add(overlay);
  scene.updateMatrixWorld(true);                         // the parts' placements count only after this
  const modelBox = new THREE.Box3();
  for (const part of meshes) modelBox.expandByObject(part);
  const centre = modelBox.getCenter(new THREE.Vector3());
  const radius = Math.max(modelBox.getSize(new THREE.Vector3()).length() / 2, 1);

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x000000, 0);
  holder.replaceChildren(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(45, 1, radius / 100, radius * 20);
  const controls = new OrbitControls(camera, renderer.domElement);
  const afterRender = new Set();                         // e.g. measurement labels follow the camera
  const render = () => {
    renderer.render(scene, camera);
    for (const fn of afterRender) fn();
  };
  controls.addEventListener("change", render);           // drawn only when something moves: easy on batteries

  /** Looks at `box` from the current direction (or the starting one), close enough to fill the view. */
  const lookAt = (box, direction) => {
    const target = box.getCenter(new THREE.Vector3());
    const size = Math.max(box.getSize(new THREE.Vector3()).length() / 2, radius / 50);
    const dir = direction ?? camera.position.clone().sub(controls.target).normalize();
    const distance = size / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.05;
    camera.position.copy(target).addScaledVector(dir, distance);
    controls.target.copy(target);
    controls.update();
    render();
  };
  const resize = () => {
    const width = holder.clientWidth, height = holder.clientHeight;
    if (!width || !height) return;
    renderer.setSize(width, height);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    render();
  };
  const watcher = new ResizeObserver(resize);
  watcher.observe(holder);
  resize();

  // What each element looks like. Visible = passes the floor filter, not hidden, inside the isolated set (if any),
  // and not an exterior element while exterior elements are hidden. Ghost elements are drawn see-through.
  const state = { floorFilter: () => true, hidden: new Set(), isolated: null, ghosted: new Set(), exteriorHidden: new Set() };
  let selected = null;
  const isVisible = (e) => state.floorFilter(e.floor) && !state.hidden.has(e.id) && !state.exteriorHidden.has(e.id)
    && (!state.isolated || state.isolated.has(e.id));
  const restyle = (e) => {
    const visible = isVisible(e);
    const key = colourOf(e);
    const material = e.id === selected ? selectedMaterial : (state.ghosted.has(e.id) ? ghost : solid)[key];
    for (const part of e.parts) { part.visible = visible; part.material = material; }
  };

  const raycaster = new THREE.Raycaster();
  const viewer = {
    THREE, ifcApi, ifc, modelId, scene, camera, overlay, elements, meshes, modelBox, radius,
    canvas: renderer.domElement,
    cache: {},                                           // bim/ifc-data.js keeps what it read once here
    render,
    afterRender,
    get selected() { return selected; },
    home() { lookAt(modelBox, new THREE.Vector3(1.1, 0.8, 1.3).normalize()); },
    /** Fills the view with the given elements (default: every visible one). */
    fit(ids) {
      const box = new THREE.Box3();
      for (const e of ids ? ids.map((id) => elements.get(id)).filter(Boolean) : elements.values()) {
        if (!ids && !isVisible(e)) continue;
        for (const part of e.parts) box.expandByObject(part);
      }
      if (!box.isEmpty()) lookAt(box);
    },
    isVisible: (id) => isVisible(elements.get(id)),
    /** Changes the visibility state (see `state` above) and redraws; returns how many elements are visible. */
    update(changes = {}) {
      Object.assign(state, changes);
      for (const e of elements.values()) restyle(e);
      if (selected && !isVisible(elements.get(selected))) viewer.select(null);
      render();
      return viewer.visibleCount();
    },
    get state() { return state; },
    visibleCount: () => [...elements.values()].filter(isVisible).length,
    select(id) {
      const before = selected;
      selected = id && elements.has(id) ? id : null;
      for (const changed of [before, selected]) if (changed) restyle(elements.get(changed));
      render();
    },
    /** Colours every element anew; fn(element) -> a PALETTE key (default: the floor's 4D status). */
    recolour(fn) {
      if (fn) colourOf = fn;
      for (const e of elements.values()) restyle(e);
      render();
    },
    /** The visible, solid element (or none) under a pointer position, and the surface point that was hit. */
    pick(clientX, clientY) {
      const rect = renderer.domElement.getBoundingClientRect();
      raycaster.setFromCamera(new THREE.Vector2(((clientX - rect.left) / rect.width) * 2 - 1,
        -((clientY - rect.top) / rect.height) * 2 + 1), camera);
      const planes = renderer.clippingPlanes;
      const targets = meshes.filter((m) => m.visible && !state.ghosted.has(m.userData.id));
      // the ray ignores section planes by itself: a hit in the cut-away part is not what the user sees
      const hit = raycaster.intersectObjects(targets, false)
        .find((i) => planes.every((p) => p.distanceToPoint(i.point) >= 0));
      return hit ? { id: hit.object.userData.id, point: hit.point.clone() } : null;
    },
    /** Section planes (bim/tools.js); an empty list shows the whole model. */
    clip(planes) { renderer.clippingPlanes = planes; render(); },
    dispose() {
      watcher.disconnect();
      controls.dispose();
      for (const part of meshes) part.geometry.dispose();
      for (const material of [...Object.values(solid), ...Object.values(ghost), selectedMaterial]) material.dispose();
      renderer.dispose();
      renderer.forceContextLoss();                       // browsers allow only a few live WebGL contexts
      renderer.domElement.remove();
      ifcApi.CloseModel(modelId);
    },
  };
  viewer.home();
  return viewer;
}
