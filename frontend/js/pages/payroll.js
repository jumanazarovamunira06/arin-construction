// Company: "Ish haqi" — one month of pay for all workers (#/payroll/YYYY-MM). The server computes every amount;
// while the month is open they follow the attendance, once it is closed they are stored and payments are written.
import { api } from "../api.js";
import { h, mount } from "../dom.js";
import { avatar } from "../session.js";
import { loading } from "../ui.js";
import { day, number } from "../format.js";
import { apiForm } from "./materials.js";

const MONTHS = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr",
                "Dekabr"];

function money(value) {
  return value === null ? "—" : `${Number(value).toLocaleString("ru-RU", { maximumFractionDigits: 2 })} so'm`;
}

function todayIso() {
  const d = new Date();
  const two = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

export function payrollHash(month) {
  return `#/payroll/${month}`;
}

function monthLabel(month) {
  const [year, m] = month.split("-");
  return `${MONTHS[Number(m) - 1]} ${year}`;
}

function shiftMonth(month, n) {
  const [year, m] = month.split("-").map(Number);
  const d = new Date(Date.UTC(year, m - 1 + n, 1));
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
}

/** "26" -> 26 so the server gets a whole number; anything else is sent as typed and the server explains. */
function wholeOrRaw(value) {
  const text = value.trim();
  return /^\d+$/.test(text) ? Number(text) : text;
}

function errorText(error) {
  return error.fields && Object.keys(error.fields).length ? Object.values(error.fields).flat().join(" ") : error.message;
}

function monthNav(month) {
  const picker = h("input", { id: "payroll-month", type: "month", value: month, "aria-label": "Oy" });
  picker.addEventListener("change", () => {
    if (/^\d{4}-\d{2}$/.test(picker.value)) location.hash = payrollHash(picker.value);
  });
  return h("div", { class: "payroll-nav" },
    h("a", { class: "btn btn-ghost btn-small", href: payrollHash(shiftMonth(month, -1)), "aria-label": "Oldingi oy" }, "‹"),
    picker,
    h("a", { class: "btn btn-ghost btn-small", href: payrollHash(shiftMonth(month, 1)), "aria-label": "Keyingi oy" }, "›"));
}

function settingsCard(state, reload) {
  const sheet = state.sheet;
  const inputs = {
    work_days: h("input", { id: "pay-work_days", type: "number", min: "1", max: "31", step: "1", inputmode: "numeric",
                            value: String(sheet.work_days) }),
    overtime_coefficient: h("input", { id: "pay-overtime_coefficient", type: "number", min: "1", max: "5", step: "0.05",
                                       inputmode: "decimal", value: String(sheet.overtime_coefficient) }),
  };
  const form = apiForm({
    className: "pay-settings", submitLabel: "Saqlash",
    fields: [["work_days", "Ish kunlari", inputs.work_days],
             ["overtime_coefficient", "Ortiqcha ish koeffitsienti", inputs.overtime_coefficient]],
    values: () => ({ work_days: wholeOrRaw(inputs.work_days.value),
                     overtime_coefficient: inputs.overtime_coefficient.value.trim() }),
    async onSubmit(data) {
      await api(`/api/payroll/${sheet.month}/`, { method: "PUT", json: data });
      reload({ kind: "success", text: "Sozlamalar saqlandi, summalar qayta hisoblandi." });
    },
  });
  return h("section", { class: "card" },
    h("h2", {}, "Oy sozlamalari"),
    sheet.saved ? null : h("p", { class: "notice notice-warn", role: "status" },
      `Hali saqlanmagan. Taklif: ${sheet.suggested_work_days} ish kuni (dushanba–shanba). Oyni yopishdan oldin saqlang.`),
    form,
    h("p", { class: "muted small" },
      "Asosiy = oylik × kelgan kunlar ÷ ish kunlari. Ortiqcha ish = kuniga 8 soatdan oshgan soatlar × soat narxi × koeffitsient."));
}

function paymentsPanel(state, row, reload) {
  const panel = h("div", { class: "pay-payments" }, h("p", { class: "muted small" }, "Yuklanmoqda…"));
  api(`/api/payroll/lines/${row.line}/payments/`).then((data) => {
    if (!panel.isConnected) return;
    const history = data.payments.length
      ? h("ul", { class: "pay-history" },
          ...data.payments.map((p) => h("li", {}, h("span", {}, day(p.paid_on)), h("strong", {}, money(p.amount_uzs)))))
      : h("p", { class: "muted small" }, "Hali to'lov yo'q.");
    const id = `pay-${row.line}`;
    const inputs = {
      amount_uzs: h("input", { id: `${id}-amount_uzs`, type: "number", min: "0.01", step: "0.01", inputmode: "decimal",
                               value: String(data.line.balance_uzs) }),
      paid_on: h("input", { id: `${id}-paid_on`, type: "date", value: todayIso(), max: todayIso() }),
    };
    const form = data.line.balance_uzs > 0 ? apiForm({
      className: "pay-form", submitLabel: "To'lovni yozish",
      fields: [["amount_uzs", "Summa, so'm", inputs.amount_uzs], ["paid_on", "Sana", inputs.paid_on]],
      values: () => ({ amount_uzs: inputs.amount_uzs.value.trim(), paid_on: inputs.paid_on.value }),
      async onSubmit(values) {
        const saved = await api(`/api/payroll/lines/${row.line}/payments/`, { method: "POST", json: values });
        state.open = row.line;
        reload({ kind: "success",
                 text: `To'lov yozildi: ${row.worker.full_name} — ${money(Number(values.amount_uzs))}. Qoldiq: ${money(saved.line.balance_uzs)}.` });
      },
    }) : h("p", { class: "notice notice-success" }, "To'liq to'langan.");
    mount(panel, h("h3", {}, "To'lovlar"), history, form);
  }).catch((error) => {
    if (panel.isConnected) mount(panel, h("p", { class: "notice notice-error", role: "alert" }, error.message));
  });
  return panel;
}

function workerRow(state, row, reload) {
  const closed = state.sheet.closed;
  const open = closed && state.open === row.line;
  const detail = row.salary_missing
    ? h("span", { class: "badge badge-rejected" }, "Oylik kiritilmagan")
    : h("span", { class: "muted small" },
        `${row.present_days} kun · ortiqcha ${number(row.overtime_hours)} soat · oylik ${money(row.monthly_uzs)}`);
  const toggle = closed ? h("button", {
    class: "btn btn-ghost btn-small", type: "button", "aria-expanded": String(open),
    onclick: () => { state.open = open ? null : row.line; reload(); },
  }, row.balance_uzs > 0 ? "To'lov" : "Tarix") : null;
  return h("li", { class: `pay-row${row.salary_missing ? " pay-missing" : ""}`, "data-worker": String(row.worker.id) },
    h("div", { class: "pay-who" },
      avatar(row.worker.full_name),
      h("div", { class: "pay-info" },
        h("strong", {}, row.worker.full_name, row.worker.is_active ? "" : " (arxiv)"),
        detail)),
    h("div", { class: "pay-figures" },
      h("strong", { class: "pay-total" }, money(row.total_uzs)),
      row.salary_missing ? null : h("span", { class: "muted small" },
        `asosiy ${money(row.base_uzs)} + ortiqcha ${money(row.overtime_uzs)}`),
      closed ? h("span", { class: `pay-balance${row.balance_uzs > 0 ? " pay-due" : ""}` },
        row.balance_uzs > 0 ? `Qoldiq: ${money(row.balance_uzs)}` : "To'langan") : null),
    toggle,
    open ? paymentsPanel(state, row, reload) : null);
}

function rowsCard(state, reload) {
  const sheet = state.sheet;
  const reasons = [];
  if (!sheet.month_ended) reasons.push("Oy tugagach yopiladi.");
  if (!sheet.saved) reasons.push("Avval oy sozlamalarini saqlang.");

  async function closeMonth() {
    if (!confirm(`${monthLabel(sheet.month)} yopilsinmi? Shundan keyin bu oyning davomati, oyligi va sozlamalarini ` +
                 "o'zgartirib bo'lmaydi. Summalar saqlanadi va to'lov yozish mumkin bo'ladi.")) return;
    try {
      await api(`/api/payroll/${sheet.month}/close/`, { method: "POST" });
      reload({ kind: "success", text: `${monthLabel(sheet.month)} yopildi. Endi to'lovlarni yozishingiz mumkin.` });
    } catch (error) {
      reload({ kind: "error", text: errorText(error) });
    }
  }

  const totals = sheet.totals;
  return h("section", { class: "card" },
    h("div", { class: "card-head" },
      h("h2", {}, "Ishchilar"),
      sheet.closed ? h("span", { class: "badge badge-approved" }, "Yopilgan") : h("span", { class: "badge badge-pending" }, "Ochiq")),
    sheet.rows.length
      ? h("ul", { class: "pay-list" }, ...sheet.rows.map((row) => workerRow(state, row, reload)))
      : h("p", { class: "muted empty" }, "Bu oyda davomati yoki oyligi bor ishchi yo'q."),
    h("dl", { class: "pay-totals" },
      h("dt", {}, "Jami hisoblangan"), h("dd", {}, money(totals.total_uzs)),
      sheet.closed ? [h("dt", {}, "To'langan"), h("dd", {}, money(totals.paid_uzs)),
                      h("dt", {}, "Qoldiq"), h("dd", {}, money(totals.balance_uzs))] : null),
    sheet.closed
      ? h("p", { class: "muted small" }, `Yopilgan: ${day(sheet.closed_at)}. Summalar endi o'zgarmaydi.`)
      : h("div", { class: "actions actions-left pay-close-row" },
          h("button", { class: "btn pay-close", type: "button", disabled: reasons.length > 0, onclick: closeMonth },
            "Oyni yopish"),
          reasons.length ? h("span", { class: "muted small" }, reasons.join(" ")) : null),
    sheet.closed ? null : h("p", { class: "muted small" },
      "Ochiq oyda summalar davomatga qarab o'zgarib turadi. Yopilganda saqlanadi va to'lov yozish mumkin bo'ladi."));
}

function salaryCard(state, reload) {
  const workers = state.workers;
  const inputs = {
    worker: h("select", { id: "sal-worker" }, h("option", { value: "" }, "Tanlang"),
      ...workers.map((w) => h("option", { value: String(w.id) }, w.full_name))),
    month: h("input", { id: "sal-month", type: "month", value: state.sheet.month }),
    monthly_uzs: h("input", { id: "sal-monthly_uzs", type: "number", min: "0.01", step: "0.01", inputmode: "decimal",
                              placeholder: "Masalan: 6000000" }),
  };
  const history = h("p", { class: "muted small", "aria-live": "polite" });
  inputs.worker.addEventListener("change", async () => {
    history.textContent = "";
    if (!inputs.worker.value) return;
    try {
      const data = await api(`/api/workers/${inputs.worker.value}/salary/`);
      history.textContent = data.salaries.length
        ? "Tarix: " + data.salaries.map((s) => `${monthLabel(s.month)} dan ${money(s.monthly_uzs)}`).join("; ")
        : "Oylik hali kiritilmagan.";
    } catch (error) {
      history.textContent = error.message;
    }
  });
  const form = apiForm({
    className: "sal-form", submitLabel: "Saqlash",
    fields: [["worker", "Ishchi", inputs.worker], ["month", "Qaysi oydan", inputs.month],
             ["monthly_uzs", "Oylik, so'm", inputs.monthly_uzs]],
    values: () => ({ worker: inputs.worker.value, month: inputs.month.value, monthly_uzs: inputs.monthly_uzs.value.trim() }),
    async onSubmit({ worker, month, monthly_uzs }) {
      if (!worker) {
        const error = new Error("Ishchini tanlang.");
        error.fields = { worker: ["Ishchini tanlang."] };
        throw error;
      }
      const data = await api(`/api/workers/${worker}/salary/`, { method: "PUT", json: { month, monthly_uzs } });
      reload({ kind: "success", text: `Oylik saqlandi: ${data.worker.full_name} — ${monthLabel(month)} dan ${money(Number(monthly_uzs))}.` });
    },
  });
  return h("section", { class: "card" },
    h("h2", {}, "Oylik belgilash"),
    workers.length ? [form, history] : h("p", { class: "muted" }, "Faol ishchi yo'q. Avval ishchi qo'shing."),
    h("p", { class: "muted small" }, "Oylik tanlangan oyning 1-kunidan kuchga kiradi va keyingi oylarga ham o'tadi. " +
      "Yopilgan oyga yoki undan oldingi oyga oylik yozib bo'lmaydi."));
}

function draw(view, state) {
  const hash = payrollHash(state.sheet.month);
  async function reload(notice) {
    if (location.hash !== hash) return;
    if (notice) {
      state.notice = notice;
      try {
        state.sheet = await api(`/api/payroll/${state.sheet.month}/`);
      } catch (error) {
        state.notice = { kind: "error", text: error.message };
      }
      if (location.hash !== hash) return;
    }
    draw(view, state);
  }
  mount(view,
    h("section", { class: "page-head" },
      h("div", {}, h("h1", {}, "Ish haqi"), h("p", { class: "muted" }, monthLabel(state.sheet.month))),
      monthNav(state.sheet.month)),
    state.notice ? h("p", { class: `notice notice-${state.notice.kind}`, role: state.notice.kind === "error" ? "alert" : "status" },
      state.notice.text) : null,
    state.sheet.closed ? null : settingsCard(state, reload),
    rowsCard(state, reload),
    salaryCard(state, reload),
  );
}

export async function renderPayrollPage(view, [month]) {
  if (!month) {
    location.replace(payrollHash(todayIso().slice(0, 7)));
    return;
  }
  const hash = payrollHash(month);
  mount(view, loading());
  try {
    const [sheet, workers] = await Promise.all([api(`/api/payroll/${month}/`), api("/api/workers/?active=1")]);
    if (location.hash !== hash) return;
    draw(view, { sheet, workers, notice: null, open: null });
  } catch (error) {
    if (location.hash !== hash) return;
    mount(view, h("section", { class: "card" },
      h("p", { class: "notice notice-error", role: "alert" }, errorText(error)),
      error.status === 400 ? h("a", { class: "btn", href: payrollHash(todayIso().slice(0, 7)) }, "Joriy oyga o'tish")
        : h("button", { class: "btn", type: "button", onclick: () => renderPayrollPage(view, [month]) }, "Qayta urinish")));
  }
}
