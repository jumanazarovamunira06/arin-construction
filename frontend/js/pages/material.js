// Company: one material of a site — its stock, the "Keldi / Ishlatildi" form, ordering it (16), the book, and the card.
// Every rule (no use beyond the stock on any day, no future dates, no deleting a delivery already used)
// is the server's; its answer is shown under the field it is about.
import { api } from "../api.js";
import { h, mount } from "../dom.js";
import { icon } from "../icons.js";
import { loading } from "../ui.js";
import { day as formatDay, number } from "../format.js";
import { apiForm, daysLeftText, materialInputs, quantityText } from "./materials.js";
import { OFFICE, SITE_STAFF, can } from "../session.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

const KINDS = [["receipt", "Keldi"], ["usage", "Ishlatildi"]];

function errorText(error) {
  return error.fields ? Object.values(error.fields).flat().join(" ") : error.message;
}

function summary(m, lowDays, openOrders) {
  const next = openOrders.length ? openOrders.reduce((a, b) => (a.expected_date <= b.expected_date ? a : b)) : null;
  return h("section", { class: `card mat-summary${m.low ? " mat-low" : ""}` },
    h("div", { class: "mat-summary-item" }, h("span", { class: "muted small" }, "Qoldiq"),
      h("strong", { class: "mat-summary-stock" }, quantityText(m.stock, m.unit_label))),
    h("div", { class: "mat-summary-item" }, h("span", { class: "muted small" }, "O'rtacha sarf"),
      h("strong", {}, m.daily_use === null ? "—" : `${quantityText(m.daily_use, m.unit_label)} / kun`)),
    h("div", { class: "mat-summary-item" }, h("span", { class: "muted small" }, "Necha kunga yetadi"),
      h("strong", { class: "mat-summary-days" }, daysLeftText(m))),
    m.low ? h("p", { class: "notice notice-warn mat-summary-note" },
      next ? `Zaxira ${number(lowDays)} kundan kamga yetadi — buyurtma kutilmoqda (${formatDay(next.expected_date)}).`
        : `Zaxira ${number(lowDays)} kundan kamga yetadi — buyurtma bering.`) : null,
  );
}

function movementForm(id, state, onSaved) {
  const today = state.today;
  const inputs = {
    kind: h("select", { id: "mv-kind" }, ...KINDS.map(([value, label]) => h("option", { value }, label))),
    quantity: h("input", { id: "mv-quantity", type: "number", min: "0.001", step: "any", inputmode: "decimal",
                           autocomplete: "off", placeholder: state.material.unit_label }),
    date: h("input", { id: "mv-date", type: "date", value: today, max: today }),
    note: h("input", { id: "mv-note", maxlength: "300", autocomplete: "off", placeholder: "ixtiyoriy: kimdan, qaysi qavatga" }),
    // receipts only; left empty the server takes the material's current price (B2)
    price_usd: h("input", { id: "mv-price_usd", type: "number", min: "0", step: "0.01", inputmode: "decimal",
                            autocomplete: "off",
                            placeholder: state.material.price_usd === null ? "narxi noma'lum" : `${number(state.material.price_usd)} (joriy narx)` }),
  };
  inputs.kind.value = state.lastKind;
  const priceShown = () => {
    const field = inputs.price_usd.closest(".field");
    if (field) field.hidden = inputs.kind.value !== "receipt";
  };
  inputs.kind.addEventListener("change", priceShown);
  const form = apiForm({
    className: "mv-form", submitLabel: "Yozish",
    fields: [["kind", "Turi", inputs.kind], ["quantity", `Miqdor, ${state.material.unit_label}`, inputs.quantity],
             ["price_usd", "Narxi, $ (1 birlik)", inputs.price_usd], ["date", "Sana", inputs.date], ["note", "Izoh", inputs.note]],
    values: () => {
      const data = { kind: inputs.kind.value, quantity: inputs.quantity.value, date: inputs.date.value,
                     note: inputs.note.value.trim() };
      const price = inputs.price_usd.value.trim();
      if (data.kind === "receipt" && price !== "") data.price_usd = price;
      return data;
    },
    async onSubmit(data) {
      const fresh = await api(`/api/sites/${id}/materials/${state.material.id}/movements/`, { method: "POST", json: data });
      state.lastKind = data.kind;
      onSaved(fresh, `Yozildi: ${data.kind === "receipt" ? "keldi" : "ishlatildi"} ${quantityText(Number(data.quantity), state.material.unit_label)}`);
    },
  });
  priceShown();
  return form;
}

/** "Buyurtma berish": the company's active suppliers; the price starts at the material's own price. */
function orderForm(id, state, onPlaced) {
  if (!state.suppliers.length) {
    return h("p", { class: "muted" }, "Buyurtma berish uchun avval yetkazib beruvchi qo'shing: ",
      h("a", { href: siteHash(id, "/orders") }, "Buyurtmalar → Yetkazib beruvchilar"), ".");
  }
  const m = state.material;
  const inputs = {
    supplier: h("select", { id: "ord-supplier" }, h("option", { value: "" }, "Tanlang"),
      ...state.suppliers.map((s) => h("option", { value: String(s.id), selected: state.suppliers.length === 1 }, s.name))),
    quantity: h("input", { id: "ord-quantity", type: "number", min: "0.001", step: "any", inputmode: "decimal",
                           autocomplete: "off", placeholder: m.unit_label }),
    price_usd: h("input", { id: "ord-price_usd", type: "number", min: "0", step: "0.01", inputmode: "decimal",
                            autocomplete: "off", value: m.price_usd === null ? "" : String(m.price_usd) }),
    expected_date: h("input", { id: "ord-expected_date", type: "date", min: state.today }),
    note: h("input", { id: "ord-note", maxlength: "300", autocomplete: "off", placeholder: "ixtiyoriy" }),
  };
  return apiForm({
    className: "mv-form ord-form", submitLabel: "Buyurtma berish",
    fields: [["supplier", "Yetkazib beruvchi", inputs.supplier], ["quantity", `Miqdor, ${m.unit_label}`, inputs.quantity],
             ["price_usd", "Narxi, $ (1 birlik)", inputs.price_usd], ["expected_date", "Kutilgan sana", inputs.expected_date],
             ["note", "Izoh", inputs.note]],
    values: () => ({ supplier: inputs.supplier.value, quantity: inputs.quantity.value, price_usd: inputs.price_usd.value,
                     expected_date: inputs.expected_date.value, note: inputs.note.value.trim() }),
    async onSubmit(data) {
      onPlaced(await api(`/api/sites/${id}/materials/${m.id}/orders/`, { method: "POST", json: data }));
    },
  });
}

function openOrdersList(id, orders, unitLabel) {
  if (!orders.length) return null;
  return h("div", { class: "ord-open" },
    h("h3", {}, `Ochiq buyurtmalar (${orders.length})`),
    h("ul", { class: "ord-open-list" }, ...orders.map((o) => h("li", { class: o.overdue ? "order-late-text" : "" },
      o.overdue ? icon("alert") : null,
      `${quantityText(o.quantity, unitLabel)} — ${o.supplier.name}, kutilmoqda ${formatDay(o.expected_date)}`,
      o.overdue ? " (kechikmoqda)" : ""))),
    h("a", { class: "small", href: siteHash(id, "/orders") }, "Barcha buyurtmalar →"));
}

function bookRow(m, unitLabel, onDelete) {
  const sign = m.kind === "receipt" ? "+" : "−";
  return h("li", { class: `mv-row mv-${m.kind}`, "data-id": String(m.id) },
    h("span", { class: "mv-date" }, formatDay(m.date)),
    h("span", { class: "mv-kind" }, m.kind_label),
    h("strong", { class: "mv-qty" }, `${sign}${quantityText(m.quantity, unitLabel)}`),
    m.kind === "receipt"
      ? h("span", { class: `small mv-price${m.price_usd === null ? " mv-price-unknown" : ""}` },
        m.price_usd === null ? "narxsiz" : `${number(m.price_usd)} $ / ${unitLabel}`)
      : h("span", { class: "mv-price" }),
    h("span", { class: "muted small mv-note" }, m.note),
    // a receipt made by an order's "Keldi" is not deleted alone (the server refuses it too)
    m.from_order
      ? h("span", { class: "pill pill-info mv-from-order", title: "Buyurtma orqali keldi" }, "Buyurtmadan")
      : !can(SITE_STAFF) ? h("span", {})
      : h("button", { class: "btn btn-ghost btn-small", type: "button", "aria-label": `O'chirish: ${formatDay(m.date)} ${m.kind_label} ${number(m.quantity)}`,
                      onclick: () => onDelete(m) }, "O'chirish"));
}

function draw(view, id, state) {
  const hash = siteHash(id, `/materials/${state.material.id}`);
  const redraw = () => { if (stillOn(hash)) draw(view, id, state); };
  const m = state.material;
  const update = (fresh, text, kind = "success") => {
    Object.assign(state, { material: fresh.material, movements: fresh.movements, notice: { kind, text } });
    redraw();
  };

  async function removeEntry(entry) {
    if (!confirm(`${formatDay(entry.date)} — ${entry.kind_label.toLowerCase()} ${quantityText(entry.quantity, m.unit_label)}. Bu yozuv o'chirilsinmi?`)) return;
    try {
      update(await api(`/api/sites/${id}/movements/${entry.id}/`, { method: "DELETE" }), "Yozuv o'chirildi.");
    } catch (error) {
      state.notice = { kind: "error", text: errorText(error) };
      redraw();
    }
  }

  let card;
  if (state.editing) {
    const inputs = materialInputs("edit", m);
    card = apiForm({
      className: "mat-form", submitLabel: "Saqlash", onCancel: () => { state.editing = false; redraw(); },
      fields: [["name", "Nomi", inputs.name], ["unit", "O'lchov birligi", inputs.unit], ["price_usd", "Narxi, $ (1 birlik)", inputs.price_usd]],
      values: () => ({ name: inputs.name.value.trim(), price_usd: inputs.price_usd.value,
                       ...(m.has_movements ? {} : { unit: inputs.unit.value }) }),
      async onSubmit(data) {
        const fresh = await api(`/api/sites/${id}/materials/${m.id}/`, { method: "PATCH", json: data });
        state.editing = false;
        update({ material: fresh, movements: state.movements }, `Saqlandi: ${fresh.name}`);
      },
    });
  } else {
    card = h("div", { class: "mat-card-view" },
      h("span", {}, `Birligi: ${m.unit_label} · Narxi: ${m.price_usd === null ? "ko'rsatilmagan" : `${number(m.price_usd)} $`}`),
      can(SITE_STAFF)
        ? h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => { state.editing = true; redraw(); } }, "Tahrirlash")
        : null);
  }

  mount(view,
    ...siteHeader(id, state.site.name, "/materials", null),
    h("a", { class: "back-link", href: siteHash(id, "/materials") }, "← Barcha materiallar"),
    h("h2", { class: "mat-title" }, m.name),
    state.notice ? h("p", { class: `notice notice-${state.notice.kind}`, role: state.notice.kind === "error" ? "alert" : "status" },
      state.notice.text) : null,
    summary(m, state.lowDays, state.openOrders),
    // phase 18: receipts and usage are the site's work, placing an order is the office's
    can(SITE_STAFF) ? h("section", { class: "card" }, h("h2", {}, "Keldi yoki ishlatildi"),
      movementForm(id, state, (fresh, text) => update(fresh, text))) : null,
    !can(OFFICE) && !state.openOrders.length ? null
      : h("section", { class: "card" }, h("h2", {}, can(OFFICE) ? "Buyurtma berish" : "Kutilayotgan buyurtmalar"),
      can(OFFICE) ? orderForm(id, state, (order) => {
        state.openOrders = [...state.openOrders, order];
        state.notice = { kind: "success", text: `Buyurtma berildi: ${quantityText(order.quantity, m.unit_label)} — ${order.supplier.name}, ${formatDay(order.expected_date)} ga.` };
        redraw();
      }) : null,
      openOrdersList(id, state.openOrders, m.unit_label)),
    h("section", { class: "card" },
      h("h2", {}, "Tarix"),
      state.movements.length
        ? h("ul", { class: "mv-list" }, ...state.movements.map((e) => bookRow(e, m.unit_label, removeEntry)))
        : h("p", { class: "muted empty" }, "Hali yozuv yo'q. Birinchi bo'lib kelgan miqdorni yozing.")),
    h("section", { class: "card" }, h("h2", {}, "Material ma'lumotlari"), card,
      m.has_movements && state.editing ? h("p", { class: "muted small" }, "Yozuvlari bor materialning birligi o'zgarmaydi.") : null),
  );
}

export async function renderMaterialPage(view, [id, materialId]) {
  const hash = siteHash(id, `/materials/${materialId}`);
  mount(view, loading());
  try {
    const book = await api(`/api/sites/${id}/materials/${materialId}/movements/`);   // checks access first
    // the supplier list feeds only the order form, which is the office's (a foreman would get 403 for it)
    const [suppliers, open] = await Promise.all([can(OFFICE) ? api("/api/suppliers/?active=1") : [],
                                                 api(`/api/sites/${id}/orders/?status=ordered`)]);
    if (!stillOn(hash)) return;
    draw(view, id, { site: book.site, material: book.material, movements: book.movements, lowDays: book.low_stock_days,
                     today: book.today, lastKind: "receipt", editing: false, notice: null, suppliers,
                     openOrders: open.orders.filter((o) => o.material.id === book.material.id) });
  } catch (error) {
    // 404 also for another company's site: "not found" either way, nothing more is revealed
    if (stillOn(hash)) mount(view, ...siteError(error, () => renderMaterialPage(view, [id, materialId]), "Material topilmadi."));
  }
}
