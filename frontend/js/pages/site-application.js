// Company: apply for another site (#/my/new) and see one application with its decisions, fixing it when it
// was rejected (#/my/sites/{id}). The form is registration's site form (../site-form.js); the server checks again.
import { ApiError, api } from "../api.js";
import { REGIONS, SITE_TYPES, labelOf } from "../choices.js";
import { h, mount } from "../dom.js";
import { loading } from "../ui.js";
import { dateTime, day, number } from "../format.js";
import { setUser } from "../session.js";
import { SITE_FIELDS, buildField, clearFieldError, showFieldError, watchSiteDates } from "../site-form.js";
import { STATUS_TEXT, statusBadge } from "./my-applications.js";

const DECISIONS = { approved: "Tasdiqlandi", rejected: "Rad etildi" };
const KEEP_FILE = "Yangi fayl tanlamasangiz, avval yuborilgani qoladi.";

/** The form's fields. stored: {site_*_document: bool} of a saved application — its documents become optional. */
function fieldGrid(inputs, prefix, stored = null) {
  const specs = SITE_FIELDS.map((spec) => {
    if (!stored || spec.type !== "file") return spec;
    const hint = stored[spec.name] ? `Yuborilgan. ${KEEP_FILE}` : "Avval yuborilmagan.";
    return { ...spec, optional: true, hint };
  });
  const grid = h("div", { class: "grid-2" }, specs.map((spec) => buildField(spec, inputs, prefix)));
  watchSiteDates(inputs);
  return grid;
}

function fillValues(inputs, values) {
  for (const [name, value] of Object.entries(values)) {
    if (inputs[name] && value !== null && value !== undefined) inputs[name].input.value = String(value);
  }
}

/** Sends the form; field errors go under their inputs, the rest above the form. Returns the answer or null. */
async function send(form, inputs, topError, button, request) {
  const firstBad = Object.values(inputs).map((entry) => entry.input).find((input) => !input.checkValidity());
  if (firstBad) {
    firstBad.reportValidity();
    return null;
  }
  topError.hidden = true;
  Object.values(inputs).forEach(clearFieldError);
  const label = button.textContent;
  button.disabled = true;
  button.textContent = "Yuborilmoqda…";
  try {
    return await request(new FormData(form));
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
    const general = [];
    let first = null;
    for (const [name, messages] of Object.entries(error.fields)) {
      if (inputs[name]) {
        showFieldError(inputs[name], messages);
        first ??= inputs[name].input;
      } else {
        general.push(...messages);
      }
    }
    topError.textContent = [error.message, ...general].join(" ");
    topError.hidden = false;
    (first ?? topError).scrollIntoView({ block: "center" });
    return null;
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}

async function refreshMenu() {
  try { setUser(await api("/api/auth/me/")); } catch { /* the menu catches up on the next page */ }
}

function loadError(view, error, retry) {
  // 404 also for another company's application: "not found" either way, nothing more is revealed; retrying is pointless
  const notFound = error.status === 404;
  mount(view, h("section", { class: "card" },
    h("p", { class: "notice notice-error", role: "alert" }, notFound ? "Ob'ekt topilmadi." : error.message),
    h("div", { class: "actions actions-left" },
      notFound ? null : h("button", { class: "btn", type: "button", onclick: retry }, "Qayta urinish"),
      h("a", { class: "btn btn-ghost", href: "#/my" }, "Ariza holati")),
  ));
}

export function renderNewSite(view) {
  const inputs = {};
  const topError = h("div", { class: "notice notice-error", role: "alert", hidden: true });
  const submit = h("button", { type: "submit", class: "btn" }, "Arizani yuborish");

  async function onSubmit(event) {
    event.preventDefault();
    const site = await send(form, inputs, topError, submit,
      (data) => api("/api/sites/", { method: "POST", form: data }));
    if (!site) return;
    await refreshMenu();
    mount(view, h("section", { class: "card hero" },
      h("h1", {}, "Ariza yuborildi"),
      h("p", { class: "notice notice-success" },
        `"${site.name}" ob'ekti arizasi tekshiruvga yuborildi. Natijani "Ariza holati" sahifasida ko'rasiz.`),
      h("p", { class: "muted" }, "Holati: ", statusBadge(site.status)),
      h("div", { class: "actions" }, h("a", { class: "btn", href: "#/my" }, "Ariza holati")),
    ));
  }

  // novalidate: send() checks the fields itself and points at the first wrong one
  const form = h("form", { onsubmit: onSubmit, class: "register-form site-form", novalidate: true },
    fieldGrid(inputs, "ns"),
    h("div", { class: "actions actions-split" }, h("a", { class: "btn btn-ghost", href: "#/my" }, "Bekor qilish"), submit),
  );
  mount(view, h("section", { class: "card" },
    h("h1", {}, "Yangi ob'ekt arizasi"),
    h("p", { class: "muted" },
      "Ro'yxatdan o'tishdagi kabi ob'ekt ma'lumotlari va hujjatlari. Ariza administrator tomonidan tekshiriladi."),
    topError,
    form,
  ));
}

function historySection(history) {
  return h("section", { class: "card" },
    h("h2", {}, "Qarorlar tarixi"),
    history.length
      ? h("ol", { class: "review-history" }, history.map((item) => h("li", { "data-decision": item.decision },
        h("div", { class: "review-head" },
          h("b", {}, DECISIONS[item.decision] ?? item.decision),
          h("span", { class: "muted" }, dateTime(item.reviewed_at))),
        item.reason ? h("p", { class: "review-reason" }, item.reason) : null)))
      : h("p", { class: "muted" }, "Hali qaror yo'q."),
  );
}

function factsSection(fields, documents) {
  const v = fields;
  const yes = (name) => (documents[name] ? "yuborilgan" : "yuborilmagan");
  const rows = [
    ["Turi", labelOf(SITE_TYPES, v.site_type)],
    ["Hudud", `${labelOf(REGIONS, v.site_region)}, ${v.site_district}`],
    ["Manzil", v.site_address],
    ["Koordinatalar", `${v.site_latitude}, ${v.site_longitude}`],
    ["Kadastr raqami", v.site_cadastral_number],
    ["Ruxsatnoma", `${v.site_permit_number} (${day(v.site_permit_date)})`],
    ["Qavatlar", String(v.site_floors)],
    ["Umumiy maydon", number(v.site_total_area_m2, " m²")],
    ["Budjet", number(v.site_budget_usd, " $")],
    ["Muddat", `${day(v.site_start_date)} — ${day(v.site_deadline)}`],
    ["Hujjatlar", `kadastr: ${yes("site_cadastral_document")}, ruxsatnoma: ${yes("site_permit_document")}, `
      + `chizmalar: ${yes("site_project_document")}`],
  ];
  return h("section", { class: "card" },
    h("h2", {}, "Ariza ma'lumotlari"),
    h("dl", { class: "facts" }, ...rows.flatMap(([label, value]) => [h("dt", {}, label), h("dd", {}, value)])),
  );
}

function resubmitSection(view, app) {
  const inputs = {};
  const topError = h("div", { class: "notice notice-error", role: "alert", hidden: true });
  const submit = h("button", { type: "submit", class: "btn" }, "Tuzatib qayta yuborish");

  async function onSubmit(event) {
    event.preventDefault();
    const fresh = await send(form, inputs, topError, submit,
      (data) => api(`/api/sites/${app.id}/application/`, { method: "PUT", form: data }));
    if (!fresh) return;
    await refreshMenu();
    showApplication(view, fresh, "Ariza qayta yuborildi. Administrator uni yana ko'rib chiqadi.");
  }

  const form = h("form", { onsubmit: onSubmit, class: "register-form site-form", novalidate: true },
    fieldGrid(inputs, "rs", app.documents),
    h("div", { class: "actions actions-left" }, submit),
  );
  fillValues(inputs, app.fields);
  return h("section", { class: "card" },
    h("h2", {}, "Arizani tuzatish"),
    h("p", { class: "muted" }, "Rad etish sababini hisobga olib, kerakli ma'lumotni tuzating. Hujjatni almashtirish ixtiyoriy."),
    topError,
    form,
  );
}

function showApplication(view, app, flash = "") {
  mount(view,
    h("section", { class: "page-head" },
      h("div", {},
        h("h1", {}, app.name),
        h("p", { class: "muted" }, h("a", { href: "#/my" }, "← Ariza holati")),
      ),
      statusBadge(app.status),
    ),
    flash ? h("p", { class: "notice notice-success", role: "status" }, flash) : null,
    h("section", { class: "card" },
      h("p", { class: "muted" }, STATUS_TEXT[app.status] ?? ""),
      app.status === "rejected" ? h("p", { class: "notice notice-error rejection-reason" }, app.rejection_reason) : null,
      app.status === "approved"
        ? h("div", { class: "actions actions-left" }, h("a", { class: "btn", href: `#/sites/${app.id}` }, "Ob'ektni ochish"))
        : null,
    ),
    app.can_resubmit ? resubmitSection(view, app) : factsSection(app.fields, app.documents),
    historySection(app.history),
  );
}

export async function renderApplication(view, [id]) {
  const here = location.hash;
  mount(view, loading());
  let app;
  try {
    app = await api(`/api/sites/${id}/application/`);
  } catch (error) {
    if (location.hash !== here) return;   // the user moved on: a late answer must not overwrite the new page
    loadError(view, error, () => renderApplication(view, [id]));
    return;
  }
  if (location.hash !== here) return;
  showApplication(view, app);
}
