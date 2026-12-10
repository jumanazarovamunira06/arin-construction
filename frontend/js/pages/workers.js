// Company: "Ishchilar" tab of a site — the company's roster: add, edit, archive / bring back.
// Workers belong to the company, not to one site; the tab sits under the site only for navigation.
import { api } from "../api.js";
import { WORKER_TRADES } from "../choices.js";
import { h, mount } from "../dom.js";
import { icon } from "../icons.js";
import { OFFICE, avatar, can } from "../session.js";
import { emptyState } from "../ui.js";
import { loading } from "../ui.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

const FIELDS = ["full_name", "trade", "phone"];   // = the API's field names, so server errors map onto inputs

function byName(a, b) {
  return a.full_name.localeCompare(b.full_name, "uz") || a.id - b.id;
}

/**
 * A worker form. onSubmit(data) returns a promise; an ApiError with field errors is shown under the fields.
 * prefix keeps element ids unique when several forms are on the page.
 */
// onStart: runs on every submit, before the request (the page clears its old notice there)
function workerForm({ prefix, initial = {}, submitLabel, onSubmit, onCancel, onStart }) {
  const inputs = {
    full_name: h("input", { id: `${prefix}-full_name`, maxlength: "150", autocomplete: "off",
                            value: initial.full_name ?? "", placeholder: "Masalan: Akmal Karimov" }),
    trade: h("select", { id: `${prefix}-trade` },
      h("option", { value: "" }, "Tanlang"),
      ...WORKER_TRADES.map(([value, label]) => h("option", { value, selected: value === initial.trade }, label))),
    phone: h("input", { id: `${prefix}-phone`, type: "tel", maxlength: "13", autocomplete: "off",
                        value: initial.phone ?? "", placeholder: "+998901234567" }),
  };
  const errors = {};
  const wrapper = {};
  const field = (name, label) => {
    errors[name] = h("span", { class: "field-error", id: `${prefix}-${name}-error`, hidden: true });
    inputs[name].setAttribute("aria-describedby", errors[name].id);
    inputs[name].addEventListener("input", () => { errors[name].hidden = true; wrapper[name].classList.remove("has-error"); });
    return h("div", { class: "field" }, h("label", { for: inputs[name].id }, label), inputs[name], errors[name]);
  };
  for (const [name, label] of [["full_name", "F.I.Sh."], ["trade", "Kasbi"], ["phone", "Telefon (ixtiyoriy)"]]) {
    wrapper[name] = field(name, label);
  }
  const message = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  const submit = h("button", { class: "btn", type: "submit" }, submitLabel);

  function showErrors(error) {
    let placed = false;
    for (const name of FIELDS) {
      const text = error.fields?.[name]?.join(" ");
      if (!text) continue;
      errors[name].textContent = text;
      errors[name].hidden = false;
      wrapper[name].classList.add("has-error");
      placed = true;
    }
    if (!placed) {
      message.textContent = error.message;
      message.hidden = false;
    }
  }

  const form = h("form", { class: "worker-form", novalidate: true },
    message,
    h("div", { class: "worker-form-fields" }, wrapper.full_name, wrapper.trade, wrapper.phone),
    h("div", { class: "actions actions-left" }, submit,
      onCancel ? h("button", { class: "btn btn-ghost", type: "button", onclick: onCancel }, "Bekor qilish") : null),
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    message.hidden = true;
    onStart?.();
    submit.disabled = true;
    try {
      await onSubmit({
        full_name: inputs.full_name.value.trim(), trade: inputs.trade.value, phone: inputs.phone.value.trim(),
      });
    } catch (error) {
      if (form.isConnected) showErrors(error);
    } finally {
      submit.disabled = false;
    }
  });
  return form;
}

function workerRow(state, worker, actions) {
  if (state.editing === worker.id) {
    return h("li", { class: "worker-row worker-editing", "data-id": String(worker.id) },
      workerForm({
        prefix: `edit-${worker.id}`, initial: worker, submitLabel: "Saqlash",
        onSubmit: (data) => actions.edit(worker, data), onCancel: () => actions.setEditing(null),
        onStart: actions.clearNotice,
      }));
  }
  const details = [worker.trade_label, worker.phone].filter(Boolean).join(" · ");
  return h("li", { class: "worker-row", "data-id": String(worker.id) },
    h("div", { class: "worker-who" },
      avatar(worker.full_name),
      h("div", { class: "worker-info" },
        h("strong", { class: "worker-name" }, worker.full_name),
        h("span", { class: "muted small" }, details))),
    !can(OFFICE) ? null : h("div", { class: "worker-actions" },   // the foreman sees the list only (phase 18)
      worker.is_active
        ? [h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.setEditing(worker.id) }, "Tahrirlash"),
           h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.archive(worker) }, "Arxivlash")]
        : h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.restore(worker) }, "Arxivdan qaytarish")),
  );
}

function draw(view, id, state) {
  const hash = siteHash(id, "/workers");
  const redraw = () => { if (stillOn(hash)) draw(view, id, state); };
  const replace = (fresh) => {
    state.workers = state.workers.map((w) => (w.id === fresh.id ? fresh : w)).sort(byName);
  };
  const failed = (error) => {
    state.notice = { kind: "error", text: error.message };
    redraw();
  };
  const actions = {
    // a new attempt: the last "Qo'shildi: …" must not stay on screen next to a fresh error
    clearNotice() { state.notice = null; view.querySelector(".page-notice")?.remove(); },
    setEditing(workerId) { state.editing = workerId; state.notice = null; redraw(); },
    async edit(worker, data) {
      const fresh = await api(`/api/workers/${worker.id}/`, { method: "PATCH", json: data });
      replace(fresh);
      state.editing = null;
      state.notice = { kind: "success", text: `Saqlandi: ${fresh.full_name}` };
      redraw();
    },
    async archive(worker) {
      if (!confirm(`${worker.full_name} arxivga o'tkazilsinmi? Davomat tarixi saqlanadi, istalgan vaqt qaytarish mumkin.`)) return;
      try {
        replace(await api(`/api/workers/${worker.id}/archive/`, { method: "POST" }));
        state.notice = { kind: "success", text: `Arxivga o'tkazildi: ${worker.full_name}` };
        redraw();
      } catch (error) { failed(error); }
    },
    async restore(worker) {
      try {
        replace(await api(`/api/workers/${worker.id}/restore/`, { method: "POST" }));
        state.notice = { kind: "success", text: `Arxivdan qaytarildi: ${worker.full_name}` };
        redraw();
      } catch (error) { failed(error); }
    },
  };

  const active = state.workers.filter((w) => w.is_active);
  const archived = state.workers.filter((w) => !w.is_active);
  const shown = state.filter === "active" ? active : archived;
  const filterButton = (value, label) => h("button", {
    type: "button", class: "seg", "aria-pressed": String(state.filter === value),
    onclick: () => { state.filter = value; state.editing = null; redraw(); },
  }, label);

  const addForm = workerForm({
    prefix: "add", submitLabel: "Qo'shish", onStart: actions.clearNotice,
    async onSubmit(data) {
      const created = await api("/api/workers/", { method: "POST", json: data });
      state.workers = [...state.workers, created].sort(byName);
      state.filter = "active";
      state.notice = { kind: "success", text: `Qo'shildi: ${created.full_name}` };
      redraw();
      view.querySelector("#add-full_name")?.focus();   // ready for the next one
    },
  });

  mount(view,
    ...siteHeader(id, state.site.name, "/workers", "Kompaniya ishchilari — barcha ob'ektlar uchun umumiy ro'yxat"),
    state.notice ? h("p", { class: `notice notice-${state.notice.kind} page-notice`, role: "status" }, state.notice.text) : null,
    can(OFFICE) ? h("section", { class: "card" }, h("h2", {}, "Yangi ishchi"), addForm) : null,
    h("section", { class: "card" },
      h("div", { class: "site-card-head" },
        h("h2", {}, "Ro'yxat"),
        h("div", { class: "segmented", role: "group", "aria-label": "Ko'rsatish" },
          filterButton("active", `Faol (${active.length})`), filterButton("archived", `Arxiv (${archived.length})`))),
      shown.length
        ? h("ul", { class: "worker-list" }, ...shown.map((w) => workerRow(state, w, actions)))
        : state.filter === "active"
          ? emptyState({ iconName: "users", text: "Hali ishchi qo'shilmagan.", action: h("button", {
            class: "btn", type: "button", onclick: () => view.querySelector("#add-full_name")?.focus() },
          icon("plus"), "Birinchi ishchini qo'shing") })
          : emptyState({ iconName: "inbox", text: "Arxiv bo'sh." }),
    ),
  );
}

export async function renderWorkersPage(view, [id]) {
  const hash = siteHash(id, "/workers");
  mount(view, loading());
  try {
    // The site request also checks access: another company's site is 404, a not yet approved one 403.
    const [sheet, workers] = await Promise.all([api(`/api/sites/${id}/attendance/`), api("/api/workers/")]);
    if (!stillOn(hash)) return;
    draw(view, id, { site: sheet.site, workers: workers.sort(byName), filter: "active", editing: null, notice: null });
  } catch (error) {
    if (stillOn(hash)) mount(view, ...siteError(error, () => renderWorkersPage(view, [id])));
  }
}
