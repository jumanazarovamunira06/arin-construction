// The element inspector (Faza 19): what the IFC file says about the selected element, next to its ARIN floor.
// Values the file does not hold are written "Mavjud emas" — never guessed. The only computed figure (the
// bounding box of the drawn geometry) has its own section, so it is not mistaken for an IFC quantity.
import { h } from "../dom.js";
import { elementData, formatValue, kindLabel } from "./ifc-data.js";

const MISSING = "Mavjud emas";

export function inspectorEmpty() {
  return [h("p", { class: "muted" }, "Elementni 3D'da yoki daraxtda tanlang: IFC turi, GlobalId, qavati, o'lchamlari, "
    + "materiali va xususiyatlari shu yerda chiqadi.")];
}

const fact = (label, value) => [h("dt", {}, label), h("dd", { class: value ? null : "muted" }, value ?? MISSING)];
const section = (title, ...body) => h("section", { class: "bim-inspector-section" }, h("h4", {}, title), ...body);
const missing = () => h("p", { class: "muted small" }, MISSING);

/** Width x depth x height of the element's drawn geometry at its IFC placement (not moved by the exploded view). */
function boundingSize(viewer, element) {
  const { THREE } = viewer;
  const box = new THREE.Box3(), part = new THREE.Box3();
  for (const mesh of element.parts) {
    mesh.geometry.computeBoundingBox();
    box.union(part.copy(mesh.geometry.boundingBox).applyMatrix4(mesh.userData.base));
  }
  const size = box.getSize(new THREE.Vector3());
  return [size.x, size.z, size.y].map((v) => formatValue(Number(v.toFixed(3))));   // Y is up in the scene
}

/**
 * The inspector's content for element `id`. context: {floor (the ARIN floor), storeyName, actions: {hide, isolate,
 * zoom}}. Returns null when the file cannot be read for it (the caller shows a message).
 */
export async function inspectorFor(viewer, id, context) {
  const element = viewer.elements.get(id);
  const data = await elementData(viewer, id);
  const { floor } = context;
  const [width, depth, height] = boundingSize(viewer, element);

  const button = (label, onClick) => h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: onClick }, label);
  const quantities = data.quantities.length
    ? h("table", { class: "bim-inspector-table" }, h("tbody", {}, ...data.quantities.map((q) =>
        h("tr", {}, h("th", { scope: "row" }, q.name), h("td", {}, q.unit ? `${q.value} ${q.unit}` : q.value)))))
    : missing();
  const psets = data.psets.length
    ? data.psets.map((set) => h("details", { class: "bim-pset", open: true },
        h("summary", {}, set.name),
        h("dl", { class: "facts" }, ...set.props.flatMap((p) => fact(p.name, p.value)))))
    : [missing()];

  return [
    h("h3", {}, kindLabel(element.type),
      h("span", { class: `badge floor-badge floor-${floor.status}`, title: "Qavatning 4D holati" },
        `${floor.number}-qavat: ${floor.status_label}`)),
    h("div", { class: "bim-inspector-actions" },
      button("Yashirish", context.actions.hide), button("Faqat shu", context.actions.isolate),
      button("Yaqinlashish", context.actions.zoom)),
    section("Asosiy", h("dl", { class: "facts" },
      ...fact("IFC turi", data.type), ...fact("Nomi", data.name), ...fact("GlobalId", data.globalId),
      ...fact("Qavat (IFC)", context.storeyName), ...fact("ARIN qavati", `${floor.number}-qavat · ${floor.progress}%`),
      ...fact("Tavsif", data.description), ...fact("Obyekt turi", data.objectType), ...fact("Teg", data.tag))),
    section("O'lchamlar (IFC faylidan)", quantities),
    section("Geometrik o'lcham (hisoblangan)",
      h("p", { class: "muted small" }, "Chizilgan shakl atrofidagi o'qlarga parallel quti, metrda — IFC qiymati emas."),
      h("dl", { class: "facts" }, ...fact("Eni (X)", `${width} m`), ...fact("Chuqurligi (Y)", `${depth} m`),
        ...fact("Balandligi (Z)", `${height} m`))),
    section("Material", data.materials.length ? h("ul", { class: "bim-inspector-list" }, ...data.materials.map((m) => h("li", {}, m)))
      : missing()),
    section("Xususiyatlar (property set)", ...psets),
  ];
}
