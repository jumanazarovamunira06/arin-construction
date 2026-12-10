// Company: "BIM" tab of a site — upload / replace the IFC model, see what was read from it per floor.
// The server reads the file (management/ifc.py) and checks it; the checks here only save a pointless upload.
import { api } from "../api.js";
import { elementsText } from "../choices.js";
import { h, mount } from "../dom.js";
import { fileDrop, loading } from "../ui.js";
import { dateTime } from "../format.js";
import { download } from "./admin-detail.js";
import { building3dCard } from "./site-bim-3d.js";
import { ifcViewerCard } from "./site-bim-viewer.js";
import { OWNER, can } from "../session.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

const MAX_BYTES = 50 * 1024 * 1024;   // core.validators.MAX_IFC_SIZE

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
  const message = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  const submitLabel = model ? "Modelni almashtirish" : "Yuklash";
  const submit = h("button", { class: "btn", type: "submit" }, submitLabel);

  const show = (box, field, text) => {
    box.textContent = text;
    box.hidden = !text;
    field.classList.toggle("has-error", Boolean(text));
  };
  const clearErrors = () => { show(fileError, fileField, ""); show(buildingError, buildingField, ""); message.hidden = true; };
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

  const form = h("form", { class: "bim-upload", novalidate: true }, message, fileField, buildingField,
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
    if (model && !confirm("Eski model yangisi bilan almashtiriladi. Davom etasizmi?")) return;
    const data = new FormData();
    data.append("file", file);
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
      } else if (error.fields?.file || error.fields?.building) {
        if (error.fields.file) show(fileError, fileField, error.fields.file.join(" "));
        if (error.fields.building) show(buildingError, buildingField, error.fields.building.join(" "));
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
    h("h2", {}, model ? "Modelni almashtirish" : "Model yuklash"),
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

function draw(view, id, data, model, notice) {
  const onSaved = async (saved) => {
    let fresh = data;
    try { fresh = await api(`/api/sites/${id}/floors/`); } catch { /* the table may lag; the model card is right */ }
    if (stillOn(siteHash(id, "/bim"))) draw(view, id, fresh, saved, `Model yuklandi: ${saved.building_name}.`);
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
    model ? ifcViewerCard(id, model, data.floors) : null,
    model ? building3dCard(data.floors) : null,
    model ? storeysCard(data.floors) : null,
  );
}

export async function renderBimPage(view, [id]) {
  const here = siteHash(id, "/bim");
  mount(view, loading());
  try {
    const [data, bim] = await Promise.all([api(`/api/sites/${id}/floors/`), api(bimUrl(id))]);
    if (stillOn(here)) draw(view, id, data, bim.model, null);
  } catch (error) {
    if (!stillOn(here)) return;
    mount(view, ...siteError(error, () => renderBimPage(view, [id])));
  }
}
