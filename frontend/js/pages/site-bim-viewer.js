// BIM tab: the real IFC geometry in 3D (Faza 17). The IFC file is read in the browser by web-ifc (WebAssembly) and
// drawn with three.js; both libraries live in frontend/vendor/ (no CDN) and are loaded only when the user asks,
// because together they are ~10 MB. Every element takes the 4D colour of its floor. The schematic drawing
// (site-bim-3d.js) stays on the page, so a phone without WebGL or a file that cannot be drawn still has a picture.
//
// Storeys are matched by their IFC step id (#n), which the server stores per floor (17.4): storeys[n - 1] is floor n.
import { apiBlob } from "../api.js";
import { FLOOR_STATUSES, BIM_CATEGORIES } from "../choices.js";
import { h } from "../dom.js";
import { icon } from "../icons.js";
import { stillOn } from "./site-nav.js";

const VENDOR = "/static/vendor/";
// Same colours as the CSS tokens --st-plan / --st-active / --st-stopped / --st-done (light theme).
const STATUS_COLOURS = { plan: 0x94a3b8, active: 0xf59e0b, stopped: 0xef4444, done: 0x22c55e };
const SELECTED_COLOUR = 0x2563eb;
const CATEGORY_OF = { IFCWALL: "wall", IFCWALLSTANDARDCASE: "wall", IFCCOLUMN: "column", IFCBEAM: "beam", IFCSLAB: "slab",
                      IFCDOOR: "door", IFCWINDOW: "window", IFCSTAIR: "stair", IFCSTAIRFLIGHT: "stair", IFCRAILING: "railing",
                      IFCROOF: "roof", IFCPLATE: "plate", IFCMEMBER: "member", IFCCOVERING: "covering", IFCFOOTING: "footing" };
const CATEGORY_LABEL = Object.fromEntries(BIM_CATEGORIES);

let libraries = null;   // one download per page load: the browser keeps the modules, web-ifc is initialised once
let closeActive = null; // the open viewer, if any: a new card (e.g. after a new upload) closes it first

/** A failure whose message is written for the user (others get a general Uzbek message). */
class ViewerError extends Error {}

function loadLibraries() {
  libraries ??= (async () => {
    const [THREE, controls, ifc] = await Promise.all([
      import(`${VENDOR}three/three.module.js`), import(`${VENDOR}three/OrbitControls.js`),
      import(`${VENDOR}web-ifc/web-ifc-api.js`)]);
    const ifcApi = new ifc.IfcAPI();
    ifcApi.SetWasmPath(`${VENDOR}web-ifc/`, true);
    await ifcApi.Init(undefined, true);        // single-threaded: no workers, no SharedArrayBuffer headers needed
    return { THREE, OrbitControls: controls.OrbitControls, ifcApi };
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
    return mesh;
  } finally {
    geometry.delete();                                   // the WebAssembly copy; three.js keeps its own
  }
}

/** Builds the scene into `holder`. Returns the viewer's controls, or throws with a message for the user. */
async function openViewer({ THREE, OrbitControls, ifcApi }, bytes, model, floors, holder, onPick) {
  const modelId = ifcApi.OpenModel(bytes);
  if (modelId < 0) throw new ViewerError("IFC faylni 3D uchun o'qib bo'lmadi.");
  const byNumber = new Map(floors.map((f) => [f.number, f]));
  const floorOfStorey = new Map(model.storeys.map((s, i) => [s.step_id, byNumber.get(i + 1)]));
  const elements = elementsByStorey(await ifcApi.properties.getSpatialStructure(modelId), new Set(floorOfStorey.keys()));

  const materials = Object.fromEntries(Object.entries(STATUS_COLOURS).map(([status, colour]) =>
    [status, new THREE.MeshLambertMaterial({ color: colour })]));
  const selectedMaterial = new THREE.MeshLambertMaterial({ color: SELECTED_COLOUR });
  const scene = new THREE.Scene();
  const items = [];                                      // every mesh with what it belongs to
  ifcApi.StreamAllMeshes(modelId, (mesh) => {
    const element = elements.get(mesh.expressID);
    if (!element) return;                                // another building of the file, or no storey: not drawn
    const floor = floorOfStorey.get(element.storey);
    for (let i = 0; i < mesh.geometries.size(); i++) {
      const part = meshFrom(THREE, ifcApi, modelId, mesh.geometries.get(i), materials[floor.status]);
      if (!part) continue;
      part.userData = { id: mesh.expressID, floor: floor.number, type: element.type };
      scene.add(part);
      items.push(part);
    }
  });
  if (!items.length) {
    ifcApi.CloseModel(modelId);
    throw new ViewerError("Modelda chiziladigan geometriya yo'q: elementlar faqat nomi bilan yozilgan. "
      + "Sxematik ko'rinish quyida.");
  }

  scene.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  sun.position.set(1, 2, 1.5);
  scene.add(sun);
  scene.updateMatrixWorld(true);                         // the parts' placements count only after this
  const box = new THREE.Box3().setFromObject(scene);
  const centre = box.getCenter(new THREE.Vector3());
  const radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 1);

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x000000, 0);
  holder.replaceChildren(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(45, 1, radius / 100, radius * 20);
  const controls = new OrbitControls(camera, renderer.domElement);
  const render = () => renderer.render(scene, camera);
  controls.addEventListener("change", render);           // drawn only when something moves: easy on batteries

  const home = () => {
    camera.position.copy(centre).add(new THREE.Vector3(1.1, 0.8, 1.3).multiplyScalar(radius * 1.6));
    controls.target.copy(centre);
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
  home();

  // a click (not the end of a drag) selects the element under the pointer
  let selected = null, down = null;
  const raycaster = new THREE.Raycaster();
  const select = (mesh) => {
    if (selected) for (const part of items) if (part.userData.id === selected) part.material = materials[byNumber.get(part.userData.floor).status];
    selected = mesh ? mesh.userData.id : null;
    if (mesh) for (const part of items) if (part.userData.id === selected) part.material = selectedMaterial;
    render();
    if (!mesh) return onPick(null);
    const line = ifcApi.GetLine(modelId, mesh.userData.id);
    const category = CATEGORY_OF[mesh.userData.type];
    onPick({ floor: byNumber.get(mesh.userData.floor), name: line?.Name?.value ?? "",
             kind: category ? CATEGORY_LABEL[category] : mesh.userData.type.replace(/^IFC/, "").toLowerCase() });
  };
  const canvas = renderer.domElement;
  canvas.addEventListener("pointerdown", (event) => { down = [event.clientX, event.clientY]; });
  canvas.addEventListener("pointerup", (event) => {
    if (!down || Math.hypot(event.clientX - down[0], event.clientY - down[1]) > 5) return;
    const rect = canvas.getBoundingClientRect();
    raycaster.setFromCamera(new THREE.Vector2(((event.clientX - rect.left) / rect.width) * 2 - 1,
      -((event.clientY - rect.top) / rect.height) * 2 + 1), camera);
    select(raycaster.intersectObjects(items.filter((m) => m.visible), false)[0]?.object ?? null);
  });

  return {
    count: new Set(items.map((m) => m.userData.id)).size,
    home,
    /** mode: "all" | "upto" | "only"; number: the floor the mode refers to */
    show(mode, number) {
      for (const part of items) {
        const n = part.userData.floor;
        part.visible = mode === "all" || (mode === "upto" ? n <= number : n === number);
      }
      if (selected && !items.some((m) => m.userData.id === selected && m.visible)) select(null);
      render();
      return new Set(items.filter((m) => m.visible).map((m) => m.userData.id)).size;
    },
    dispose() {
      watcher.disconnect();
      controls.dispose();
      for (const part of items) part.geometry.dispose();
      for (const material of [...Object.values(materials), selectedMaterial]) material.dispose();
      renderer.dispose();
      renderer.forceContextLoss();                       // browsers allow only a few live WebGL contexts
      canvas.remove();
      ifcApi.CloseModel(modelId);
    },
  };
}

function pickDetails(pick) {
  if (!pick) return [h("p", { class: "muted" }, "Elementni bosing: turi, nomi va qavati shu yerda chiqadi. "
    + "Aylantirish — sichqoncha yoki bir barmoq, yaqinlashtirish — g'ildirak yoki ikki barmoq.")];
  const f = pick.floor;
  return [
    h("h3", {}, pick.kind),
    h("dl", { class: "facts" },
      h("dt", {}, "Nomi"), h("dd", {}, pick.name || "—"),
      h("dt", {}, "Qavat"), h("dd", {}, `${f.number}-qavat `,
        h("span", { class: `badge floor-badge floor-${f.status}` }, f.status_label)),
      h("dt", {}, "Bajarilgan"), h("dd", {}, `${f.progress}%`)),
  ];
}

/** "Haqiqiy 3D model" card. model: GET /api/sites/{id}/bim/ "model"; floors: GET .../floors/ "floors". */
export function ifcViewerCard(id, model, floors) {
  closeActive?.();
  const card = h("section", { class: "card bim-viewer", "data-state": "idle" }, h("h2", {}, "Haqiqiy 3D model"));
  const hash = location.hash;
  const linked = model.storeys.every((s) => Number.isInteger(s.step_id));
  if (!model.floors_match || !linked) {
    card.append(h("p", { class: "muted" }, !model.floors_match
      ? "Model va ob'ekt qavatlari soni mos emas — 3D ko'rinish uchun mos modelni qayta yuklang."
      : "Bu model 3D ko'rinishdan oldin yuklangan va qavatlari bog'lanmagan — modelni qayta yuklang."));
    return card;
  }
  const status = h("p", { class: "muted small bim-viewer-status", role: "status" },
    "IFC fayldagi haqiqiy devor, ustun va plitalar 4D holat rangida. Birinchi ochilishda taxminan 10 MB yuklanadi.");
  const open = h("button", { class: "btn", type: "button" }, icon("box"), "3D modelni ochish");
  const holder = h("div", { class: "bim-viewer-canvas", hidden: true });
  const panel = h("div", { class: "bim-viewer-details", "aria-live": "polite", hidden: true }, ...pickDetails(null));
  const mode = h("select", { id: "viewer-mode", "aria-label": "Qaysi qavatlar ko'rinsin" },
    h("option", { value: "all" }, "Hamma qavatlar"), h("option", { value: "upto" }, "Shu qavatgacha"),
    h("option", { value: "only" }, "Faqat shu qavat"));
  const number = h("select", { id: "viewer-floor", "aria-label": "Qavat", disabled: true },
    ...floors.map((f) => h("option", { value: String(f.number) }, `${f.number}-qavat`)));
  const reset = h("button", { class: "btn btn-ghost btn-small", type: "button" }, "Ko'rinishni tiklash");
  const tools = h("div", { class: "bim-viewer-tools", hidden: true }, mode, number, reset);
  card.append(
    h("ul", { class: "legend" }, ...FLOOR_STATUSES.map(([s, label]) => h("li", {}, h("span", { class: `swatch floor-${s}` }), label))),
    status, h("div", { class: "actions actions-left" }, open), tools,
    h("div", { class: "bim-viewer-grid" }, holder, panel));

  let viewer = null;
  const close = () => {
    viewer?.dispose();
    viewer = null;
    window.removeEventListener("hashchange", leave);
    if (closeActive === close) closeActive = null;
  };
  const leave = () => { if (!stillOn(hash)) close(); };
  const apply = () => {
    number.disabled = mode.value === "all";
    if (viewer) card.dataset.visible = String(viewer.show(mode.value, Number(number.value)));
  };
  mode.addEventListener("change", apply);
  number.addEventListener("change", apply);
  reset.addEventListener("click", () => {
    mode.value = "all";
    apply();
    viewer?.home();
  });

  open.addEventListener("click", async () => {
    if (!webglAvailable()) {
      status.textContent = "Bu brauzerda WebGL yo'q — haqiqiy 3D ochilmaydi. Sxematik ko'rinish quyida.";
      return;
    }
    open.disabled = true;
    card.dataset.state = "loading";
    try {
      status.textContent = "Kutubxonalar yuklanmoqda…";
      const [libs, file] = await Promise.all([loadLibraries(), apiBlob(`/api/sites/${id}/bim/file/`)]);
      if (!stillOn(hash)) return;
      status.textContent = "Model o'qilmoqda…";
      holder.hidden = false;
      panel.hidden = false;
      viewer = await openViewer(libs, new Uint8Array(await file.blob.arrayBuffer()), model, floors, holder,
        (pick) => panel.replaceChildren(...pickDetails(pick)));
      if (!stillOn(hash)) { viewer.dispose(); viewer = null; return; }
      window.addEventListener("hashchange", leave);
      closeActive = close;
      open.closest(".actions").remove();
      tools.hidden = false;
      status.textContent = `${viewer.count} ta element chizildi.`;
      card.dataset.state = "ready";
      card.dataset.elements = card.dataset.visible = String(viewer.count);
    } catch (error) {
      holder.hidden = true;
      panel.hidden = true;
      open.disabled = false;
      card.dataset.state = "error";
      // our own refusals and API errors are already Uzbek; a failed download or WebAssembly error is not
      status.textContent = error instanceof ViewerError || error.status ? error.message
        : "3D modelni ochib bo'lmadi. Internetni tekshirib, qayta urinib ko'ring.";
    }
  });
  return card;
}
