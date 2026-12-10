// Company: "Budjet" of one site (#/sites/{id}/budget) — spent vs budget in USD, by kind and month, the month's
// rate (1 $ = N so'm), and the book of other expenses. Every amount is computed by the server; a month without a
// rate, receipts without a price and the open month's payroll are shown apart, never silently counted as 0.
import { api } from "../api.js";
import { h, mount } from "../dom.js";
import { icon } from "../icons.js";
import { columnChart, emptyState, hbars, loading } from "../ui.js";
import { day } from "../format.js";
import { apiForm } from "./materials.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

const MONTHS = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr",
                "Dekabr"];
const KIND_LABELS = { materials: "Materiallar", payroll: "Ish haqi", equipment: "Texnika", subcontract: "Subpudrat",
                      transport: "Transport", other: "Boshqa" };

function amount(value, unit) {
  return `${Number(value).toLocaleString("ru-RU", { maximumFractionDigits: 2 })} ${unit}`;
}

const usd = (value) => (value === null ? "—" : amount(value, "$"));
const som = (value) => amount(value, "so'm");
const percent = (value) => `${Number(value).toLocaleString("ru-RU", { maximumFractionDigits: 1 })}%`;

function monthLabel(month) {
  const [year, m] = month.split("-");
  return `${MONTHS[Number(m) - 1]} ${year}`;
}

function errorText(error) {
  return error.fields && Object.keys(error.fields).length ? Object.values(error.fields).flat().join(" ") : error.message;
}

/** What needs attention, most serious first. */
function alerts(b) {
  const list = [];
  if (b.warnings.includes("over_budget")) {
    list.push(["error", `Budjet tugadi: ${percent(b.spent_percent)} sarflandi, ${usd(Math.abs(b.remaining_usd))} ortiqcha.`]);
  } else if (b.warnings.includes("budget_80")) {
    list.push(["warn", `Budjetning ${percent(b.spent_percent)} sarflandi — qolgani ${usd(b.remaining_usd)}.`]);
  }
  if (b.warnings.includes("ahead_of_progress")) {
    list.push(["warn", `Xarajat qurilishdan oldinda: sarflangan ${percent(b.spent_percent)}, qurilgan ${percent(b.built_percent)}.`]);
  }
  if (b.warnings.includes("over_with_orders")) {
    list.push(["warn", `Ochiq buyurtmalar (${usd(b.ordered_usd)}) kelsa, budjet ${usd(Math.abs(b.remaining_after_orders_usd))} ga oshadi.`]);
  }
  if (b.missing_rate_months.length) {
    list.push(["warn", `Kurs kiritilmagan: ${b.missing_rate_months.map(monthLabel).join(", ")} — `
      + "bu oylarning so'mdagi xarajatlari jamiga kirmadi. Quyidagi jadvalda kursni kiriting."]);
  }
  if (b.unpriced_receipts) {
    list.push(["warn", `Narxsiz kirim: ${b.unpriced_receipts} ta (${b.unpriced_materials.join(", ")}) — jamiga kirmadi.`]);
  }
  if (b.salary_missing) {
    list.push(["warn", `Ochiq oyda oyligi kiritilmagan ishchi: ${b.salary_missing} ta — taxminga kirmadi.`]);
  }
  return list;
}

/** A filled bar. The width is set through the style property: a style="" attribute is blocked by the page's CSP. */
function bar(label, value, extraClass) {
  const fill = h("span", { class: `bud-bar-fill ${extraClass}` });
  fill.style.width = `${Math.min(Math.max(Number(value), 0), 100)}%`;
  return h("div", { class: "bud-bar", role: "img", "aria-label": `${label} ${percent(value)}` }, fill);
}

function summary(b, id) {
  return h("section", { class: "card bud-summary" },
    h("div", { class: "bud-figures" },
      h("div", {}, h("span", { class: "muted small" }, "Budjet"), h("strong", { id: "bud-budget" }, usd(b.budget_usd))),
      h("div", {}, h("span", { class: "muted small" }, "Sarflangan"), h("strong", { id: "bud-spent" }, usd(b.spent_usd))),
      h("div", {}, h("span", { class: "muted small" }, b.remaining_usd < 0 ? "Ortiqcha" : "Qoldi"),
        h("strong", { id: "bud-remaining", class: b.remaining_usd < 0 ? "bud-over" : null }, usd(Math.abs(b.remaining_usd))))),
    h("div", { class: "bud-bars" },
      h("div", { class: "bud-bar-label" }, h("span", {}, "Sarflangan"), h("strong", { id: "bud-spent-percent" }, percent(b.spent_percent))),
      bar("Sarflangan", b.spent_percent, b.warnings.length ? "bud-bar-warn" : ""),
      h("div", { class: "bud-bar-label" }, h("span", {}, "Qurilgan"), h("strong", { id: "bud-built-percent" }, percent(b.built_percent))),
      bar("Qurilgan", b.built_percent, "bud-bar-built")),
    Number(b.estimate_usd) > 0
      ? h("p", { class: "muted small bud-estimate" },
        `Ochiq oy ish haqi (hisoblanmoqda): taxminan ${usd(b.estimate_usd)} — oy yopilgach jamiga qo'shiladi.`)
      : null,
    // open orders are not paid for yet: shown apart, never in "Sarflangan" (16.5)
    b.ordered_count > 0
      ? h("p", { class: "muted small bud-ordered", id: "bud-ordered" },
        `Kutilayotgan xarajat: ${b.ordered_count} ta ochiq buyurtma, ${usd(b.ordered_usd)} — kelganda sarflanganga qo'shiladi. `
        + `Buyurtmalardan keyin ${b.remaining_after_orders_usd < 0 ? "ortiqcha" : "qoladi"}: ${usd(Math.abs(b.remaining_after_orders_usd))}. `,
        h("a", { href: siteHash(id, "/orders") }, "Buyurtmalar →"))
      : null,
  );
}

/** Spending per kind: bars (largest first) for the eye, then the exact list. */
function byKind(b) {
  const items = Object.entries(KIND_LABELS)
    .map(([kind, label]) => ({ label, value: Number(b.by_kind[kind]) || 0, text: usd(b.by_kind[kind]) }))
    .filter((item) => item.value > 0)
    .sort((x, y) => y.value - x.value);
  return h("section", { class: "card" },
    h("h2", { class: "section-title" }, icon("pieChart"), "Turlar bo'yicha"),
    items.length ? hbars(items) : emptyState({ iconName: "chart", text: "Hali xarajat yo'q — diagramma xarajat yozilganda chiqadi." }),
    h("dl", { class: "bud-kinds" },
      ...Object.entries(KIND_LABELS).flatMap(([kind, label]) => [h("dt", {}, label),
        h("dd", { "data-kind": kind }, usd(b.by_kind[kind]))])));
}

/** Monthly totals in $ as columns (oldest first, the last 12). A month without a rate has no $ total: shown as 0
 *  with "kurs yo'q" in its tooltip, as the months list below explains. */
function monthChart(b) {
  const last = b.months.slice(-12);
  return h("section", { class: "card" },
    h("h2", { class: "section-title" }, icon("chart"), "Oylik xarajat"),
    last.some((m) => Number(m.total_usd) > 0)
      ? h("div", { class: "bud-chart" }, columnChart(last.map((m) => {
        const [year, month] = m.month.split("-");
        return { label: `${MONTHS[Number(month) - 1].slice(0, 3)} ${year.slice(2)}`, value: Number(m.total_usd) || 0,
                 text: m.total_usd === null ? "kurs yo'q" : usd(m.total_usd),
                 short: m.total_usd === null ? "?" : "" };
      }), { title: "Oylik xarajat, $" }))
      : emptyState({ iconName: "chart", text: "Hali $ da hisoblangan oylik xarajat yo'q." }),
    h("p", { class: "muted small" }, "Ustun ustiga olib borsangiz, oyning aniq summasi chiqadi."),
  );
}

function rateForm(id, m, reload) {
  const input = h("input", { id: `rate-${m.month}`, type: "number", min: "1", step: "0.01", inputmode: "decimal",
                             value: m.uzs_per_usd ?? "", placeholder: "masalan 12800" });
  return apiForm({
    className: "bud-rate", submitLabel: "Saqlash",
    fields: [["uzs_per_usd", "1 $ = so'm", input]],
    values: () => ({ uzs_per_usd: input.value.trim() }),
    async onSubmit(data) {
      await api(`/api/rates/${m.month}/`, { method: "PUT", json: data });
      reload({ kind: "success", text: `Kurs saqlandi: ${monthLabel(m.month)}.` });
    },
  });
}

function monthRow(id, m, reload) {
  const parts = Object.entries(m.kinds).map(([kind, value]) =>
    h("li", {}, h("span", { class: "muted" }, KIND_LABELS[kind]),
      h("span", { class: value === null ? "bud-unknown" : null }, value === null ? "kurs kerak" : usd(value))));
  if (m.payroll_open) {
    parts.push(h("li", { class: "bud-open" }, h("span", { class: "muted" }, "Ish haqi (hisoblanmoqda)"),
      h("span", {}, m.payroll_estimate_usd === null ? "kurs kerak" : `≈ ${usd(m.payroll_estimate_usd)}`)));
  }
  return h("li", { class: `bud-month${m.missing_rate ? " bud-month-missing" : ""}`, "data-month": m.month },
    h("div", { class: "bud-month-head" }, h("strong", {}, monthLabel(m.month)),
      h("strong", { class: "bud-month-total" }, usd(m.total_usd))),
    h("ul", { class: "bud-parts" }, ...parts),
    m.rate_locked
      ? h("p", { class: "muted small bud-rate-locked" },
        `Kurs: 1 $ = ${som(m.uzs_per_usd ?? 0)} — ish haqi yopilgan, kurs o'zgarmaydi.`)
      : rateForm(id, m, reload));
}

function months(id, b, reload) {
  return h("section", { class: "card" },
    h("h2", {}, "Oylar bo'yicha"),
    b.months.length
      ? h("ul", { class: "bud-months" }, ...b.months.map((m) => monthRow(id, m, reload)))
      : h("p", { class: "muted empty" }, "Hali xarajat yo'q: material kirimi, yopilgan ish haqi yoki boshqa xarajat yozilganda shu yerda chiqadi."));
}

function expenseForm(id, book, reload) {
  const inputs = {
    kind: h("select", { id: "exp-kind" }, h("option", { value: "" }, "Tanlang"),
      ...book.kinds.map((k) => h("option", { value: k.value }, k.label))),
    amount_uzs: h("input", { id: "exp-amount_uzs", type: "number", min: "0.01", step: "0.01", inputmode: "decimal",
                             autocomplete: "off", placeholder: "so'm" }),
    date: h("input", { id: "exp-date", type: "date", value: book.today, max: book.today }),
    note: h("input", { id: "exp-note", maxlength: "300", autocomplete: "off", placeholder: "ixtiyoriy: nima uchun, kimga" }),
  };
  return apiForm({
    className: "exp-form", submitLabel: "Yozish",
    fields: [["kind", "Turi", inputs.kind], ["amount_uzs", "Summa, so'm", inputs.amount_uzs], ["date", "Sana", inputs.date],
             ["note", "Izoh", inputs.note]],
    values: () => ({ kind: inputs.kind.value, amount_uzs: inputs.amount_uzs.value.trim(), date: inputs.date.value,
                     note: inputs.note.value.trim() }),
    async onSubmit(data) {
      await api(`/api/sites/${id}/expenses/`, { method: "POST", json: data });
      reload({ kind: "success", text: `Yozildi: ${som(Number(data.amount_uzs))}.` });
    },
  });
}

function expenses(id, book, reload, onDelete) {
  return h("section", { class: "card" },
    h("h2", {}, "Boshqa xarajatlar"),
    h("p", { class: "muted small" }, "Texnika, subpudrat, transport va boshqa to'lovlar — so'mda, o'sha oy kursi bilan hisoblanadi."),
    expenseForm(id, book, reload),
    book.expenses.length
      ? h("ul", { class: "exp-list" }, ...book.expenses.map((e) =>
        h("li", { class: "exp-row", "data-id": String(e.id) },
          h("span", { class: "exp-date" }, day(e.date)),
          h("span", { class: "exp-kind" }, e.kind_label),
          h("strong", { class: "exp-amount" }, som(e.amount_uzs)),
          h("span", { class: "muted small exp-note" }, e.note),
          h("button", { class: "btn btn-ghost btn-small", type: "button",
                        "aria-label": `O'chirish: ${day(e.date)} ${e.kind_label} ${som(e.amount_uzs)}`,
                        onclick: () => onDelete(e) }, "O'chirish"))))
      : h("p", { class: "muted empty" }, "Hali xarajat yozilmagan."),
    book.expenses.length ? h("p", { class: "exp-total" }, "Jami: ", h("strong", {}, som(book.total_uzs))) : null);
}

function draw(view, id, state, reload) {
  const b = state.budget;
  async function removeExpense(e) {
    if (!confirm(`${day(e.date)} — ${e.kind_label}, ${som(e.amount_uzs)}. Bu xarajat o'chirilsinmi?`)) return;
    try {
      await api(`/api/sites/${id}/expenses/${e.id}/`, { method: "DELETE" });
      reload({ kind: "success", text: "Xarajat o'chirildi." });
    } catch (error) {
      reload({ kind: "error", text: errorText(error) });
    }
  }
  mount(view,
    ...siteHeader(id, b.site.name, "/budget", "Budjet va xarajatlar (USD)"),
    state.notice ? h("p", { class: `notice notice-${state.notice.kind}`, role: state.notice.kind === "error" ? "alert" : "status" },
      state.notice.text) : null,
    ...alerts(b).map(([kind, text]) => h("p", { class: `notice notice-${kind} bud-alert` }, text)),
    summary(b, id),
    h("div", { class: "bud-split" }, byKind(b), monthChart(b)),
    months(id, b, reload),
    expenses(id, state.expenses, reload, removeExpense),
  );
}

export async function renderBudgetPage(view, [id], notice = null) {
  const hash = siteHash(id, "/budget");
  if (!notice) mount(view, loading());
  try {
    const [budget, book] = await Promise.all([api(`/api/sites/${id}/budget/`), api(`/api/sites/${id}/expenses/`)]);
    if (!stillOn(hash)) return;
    draw(view, id, { budget, expenses: book, notice }, (next) => renderBudgetPage(view, [id], next));
  } catch (error) {
    // 404 also for another company's site: "not found" either way, nothing more is revealed
    if (stillOn(hash)) mount(view, ...siteError(error, () => renderBudgetPage(view, [id])));
  }
}
