// Company: "Buyurtmalar" of a site — its purchase orders ("Keldi" / "Bekor qilish") and the company's suppliers.
// Orders are placed from a material's page. Every rule (open orders only, no future arrival date, the same company's
// active supplier) is the server's; its answer is shown under the field or at the top of the page.
import { api } from "../api.js";
import { h, mount } from "../dom.js";
import { day as formatDay, dateTime, number } from "../format.js";
import { icon } from "../icons.js";
import { emptyState, loading } from "../ui.js";
import { OFFICE, can } from "../session.js";
import { apiForm, quantityText } from "./materials.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

const FILTERS = [["ordered", "Ochiq"], ["received", "Kelgan"], ["cancelled", "Bekor qilingan"], ["all", "Hammasi"]];
const STATUS_PILL = { ordered: "pill-active", received: "pill-done", cancelled: "pill-plan" };

function errorText(error) {
  const texts = Object.values(error.fields ?? {}).flat();
  return texts.length ? texts.join(" ") : error.message;
}

function byName(a, b) {
  return a.name.localeCompare(b.name, "uz") || a.id - b.id;
}

function when(o) {
  if (o.status === "received") return `Keldi: ${formatDay(o.received_on)}`;
  if (o.status === "cancelled") return `Bekor qilindi: ${dateTime(o.cancelled_at)}`;
  return `Kutilmoqda: ${formatDay(o.expected_date)}${o.overdue ? " — kechikmoqda" : ""}`;
}

function orderRow(id, o, state, actions) {
  const unit = o.material.unit_label;
  const dateInput = h("input", { id: `recv-date-${o.id}`, type: "date", value: state.today, max: state.today,
                                 min: o.created_at.slice(0, 10), "aria-label": `Kelgan sana: ${o.material.name}` });
  return h("li", { class: `order-row${o.overdue ? " order-late" : ""}`, "data-id": String(o.id) },
    h("div", { class: "order-main" },
      h("a", { class: "order-material", href: siteHash(id, `/materials/${o.material.id}`) }, o.material.name),
      h("span", { class: "muted small" },
        `${o.supplier.name} · ${quantityText(o.quantity, unit)} × ${number(o.price_usd)} $ = `,
        h("strong", { class: "order-total" }, `${number(o.total_usd)} $`)),
      o.note ? h("span", { class: "muted small order-note" }, o.note) : null),
    h("div", { class: "order-state" },
      h("span", { class: `pill ${STATUS_PILL[o.status]}` }, o.status_label),
      h("span", { class: `small order-when${o.overdue ? " order-late-text" : ""}` },
        o.overdue ? icon("alert") : null, when(o))),
    o.status === "ordered"
      ? h("div", { class: "order-actions" },
        dateInput,
        h("button", { class: "btn btn-small", type: "button", onclick: () => actions.receive(o, dateInput.value) },
          icon("check"), "Keldi"),
        can(OFFICE)   // the foreman marks a delivery; cancelling is the office's decision (phase 18)
          ? h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.cancel(o) }, "Bekor qilish")
          : null)
      : null,
  );
}

function supplierInputs(prefix, initial = {}) {
  return {
    name: h("input", { id: `${prefix}-name`, maxlength: "150", autocomplete: "off", value: initial.name ?? "",
                       placeholder: "Masalan: Sement Savdo MChJ" }),
    phone: h("input", { id: `${prefix}-phone`, type: "tel", maxlength: "13", autocomplete: "off",
                        value: initial.phone ?? "", placeholder: "+998901234567" }),
    note: h("input", { id: `${prefix}-note`, maxlength: "500", autocomplete: "off", value: initial.note ?? "",
                       placeholder: "ixtiyoriy: to'lov, yetkazish muddati" }),
  };
}

function supplierForm(prefix, initial, submitLabel, onSubmit, onCancel) {
  const inputs = supplierInputs(prefix, initial);
  return apiForm({
    className: "sup-form", submitLabel, onCancel,
    fields: [["name", "Nomi", inputs.name], ["phone", "Telefon (ixtiyoriy)", inputs.phone], ["note", "Izoh", inputs.note]],
    values: () => ({ name: inputs.name.value.trim(), phone: inputs.phone.value.trim(), note: inputs.note.value.trim() }),
    onSubmit,
  });
}

function supplierRow(s, state, actions) {
  if (state.editing === s.id) {
    return h("li", { class: "worker-row worker-editing", "data-id": String(s.id) },
      supplierForm(`sup-edit-${s.id}`, s, "Saqlash", (data) => actions.editSupplier(s, data), () => actions.setEditing(null)));
  }
  return h("li", { class: "worker-row sup-row", "data-id": String(s.id) },
    h("div", { class: "worker-info" },
      h("strong", { class: "worker-name" }, s.name),
      h("span", { class: "muted small" }, [s.phone, s.note].filter(Boolean).join(" · "))),
    h("div", { class: "worker-actions" },
      s.is_active
        ? [h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.setEditing(s.id) }, "Tahrirlash"),
           h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.setActive(s, false) }, "Arxivlash")]
        : h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.setActive(s, true) }, "Arxivdan qaytarish")),
  );
}

function draw(view, id, state) {
  const hash = siteHash(id, "/orders");
  const redraw = () => { if (stillOn(hash)) draw(view, id, state); };
  const say = (kind, text) => { state.notice = { kind, text }; redraw(); };
  const replaceOrder = (fresh) => { state.orders = state.orders.map((o) => (o.id === fresh.id ? fresh : o)); };
  const replaceSupplier = (fresh) => {
    state.suppliers = state.suppliers.map((s) => (s.id === fresh.id ? fresh : s)).sort(byName);
  };

  const actions = {
    async receive(o, date) {
      try {
        const fresh = await api(`/api/sites/${id}/orders/${o.id}/receive/`, { method: "POST", json: date ? { date } : {} });
        replaceOrder(fresh);
        say("success", `Keldi: ${o.material.name} ${quantityText(o.quantity, o.material.unit_label)} — qoldiqqa qo'shildi.`);
      } catch (error) { say("error", errorText(error)); }
    },
    async cancel(o) {
      if (!confirm(`${o.material.name}, ${quantityText(o.quantity, o.material.unit_label)} (${o.supplier.name}) — buyurtma bekor qilinsinmi?`)) return;
      try {
        replaceOrder(await api(`/api/sites/${id}/orders/${o.id}/cancel/`, { method: "POST" }));
        say("success", `Bekor qilindi: ${o.material.name}`);
      } catch (error) { say("error", errorText(error)); }
    },
    setEditing(supplierId) { state.editing = supplierId; state.notice = null; redraw(); },
    async editSupplier(s, data) {
      const fresh = await api(`/api/suppliers/${s.id}/`, { method: "PATCH", json: data });
      replaceSupplier(fresh);
      state.editing = null;
      say("success", `Saqlandi: ${fresh.name}`);
    },
    async setActive(s, active) {
      if (!active && !confirm(`${s.name} arxivga o'tkazilsinmi? Unga yangi buyurtma berilmaydi; ochiq buyurtmalari kelishi mumkin.`)) return;
      try {
        replaceSupplier(await api(`/api/suppliers/${s.id}/${active ? "restore" : "archive"}/`, { method: "POST" }));
        say("success", `${active ? "Arxivdan qaytarildi" : "Arxivga o'tkazildi"}: ${s.name}`);
      } catch (error) { say("error", errorText(error)); }
    },
  };

  const counts = Object.fromEntries(FILTERS.map(([value]) => [value,
    value === "all" ? state.orders.length : state.orders.filter((o) => o.status === value).length]));
  const shown = state.filter === "all" ? state.orders : state.orders.filter((o) => o.status === state.filter);
  const openTotal = state.orders.filter((o) => o.status === "ordered").reduce((sum, o) => sum + o.total_usd, 0);
  const late = state.orders.filter((o) => o.overdue).length;
  const segment = (value, label, current, set) => h("button", {
    type: "button", class: "seg", "aria-pressed": String(current === value), onclick: () => { set(value); redraw(); },
  }, label);

  const activeSuppliers = state.suppliers.filter((s) => s.is_active);
  const archived = state.suppliers.filter((s) => !s.is_active);
  const suppliersShown = state.supplierFilter === "active" ? activeSuppliers : archived;
  const addSupplier = supplierForm("sup-add", {}, "Qo'shish", async (data) => {
    const created = await api("/api/suppliers/", { method: "POST", json: data });
    state.suppliers = [...state.suppliers, created].sort(byName);
    state.supplierFilter = "active";
    say("success", `Qo'shildi: ${created.name}`);
    view.querySelector("#sup-add-name")?.focus();
  });

  mount(view,
    ...siteHeader(id, state.site.name, "/orders", can(OFFICE) ? "Material buyurtmalari va yetkazib beruvchilar"
      : "Material buyurtmalari — kelganini belgilang"),
    state.notice ? h("p", { class: `notice notice-${state.notice.kind} page-notice`,
                            role: state.notice.kind === "error" ? "alert" : "status" }, state.notice.text) : null,
    h("section", { class: "card" },
      h("div", { class: "site-card-head" },
        h("h2", {}, "Buyurtmalar"),
        h("div", { class: "segmented order-filter", role: "group", "aria-label": "Ko'rsatish" },
          ...FILTERS.map(([value, label]) => segment(value, `${label} (${counts[value]})`, state.filter,
            (v) => { state.filter = v; })))),
      counts.ordered ? h("p", { class: "muted small order-summary" },
        can(OFFICE)
          ? `Ochiq buyurtmalar: ${counts.ordered} ta, ${number(Math.round(openTotal * 100) / 100)} $ — budjetda "kutilayotgan" bo'lib ko'rinadi.`
          : `Ochiq buyurtmalar: ${counts.ordered} ta.`,
        late ? h("span", { class: "order-late-text" }, ` Kechikkan: ${late} ta.`) : null) : null,
      shown.length
        ? h("ul", { class: "order-list" }, ...shown.map((o) => orderRow(id, o, state, actions)))
        : emptyState({ iconName: "truck", text: state.orders.length ? "Bu bo'limda buyurtma yo'q."
          : "Hali buyurtma berilmagan. Buyurtma material sahifasidan beriladi.",
        action: state.orders.length ? null
          : h("a", { class: "btn", href: siteHash(id, "/materials") }, icon("package"), "Materiallarga o'tish") }),
    ),
    !can(OFFICE) ? null : h("section", { class: "card" },
      h("h2", {}, "Yangi yetkazib beruvchi"),
      h("p", { class: "muted small" }, "Kompaniya bo'yicha umumiy ro'yxat — barcha ob'ektlar uchun."),
      addSupplier),
    !can(OFFICE) ? null : h("section", { class: "card" },
      h("div", { class: "site-card-head" },
        h("h2", {}, "Yetkazib beruvchilar"),
        h("div", { class: "segmented", role: "group", "aria-label": "Yetkazib beruvchilarni ko'rsatish" },
          segment("active", `Faol (${activeSuppliers.length})`, state.supplierFilter, (v) => { state.supplierFilter = v; state.editing = null; }),
          segment("archived", `Arxiv (${archived.length})`, state.supplierFilter, (v) => { state.supplierFilter = v; state.editing = null; }))),
      suppliersShown.length
        ? h("ul", { class: "worker-list" }, ...suppliersShown.map((s) => supplierRow(s, state, actions)))
        : emptyState({ iconName: "inbox", text: state.supplierFilter === "active"
          ? "Hali yetkazib beruvchi qo'shilmagan." : "Arxiv bo'sh." }),
    ),
  );
}

export async function renderOrdersPage(view, [id]) {
  const hash = siteHash(id, "/orders");
  mount(view, loading());
  try {
    // The orders request also checks access: another company's site is 404, a not yet approved one 403.
    // suppliers are the office's (phase 18): a foreman's page is built without them
    const [data, suppliers] = await Promise.all([api(`/api/sites/${id}/orders/`), can(OFFICE) ? api("/api/suppliers/") : []]);
    if (!stillOn(hash)) return;
    const hasOpen = data.orders.some((o) => o.status === "ordered");
    draw(view, id, { site: data.site, today: data.today, orders: data.orders, suppliers: suppliers.sort(byName),
                     filter: hasOpen || !data.orders.length ? "ordered" : "all", supplierFilter: "active",
                     editing: null, notice: null });
  } catch (error) {
    if (stillOn(hash)) mount(view, ...siteError(error, () => renderOrdersPage(view, [id])));
  }
}
