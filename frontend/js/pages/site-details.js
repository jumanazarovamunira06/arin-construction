// Company: "Ma'lumotlar" of one approved site (#/sites/{id}/details) — edit the work fields (name, budget, dates,
// floors, area) with a reason; the change takes effect at once and is listed below. What the admin checked (permit,
// cadastre, address) stays fixed. The server holds every rule (e.g. a started floor blocks lowering the count).
import { api } from "../api.js";
import { REGIONS, SITE_TYPES, labelOf } from "../choices.js";
import { h, mount } from "../dom.js";
import { loading } from "../ui.js";
import { dateTime, day, number } from "../format.js";
import { OWNER, can, setUser } from "../session.js";
import { apiForm } from "./materials.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

// field -> [label, how a value reads]
const FIELDS = {
  name: ["Nomi", (v) => v],
  budget_usd: ["Budjet", (v) => number(v, " $")],
  total_area_m2: ["Umumiy maydon", (v) => number(v, " m²")],
  floors: ["Qavatlar soni", (v) => String(v)],
  start_date: ["Boshlanish sanasi", day],
  deadline: ["Tugash muddati", day],
};

/** One history entry as readable lines: "Budjet: 4 500 000 $ → 5 000 000 $". Shared with the admin page. */
export function changeLines(changes) {
  return Object.entries(changes).map(([field, [before, after]]) => {
    const [label, show] = FIELDS[field] ?? [field, String];
    return h("li", { "data-field": field }, h("span", { class: "muted" }, `${label}: `), `${show(before)} → ${show(after)}`);
  });
}

export function historyList(entries, withAuthor) {
  if (!entries.length) return h("p", { class: "muted empty" }, "Hali o'zgarish yo'q.");
  return h("ol", { class: "change-history" }, entries.map((entry) => h("li", {},
    h("div", { class: "review-head" },
      h("b", {}, dateTime(entry.changed_at)),
      withAuthor ? h("span", { class: "muted" }, entry.changed_by) : null),
    h("ul", { class: "change-lines" }, changeLines(entry.changes)),
    h("p", { class: "review-reason" }, entry.reason))));
}

function editForm(id, values, reload) {
  const inputs = {
    name: h("input", { id: "sd-name", maxlength: "255", value: values.name }),
    budget_usd: h("input", { id: "sd-budget_usd", type: "number", min: "0.01", step: "0.01", inputmode: "decimal",
                             value: values.budget_usd }),
    total_area_m2: h("input", { id: "sd-total_area_m2", type: "number", min: "0.01", step: "0.01", inputmode: "decimal",
                                value: values.total_area_m2 }),
    floors: h("input", { id: "sd-floors", type: "number", min: "1", max: "200", step: "1", inputmode: "numeric",
                         value: String(values.floors) }),
    start_date: h("input", { id: "sd-start_date", type: "date", value: values.start_date }),
    deadline: h("input", { id: "sd-deadline", type: "date", value: values.deadline }),
    reason: h("textarea", { id: "sd-reason", rows: "2", maxlength: "1000",
                            placeholder: "Masalan: investor qo'shimcha mablag' ajratdi" }),
  };
  return apiForm({
    className: "sd-form", submitLabel: "Saqlash",
    fields: [...Object.entries(FIELDS).map(([name, [label]]) => [name, label, inputs[name]]),
             ["reason", "O'zgarish sababi (majburiy)", inputs.reason]],
    // only what differs is sent: an untouched field never trips a rule (e.g. the start date once work started)
    values: () => {
      const data = { reason: inputs.reason.value.trim() };
      for (const name of Object.keys(FIELDS)) {
        const value = inputs[name].value.trim();
        if (value !== String(values[name])) data[name] = name === "floors" ? Number(value) : value;
      }
      return data;
    },
    async onSubmit(data) {
      await api(`/api/sites/${id}/details/`, { method: "PATCH", json: data });
      try { setUser(await api("/api/auth/me/")); } catch { /* the menu catches up on the next page */ }
      reload({ kind: "success", text: "O'zgarish saqlandi va darhol kuchga kirdi." });
    },
  });
}

/** An accountant sees the values; only the owner edits them (phase 18). */
function valuesCard(values) {
  return h("section", { class: "card" },
    h("h2", {}, "Ob'ekt ko'rsatkichlari"),
    h("p", { class: "muted small" }, "Bularni kompaniya egasi o'zgartiradi."),
    h("dl", { class: "facts sd-values" },
      ...Object.entries(FIELDS).flatMap(([name, [label, read]]) => [h("dt", {}, label), h("dd", {}, read(values[name]))])));
}

function fixedCard(fixed) {
  const rows = [
    ["Ruxsatnoma", fixed.permit_number],
    ["Kadastr raqami", fixed.cadastral_number],
    ["Turi", labelOf(SITE_TYPES, fixed.site_type)],
    ["Hudud", `${labelOf(REGIONS, fixed.region)}, ${fixed.district}`],
    ["Manzil", fixed.address],
  ];
  return h("section", { class: "card" },
    h("h2", {}, "O'zgarmaydigan ma'lumotlar"),
    h("p", { class: "muted small" }, "Bularni administrator tekshirgan; o'zgartirish uchun yangi tekshiruv kerak bo'ladi."),
    h("dl", { class: "facts" }, ...rows.flatMap(([label, value]) => [h("dt", {}, label), h("dd", {}, value)])));
}

function draw(view, id, details, history, notice, reload) {
  mount(view,
    ...siteHeader(id, details.values.name, "/details", "Ob'ekt ma'lumotlari"),
    notice ? h("p", { class: `notice notice-${notice.kind}`, role: "status" }, notice.text) : null,
    !can(OWNER) ? valuesCard(details.values) : h("section", { class: "card" },
      h("h2", {}, "Tahrirlash"),
      h("p", { class: "muted small" },
        "O'zgarish darhol kuchga kiradi va tarixda saqlanadi. Qavatlar sonini boshlangan qavatdan kam qilib, "
        + "boshlanish sanasini esa ish boshlangach o'zgartirib bo'lmaydi."),
      editForm(id, details.values, reload)),
    h("section", { class: "card" }, h("h2", {}, "O'zgarishlar tarixi"), historyList(history, true)),
    fixedCard(details.fixed),
  );
}

export async function renderSiteDetailsPage(view, [id], notice = null) {
  const hash = siteHash(id, "/details");
  if (!notice) mount(view, loading());
  try {
    const [details, history] = await Promise.all([api(`/api/sites/${id}/details/`), api(`/api/sites/${id}/changes/`)]);
    if (!stillOn(hash)) return;
    draw(view, id, details, history, notice, (next) => renderSiteDetailsPage(view, [id], next));
  } catch (error) {
    if (stillOn(hash)) mount(view, ...siteError(error, () => renderSiteDetailsPage(view, [id])));
  }
}
