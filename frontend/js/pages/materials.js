// Company: "Materiallar" tab of a site — every material with its stock and how many days it lasts.
// The server computes the stock (received - used) and the pace (average use over the last 7 days);
// this page only shows it. A material is opened for its book on #/sites/{id}/materials/{mid}.
import { api } from "../api.js";
import { MATERIAL_UNITS } from "../choices.js";
import { h, mount } from "../dom.js";
import { icon } from "../icons.js";
import { emptyState, loading, setWidth } from "../ui.js";
import { number } from "../format.js";
import { SITE_STAFF, can } from "../session.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

/**
 * A small form whose field names equal the API's, so server errors land under the right input.
 * fields: [[name, label, inputElement], ...]; onSubmit(values) returns a promise (an ApiError is shown).
 */
export function apiForm({ className, fields, submitLabel, values, onSubmit, onCancel }) {
  const errors = {}, wrappers = {};
  for (const [name, label, input] of fields) {
    errors[name] = h("span", { class: "field-error", id: `${input.id}-error`, hidden: true });
    input.setAttribute("aria-describedby", errors[name].id);
    const clear = () => { errors[name].hidden = true; wrappers[name].classList.remove("has-error"); };
    input.addEventListener("input", clear);
    input.addEventListener("change", clear);
    wrappers[name] = h("div", { class: "field" }, h("label", { for: input.id }, label), input, errors[name]);
  }
  const message = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  const submit = h("button", { class: "btn", type: "submit" }, submitLabel);
  const form = h("form", { class: className, novalidate: true },
    message,
    h("div", { class: `${className}-fields` }, ...fields.map(([name]) => wrappers[name])),
    h("div", { class: "actions actions-left" }, submit,
      onCancel ? h("button", { class: "btn btn-ghost", type: "button", onclick: onCancel }, "Bekor qilish") : null));

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    message.hidden = true;
    submit.disabled = true;
    try {
      await onSubmit(values());
    } catch (error) {
      if (!form.isConnected) return;
      let placed = false;
      for (const [name] of fields) {
        const text = error.fields?.[name]?.join(" ");
        if (!text) continue;
        errors[name].textContent = text;
        errors[name].hidden = false;
        wrappers[name].classList.add("has-error");
        placed = true;
      }
      if (!placed) {
        // a refusal without field errors (e.g. 409) carries its reason in the message, not in an empty {}
        const fieldTexts = Object.values(error.fields ?? {}).flat();
        message.textContent = fieldTexts.length ? fieldTexts.join(" ") : error.message;
        message.hidden = false;
      }
    } finally {
      submit.disabled = false;
    }
  });
  return form;
}

/** Inputs of the material card (add here, edit on the material page). */
export function materialInputs(prefix, initial = {}) {
  return {
    name: h("input", { id: `${prefix}-name`, maxlength: "100", autocomplete: "off", value: initial.name ?? "",
                       placeholder: "Masalan: Sement M400" }),
    unit: h("select", { id: `${prefix}-unit`, disabled: Boolean(initial.has_movements) },
      h("option", { value: "" }, "Tanlang"),
      ...MATERIAL_UNITS.map(([value, label]) => h("option", { value, selected: value === initial.unit }, label))),
    price_usd: h("input", { id: `${prefix}-price_usd`, type: "number", min: "0", step: "0.01", inputmode: "decimal",
                            value: initial.price_usd ?? "", placeholder: "ixtiyoriy" }),
  };
}

export function quantityText(value, unitLabel) {
  return `${number(value)} ${unitLabel}`;
}

/** "~4,5 kun" / "tugagan" / "sarf yo'q" — the days-left cell, worded so "unknown" never reads as "plenty". */
export function daysLeftText(m) {
  if (m.days_left === null) return m.stock > 0 ? "Sarf yo'q (7 kun)" : "—";
  if (m.stock <= 0) return "Tugagan";
  return `~${number(m.days_left)} kun`;
}

/** "How many days it lasts" as a bar. Only a picture of the server's days_left: full at 3× the low-stock limit
 *  (so the limit sits at one third), empty when the stock is gone; no bar without a usage-based estimate. */
function daysMeter(m, lowDays) {
  if (m.days_left === null) return null;
  const left = m.stock <= 0 ? 0 : Number(m.days_left);
  return h("div", { class: "mat-days-meter", role: "img", "aria-label": `Yetadi: ${daysLeftText(m)}` },
    setWidth(h("span", {}), (left / (lowDays * 3)) * 100));
}

function materialRow(id, m, onDelete, lowDays) {
  return h("li", { class: `mat-row${m.low ? " mat-low" : ""}`, "data-id": String(m.id) },
    h("div", { class: "mat-info" },
      h("a", { class: "mat-name", href: siteHash(id, `/materials/${m.id}`) },
        m.low ? h("span", { class: "mat-flag", title: "Kam qoldi" }, icon("alert")) : null, m.name),
      h("span", { class: "muted small" },
        m.daily_use === null ? `Birligi: ${m.unit_label}` : `Kuniga ~${quantityText(m.daily_use, m.unit_label)}`)),
    h("div", { class: "mat-figures" },
      h("strong", { class: "mat-stock" }, quantityText(m.stock, m.unit_label)),
      h("span", { class: "mat-days" }, m.low ? `Kam qoldi: ${daysLeftText(m)}` : daysLeftText(m)),
      daysMeter(m, lowDays)),
    m.has_movements || !can(SITE_STAFF) ? null
      : h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => onDelete(m) }, "O'chirish"),
  );
}

function draw(view, id, state) {
  const hash = siteHash(id, "/materials");
  const redraw = () => { if (stillOn(hash)) draw(view, id, state); };
  const inputs = materialInputs("add");

  const addForm = apiForm({
    className: "mat-form", submitLabel: "Qo'shish",
    fields: [["name", "Nomi", inputs.name], ["unit", "O'lchov birligi", inputs.unit], ["price_usd", "Narxi, $ (1 birlik)", inputs.price_usd]],
    values: () => ({ name: inputs.name.value.trim(), unit: inputs.unit.value, price_usd: inputs.price_usd.value }),
    async onSubmit(data) {
      const created = await api(`/api/sites/${id}/materials/`, { method: "POST", json: data });
      Object.assign(state, await api(`/api/sites/${id}/materials/`));   // the server's order and figures
      state.notice = { kind: "success", text: `Qo'shildi: ${created.name}. Endi uni ochib, kelgan miqdorni yozing.` };
      redraw();
      view.querySelector("#add-name")?.focus();
    },
  });

  async function remove(m) {
    if (!confirm(`«${m.name}» o'chirilsinmi? Unda hali yozuv yo'q.`)) return;
    try {
      await api(`/api/sites/${id}/materials/${m.id}/`, { method: "DELETE" });
      state.materials = state.materials.filter((x) => x.id !== m.id);
      state.notice = { kind: "success", text: `O'chirildi: ${m.name}` };
    } catch (error) {
      state.notice = { kind: "error", text: error.fields ? Object.values(error.fields).flat().join(" ") : error.message };
    }
    redraw();
  }

  const low = state.materials.filter((m) => m.low);
  mount(view,
    ...siteHeader(id, state.site.name, "/materials", "Materiallar zaxirasi"),
    state.notice ? h("p", { class: `notice notice-${state.notice.kind}`, role: "status" }, state.notice.text) : null,
    low.length ? h("p", { class: "notice notice-warn mat-alert", role: "status" },
      `Kam qolgan: ${low.map((m) => m.name).join(", ")} — ${number(state.low_stock_days)} kundan kamga yetadi. Buyurtma bering.`) : null,
    h("section", { class: "card" },
      h("h2", {}, "Ro'yxat"),
      state.materials.length
        ? [h("ul", { class: "mat-list" }, ...state.materials.map((m) => materialRow(id, m, remove, state.low_stock_days))),
           h("p", { class: "muted small" },
             `«Necha kunga yetadi» — so'nggi ${state.window_days} kundagi o'rtacha sarf bo'yicha taxmin.`)]
        : emptyState({ iconName: "package", text: "Hali material qo'shilmagan.", action: !can(SITE_STAFF) ? null : h("button", {
          class: "btn", type: "button", onclick: () => view.querySelector("#add-name")?.focus() },
        icon("plus"), "Birinchi materialni qo'shing") })),
    // materials are kept by the people on the site; an accountant only reads them (phase 18)
    can(SITE_STAFF) ? h("section", { class: "card" }, h("h2", {}, "Yangi material"), addForm) : null,
  );
}

export async function renderMaterialsPage(view, [id]) {
  const hash = siteHash(id, "/materials");
  mount(view, loading());
  try {
    const data = await api(`/api/sites/${id}/materials/`);
    if (!stillOn(hash)) return;
    draw(view, id, { ...data, notice: null });
  } catch (error) {
    if (stillOn(hash)) mount(view, ...siteError(error, () => renderMaterialsPage(view, [id])));
  }
}
