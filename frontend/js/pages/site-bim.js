// Company: "BIM" tab of a site — upload a new version of the IFC model, see what was read from it per floor, its
// versions (Faza 21: list, compare, open an old one in 3D, restore).
// The server reads the file (management/ifc.py) and checks it; the checks here only save a pointless upload.
import { api } from "../api.js";
import { elementsText } from "../choices.js";
import { h, mount } from "../dom.js";
import { fileDrop, loading } from "../ui.js";
import { dateTime } from "../format.js";
import { download } from "./admin-detail.js";
import { building3dCard } from "./site-bim-3d.js";
import { ifcViewerCard } from "./site-bim-viewer.js";
import { versionsCard } from "./site-bim-versions.js";
import { OWNER, can } from "../session.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

const MAX_BYTES = 50 * 1024 * 1024;   // core.validators.MAX_IFC_SIZE
const MAX_NOTE = 500;                 // management.models.MAX_VERSION_NOTE

function elementsTotal(elements = {}) {
  return Object.values(elements).reduce((sum, n) => sum + n, 0);
}

function bimUrl(id) {
  return `/api/sites/${id}/bim/`;
}

function modelCard(id, model) {
  if (!model) {
    return h("section", { class: "card" },
      h("h2", {}, "BIM model"),
      can(OWNER)
        ? h("p", { class: "muted" }, "Model hali yuklanmagan. IFC faylni yuklang: har qavatda nechta devor, ustun, ",
            "to'sin va boshqa element borligi qavatlar sahifasida ko'rinadi.")
        : h("p", { class: "muted" }, "Model hali yuklanmagan — uni kompaniya egasi yuklaydi."));
  }
  const errorBox = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  const button = h("button", { class: "btn btn-ghost btn-small", type: "button" }, "IFC faylni yuklab olish");
  button.addEventListener("click", () => download(`${bimUrl(id)}file/`, button, errorBox));
  return h("section", { class: "card bim-model" },
    h("h2", {}, "BIM model"),
    errorBox,
    h("dl", { class: "facts" },
      h("dt", {}, "Bino"), h("dd", {}, model.building_name),
      h("dt", {}, "Versiya"), h("dd", {}, `${model.version}-versiya`),
      h("dt", {}, "Sxema"), h("dd", {}, model.schema),
      h("dt", {}, "Qavatlar"), h("dd", {}, String(model.storeys.length)),
      h("dt", {}, "Yuklangan"), h("dd", {}, dateTime(model.uploaded_at)),
    ),
    h("div", { class: "actions actions-left" }, button),
  );
}

function fileProblem(file) {
  if (!file) return "IFC faylni tanlang.";
  if (!file.name.toLowerCase().endsWith(".ifc")) return "Faqat IFC fayl yuklash mumkin.";
  if (file.size === 0) return "Fayl bo'sh.";
  if (file.size > MAX_BYTES) return "Fayl hajmi 50 MB dan oshmasligi kerak.";
  return "";
}

function uploadCard(id, site, model, onSaved) {
  const fileInput = h("input", { id: "bim-file", name: "file", type: "file", accept: ".ifc", required: true });
  const fileError = h("span", { class: "field-error", id: "bim-file-error", hidden: true });
  const fileField = h("div", { class: "field" },
    h("label", { for: "bim-file" }, "IFC fayl"), fileDrop(fileInput),
    h("div", { class: "field-hint" },
      `IFC2X3 yoki IFC4, 50 MB gacha. Modeldagi qavatlar soni ob'ektdagi bilan bir xil bo'lsin: ${site.floors} ta.`),
    fileError);
  const select = h("select", { id: "bim-building", name: "building" });
  const buildingError = h("span", { class: "field-error", id: "bim-building-error", hidden: true });
  const buildingField = h("div", { class: "field", hidden: true },
    h("label", { for: "bim-building" }, "Bino"), select,
    h("div", { class: "field-hint" }, "Faylda bir nechta bino bor: shu ob'ekt qaysi biri ekanini tanlang."),
    buildingError);
  const noteInput = h("input", { id: "bim-note", name: "note", type: "text", maxlength: String(MAX_NOTE),
                                 placeholder: "Masalan: 2-qavat ustunlari ko'chirildi" });
  const noteError = h("span", { class: "field-error", id: "bim-note-error", hidden: true });
  const noteField = h("div", { class: "field", hidden: !model },
    h("label", { for: "bim-note" }, "Nima o'zgardi (ixtiyoriy)"), noteInput, noteError);
  const message = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  const submitLabel = model ? "Yangi versiyani yuklash" : "Yuklash";
  const submit = h("button", { class: "btn", type: "submit" }, submitLabel);

  const show = (box, field, text) => {
    box.textContent = text;
    box.hidden = !text;
    field.classList.toggle("has-error", Boolean(text));
  };
  const clearErrors = () => {
    show(fileError, fileField, ""); show(buildingError, buildingField, ""); show(noteError, noteField, "");
    message.hidden = true;
  };
  fileInput.addEventListener("change", () => {
    clearErrors();
    buildingField.hidden = true;   // a new file: its buildings are not known yet
    select.replaceChildren();
  });
  select.addEventListener("change", clearErrors);

  function offerBuildings(buildings, text) {
    select.replaceChildren(...buildings.map((b) => {
      const fits = b.storeys === site.floors;
      return h("option", { value: b.key, disabled: !fits },
        `${b.name} — ${b.storeys} qavat${fits ? "" : " (qavatlar soni mos emas)"}`);
    }));
    const firstFit = buildings.find((b) => b.storeys === site.floors);
    if (firstFit) select.value = firstFit.key;
    buildingField.hidden = false;
    show(buildingError, buildingField, firstFit ? text
      : `${text} Lekin hech bir binoda ${site.floors} ta qavat yo'q: boshqa fayl tanlang.`);
    select.focus();
  }

  const form = h("form", { class: "bim-upload", novalidate: true }, message, fileField, buildingField, noteField,
    h("div", { class: "actions actions-left" }, submit));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors();
    const file = fileInput.files[0];
    const problem = fileProblem(file);
    if (problem) {
      show(fileError, fileField, problem);
      fileInput.focus();
      return;
    }
    const data = new FormData();   // a new upload is the next version: the old one stays, nothing to confirm
    data.append("file", file);
    if (model && noteInput.value.trim()) data.append("note", noteInput.value.trim());
    if (!buildingField.hidden && select.value) data.append("building", select.value);
    submit.disabled = true;
    submit.textContent = "Yuklanmoqda…";
    try {
      const saved = await api(bimUrl(id), { method: "PUT", form: data });
      onSaved(saved.model);
    } catch (error) {
      if (!form.isConnected) return;
      const buildings = error.body?.buildings;
      if (Array.isArray(buildings)) {
        offerBuildings(buildings, (error.fields.building ?? []).join(" "));
      } else if (error.fields?.file || error.fields?.building || error.fields?.note) {
        if (error.fields.file) show(fileError, fileField, error.fields.file.join(" "));
        if (error.fields.building) show(buildingError, buildingField, error.fields.building.join(" "));
        if (error.fields.note) show(noteError, noteField, error.fields.note.join(" "));
      } else {
        message.textContent = error.fields?.site?.join(" ") || error.message;
        message.hidden = false;
      }
    } finally {
      if (form.isConnected) {
        submit.disabled = false;
        submit.textContent = submitLabel;
      }
    }
  });

  return h("section", { class: "card" },
    h("h2", {}, model ? "Yangi versiya yuklash" : "Model yuklash"),
    model ? h("p", { class: "muted small" }, "Oldingi versiyalar saqlanib qoladi — ularni solishtirish va "
      + "kerak bo'lsa tiklash mumkin.") : null,
    form);
}

function storeysCard(floors) {
  return h("section", { class: "card" },
    h("h2", {}, "Qavatlar va model"),
    h("div", { class: "table-wrap" },
      h("table", { class: "bim-table" },
        h("thead", {}, h("tr", {}, ...["Qavat", "Holat", "Modeldagi nomi", "Elementlar", "Jami"].map((t) => h("th", {}, t)))),
        h("tbody", {}, ...[...floors].reverse().map((f) => h("tr", { "data-number": String(f.number) },
          h("td", {}, `${f.number}-qavat`),
          h("td", {}, h("span", { class: `badge floor-badge floor-${f.status}` }, f.status_label)),
          h("td", {}, f.bim?.name ?? "—"),
          h("td", {}, elementsText(f.bim?.elements) || "—"),
          h("td", { class: "num" }, f.bim ? String(elementsTotal(f.bim.elements)) : "—"),
        ))),
      )),
  );
}

async function loadVersions(id, model) {
  if (!model) return [];
  try { return (await api(`${bimUrl(id)}versions/`)).versions; } catch { return []; }   // the card is left out
}

function draw(view, id, data, model, versions, notice) {
  const redraw = async (saved, text) => {
    let fresh = data;
    try { fresh = await api(`/api/sites/${id}/floors/`); } catch { /* the table may lag; the model card is right */ }
    const freshVersions = await loadVersions(id, saved);
    if (stillOn(siteHash(id, "/bim"))) draw(view, id, fresh, saved, freshVersions, text);
  };
  const onSaved = (saved) => redraw(saved, `Model yuklandi: ${saved.building_name} (${saved.version}-versiya).`);
  // the 3D card shows the current model; "3D da ko'rish" on an old version swaps it for that one, read only
  let viewerCard = null;
  const showViewer = (old = null) => {
    const card = ifcViewerCard(id, model, data.floors, { versions, old, onBack: () => showViewer() });
    viewerCard?.replaceWith(card);
    viewerCard = card;
    return card;
  };
  mount(view,
    ...siteHeader(id, data.site.name, "/bim", `${data.site.floors} qavatli ob'ekt`),
    notice ? h("p", { class: "notice notice-success", role: "status" }, notice) : null,
    // the site's floors were edited after the upload (phase 13): the model stays, but no longer lines up
    model && model.floors_match === false
      ? h("p", { class: "notice notice-warn bim-mismatch" },
        `Modelda ${model.storeys.length} ta qavat, ob'ektda esa ${data.site.floors} ta — qavatlar soni o'zgargan. `
        + "Mos modelni qayta yuklang.")
      : null,
    // uploading or replacing the model is the owner's (phase 18); staff see the model and its 3D
    can(OWNER) ? h("div", { class: "bim-grid" }, modelCard(id, model), uploadCard(id, data.site, model, onSaved))
      : modelCard(id, model),
    model ? showViewer() : null,
    versions.length ? versionsCard(id, versions, {
      onOpen: (version) => showViewer(version).scrollIntoView({ block: "start" }),
      onRestored: (saved, number) => redraw(saved, `${number}-versiya tiklandi: endi u ${saved.version}-versiya.`),
    }) : null,
    model ? building3dCard(data.floors) : null,
    model ? storeysCard(data.floors) : null,
  );
}

export async function renderBimPage(view, [id]) {
  const here = siteHash(id, "/bim");
  mount(view, loading());
  try {
    const [data, bim] = await Promise.all([api(`/api/sites/${id}/floors/`), api(bimUrl(id))]);
    const versions = await loadVersions(id, bim.model);
    if (stillOn(here)) draw(view, id, data, bim.model, versions, null);
  } catch (error) {
    if (!stillOn(here)) return;
    mount(view, ...siteError(error, () => renderBimPage(view, [id])));
  }
}
