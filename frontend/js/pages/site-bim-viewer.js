// BIM tab: the real IFC model in 3D (Faza 17) with the inspection tools of Faza 19 — model tree, element inspector,
// hide / isolate, exterior transparency, exploded view, section planes and measurement. The IFC file is read in the
// browser by web-ifc (WebAssembly) and drawn with three.js; both live in frontend/vendor/ and are loaded only when
// the user asks (~10 MB). The engine and tools are in js/bim/; this file lays out the card and wires the controls.
// The schematic drawing (site-bim-3d.js) stays on the page for phones without WebGL or files without shapes.
//
// Storeys are matched by their IFC step id (#n), which the server stores per floor (17.4): storeys[n - 1] is floor n.
import { apiBlob } from "../api.js";
import { FLOOR_STATUSES } from "../choices.js";
import { h } from "../dom.js";
import { icon } from "../icons.js";
import { stillOn } from "./site-nav.js";
import { ViewerError, loadLibraries, openViewer, webglAvailable } from "../bim/engine.js";
import { exteriorElements } from "../bim/ifc-data.js";
import { inspectorEmpty, inspectorFor } from "../bim/inspector.js";
import { explode, measurer, section } from "../bim/tools.js";
import { modelTree } from "../bim/tree.js";

let closeActive = null; // the open viewer, if any: a new card (e.g. after a new upload) closes it first

const select = (id, label, options) => h("select", { id, "aria-label": label },
  ...options.map(([value, text]) => h("option", { value }, text)));
const range = (id, label) => h("input", { id, type: "range", min: "0", max: "100", value: "0", "aria-label": label });
const button = (label) => h("button", { class: "btn btn-ghost btn-small", type: "button" }, label);
const toolGroup = (title, ...controls) => h("div", { class: "bim-tool-group", role: "group", "aria-label": title },
  h("span", { class: "bim-tool-title" }, title), ...controls);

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
  const byNumber = new Map(floors.map((f) => [f.number, f]));
  const floorOf = (number) => byNumber.get(number);

  const status = h("p", { class: "muted small bim-viewer-status", role: "status" },
    "IFC fayldagi haqiqiy devor, ustun va plitalar 4D holat rangida. Birinchi ochilishda taxminan 10 MB yuklanadi.");
  const open = h("button", { class: "btn", type: "button" }, icon("box"), "3D modelni ochish");

  // toolbar
  const home = button("Boshlang'ich ko'rinish"), fit = button("Ekranga sig'dirish"), full = button("To'liq ekran");
  const mode = select("viewer-mode", "Qaysi qavatlar ko'rinsin",
    [["all", "Hamma qavatlar"], ["upto", "Shu qavatgacha"], ["only", "Faqat shu qavat"]]);
  const number = select("viewer-floor", "Qavat", floors.map((f) => [String(f.number), `${f.number}-qavat`]));
  number.disabled = true;
  const showAll = button("Hammasini ko'rsatish");
  const exterior = select("viewer-exterior", "Tashqi elementlar",
    [["solid", "Tashqi: oddiy"], ["ghost", "Tashqi: shaffof"], ["hidden", "Tashqi: yashirin"]]);
  const spread = range("viewer-explode", "Ajratish masofasi");
  const spreadMode = select("viewer-explode-mode", "Nimani ajratish",
    [["floors", "Qavatlar"], ["layers", "Qavat va turlar"]]);
  const cut = select("viewer-section", "Kesim",
    [["", "Kesim yo'q"], ["y", "Gorizontal"], ["x", "Vertikal (X)"], ["z", "Vertikal (Y)"]]);
  const cutAt = range("viewer-section-pos", "Kesim holati");
  cutAt.value = "50";
  cutAt.disabled = true;
  const measure = button("O'lchash"), clearMeasure = button("O'lchovlarni tozalash");
  measure.setAttribute("aria-pressed", "false");
  const reset = button("Ko'rinishni tiklash");
  const tools = h("div", { class: "bim-viewer-tools", hidden: true },
    toolGroup("Kamera", home, fit, document.documentElement.requestFullscreen ? full : null),
    toolGroup("Qavatlar", mode, number),
    toolGroup("Ko'rinish", showAll, exterior),
    toolGroup("Ajratish", spread, spreadMode),
    toolGroup("Kesim", cut, cutAt),
    toolGroup("O'lchash", measure, clearMeasure),
    reset);

  // workspace: tree | 3D | inspector
  const holder = h("div", { class: "bim-viewer-canvas" });
  const labels = h("div", { class: "bim-measure-labels", "aria-hidden": "true" });
  const stage = h("div", { class: "bim-viewer-stage" }, holder, labels);
  const treePanel = h("nav", { class: "bim-viewer-tree", "aria-label": "Model daraxti" });
  const panel = h("aside", { class: "bim-viewer-details", "aria-live": "polite" }, ...inspectorEmpty());
  const workspace = h("div", { class: "bim-viewer-grid", hidden: true }, treePanel, stage, panel);
  card.append(
    h("ul", { class: "legend" }, ...FLOOR_STATUSES.map(([s, label]) => h("li", {}, h("span", { class: `swatch floor-${s}` }), label))),
    status, h("div", { class: "actions actions-left" }, open), tools, workspace);

  let viewer = null, tree = null, ruler = null, measuring = false, inspecting = 0;
  const drawnText = () => `${viewer.elements.size} ta element chizildi.`;
  const counted = (visible) => { card.dataset.visible = String(visible); tree?.refresh(); };

  const choose = async (elementId) => {
    viewer.select(elementId);
    tree.reveal(elementId);
    card.dataset.selected = elementId ? String(elementId) : "";
    const ticket = ++inspecting;                         // a newer choice wins over a slower older read
    if (!elementId) { panel.replaceChildren(...inspectorEmpty()); return; }
    const element = viewer.elements.get(elementId);
    try {
      const content = await inspectorFor(viewer, elementId, {
        floor: floorOf(element.floor), storeyName: model.storeys[element.floor - 1]?.name || null,
        actions: {
          hide: () => counted(viewer.update({ hidden: new Set([...viewer.state.hidden, elementId]) })),
          isolate: () => { counted(viewer.update({ isolated: new Set([elementId]) })); viewer.fit([elementId]); },
          zoom: () => viewer.fit([elementId]),
        },
      });
      if (ticket === inspecting) panel.replaceChildren(...content);
    } catch {
      if (ticket === inspecting) panel.replaceChildren(h("p", { class: "muted" }, "Bu element ma'lumotlarini IFC fayldan o'qib bo'lmadi."));
    }
  };

  const applyFloors = () => {
    number.disabled = mode.value === "all";
    const n = Number(number.value), m = mode.value;
    counted(viewer.update({ floorFilter: (floor) => m === "all" || (m === "upto" ? floor <= n : floor === n) }));
  };
  const applyExterior = () => {
    if (exterior.value !== "solid") {
      const found = exteriorElements(viewer);
      if (!found.declared) {
        exterior.value = "solid";
        status.textContent = "Bu IFC faylda tashqi element belgisi (IsExternal) yo'q — tashqi devorlarni aniqlab bo'lmaydi.";
        return;
      }
      status.textContent = `${found.ids.size} ta tashqi element (IFC: IsExternal).`;
      counted(viewer.update(exterior.value === "ghost" ? { ghosted: found.ids, exteriorHidden: new Set() }
        : { ghosted: new Set(), exteriorHidden: found.ids }));
      return;
    }
    status.textContent = drawnText();
    counted(viewer.update({ ghosted: new Set(), exteriorHidden: new Set() }));
  };
  const applySpread = () => {
    card.dataset.height = explode(viewer, Number(spread.value) / 100, spreadMode.value === "layers").toFixed(3);
  };
  const applyCut = () => {
    cutAt.disabled = !cut.value;
    const at = section(viewer, cut.value, Number(cutAt.value) / 100);
    card.dataset.section = at === null ? "" : at.toFixed(2);
  };
  const setMeasuring = (on) => {
    measuring = on;
    measure.setAttribute("aria-pressed", String(on));
    holder.classList.toggle("is-measuring", on);
    status.textContent = on ? "O'lchash: modeldagi ikki nuqtani ketma-ket bosing." : drawnText();
  };
  const showEverything = () => {
    mode.value = "all";
    number.disabled = true;
    exterior.value = "solid";
    counted(viewer.update({ floorFilter: () => true, hidden: new Set(), isolated: null, ghosted: new Set(),
                            exteriorHidden: new Set() }));
  };

  mode.addEventListener("change", applyFloors);
  number.addEventListener("change", applyFloors);
  exterior.addEventListener("change", applyExterior);
  spread.addEventListener("input", applySpread);
  spreadMode.addEventListener("change", applySpread);
  cut.addEventListener("change", applyCut);
  cutAt.addEventListener("input", applyCut);
  home.addEventListener("click", () => viewer.home());
  fit.addEventListener("click", () => viewer.fit());
  full.addEventListener("click", () => (document.fullscreenElement ? document.exitFullscreen() : card.requestFullscreen()));
  showAll.addEventListener("click", showEverything);
  measure.addEventListener("click", () => setMeasuring(!measuring));
  clearMeasure.addEventListener("click", () => { ruler.clear(); card.dataset.measures = "0"; setMeasuring(measuring); });
  reset.addEventListener("click", () => {
    showEverything();
    spread.value = "0"; applySpread();
    cut.value = ""; applyCut();
    ruler.clear(); card.dataset.measures = "0"; setMeasuring(false);
    choose(null);
    viewer.home();
  });

  // a click (not the end of a drag) selects the element under the pointer, or adds a measuring point
  let down = null;
  holder.addEventListener("pointerdown", (event) => { down = [event.clientX, event.clientY]; });
  holder.addEventListener("pointerup", (event) => {
    if (!viewer || !down || Math.hypot(event.clientX - down[0], event.clientY - down[1]) > 5) return;
    const hit = viewer.pick(event.clientX, event.clientY);
    if (!measuring) { choose(hit?.id ?? null); return; }
    if (!hit) return;
    const distance = ruler.add(hit.point);
    card.dataset.measures = String(ruler.count);
    status.textContent = distance === null ? "Ikkinchi nuqtani bosing."
      : `Masofa: ${distance.toFixed(3)} m (geometriyadan hisoblangan, IFC qiymati emas).`;
  });

  const close = () => {
    ruler?.dispose();
    viewer?.dispose();
    viewer = tree = ruler = null;
    window.removeEventListener("hashchange", leave);
    if (document.fullscreenElement === card) document.exitFullscreen();
    if (closeActive === close) closeActive = null;
  };
  const leave = () => { if (!stillOn(hash)) close(); };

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
      workspace.hidden = false;
      viewer = await openViewer(libs, new Uint8Array(await file.blob.arrayBuffer()), model, floorOf, holder);
      if (!stillOn(hash)) { viewer.dispose(); viewer = null; return; }
      tree = modelTree(viewer, model.building_name, model.storeys,
        { select: choose, changed: () => counted(viewer.visibleCount()) });
      treePanel.replaceChildren(tree.element);
      ruler = measurer(viewer, labels);
      window.addEventListener("hashchange", leave);
      closeActive = close;
      open.closest(".actions").remove();
      tools.hidden = false;
      status.textContent = drawnText();
      card.dataset.state = "ready";
      card.dataset.elements = card.dataset.visible = String(viewer.elements.size);
      card.dataset.height = (viewer.modelBox.max.y - viewer.modelBox.min.y).toFixed(3);
    } catch (error) {
      workspace.hidden = true;
      open.disabled = false;
      card.dataset.state = "error";
      // our own refusals and API errors are already Uzbek; a failed download or WebAssembly error is not
      status.textContent = error instanceof ViewerError || error.status ? error.message
        : "3D modelni ochib bo'lmadi. Internetni tekshirib, qayta urinib ko'ring.";
    }
  });
  return card;
}
