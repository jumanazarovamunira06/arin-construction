// Company: the top of the "Qavatlar" page — today's tips and the delay cost, with the site's cost rates form.
// Everything is computed by the server (/api/sites/{id}/overview/); this file only lays it out.
// A part the server could not compute (no rate, no attendance yet) is shown as unknown, never as $0.
import { api } from "../api.js";
import { h } from "../dom.js";
import { number } from "../format.js";
import { icon } from "../icons.js";
import { apiForm } from "./materials.js";
import { siteHash } from "./site-nav.js";

const PARTS = [
  ["labor", "Ishchi kuchi"],
  ["machinery", "Texnika ijarasi"],
  ["penalty", "Shartnoma jarimasi"],
];
const RATE_FIELDS = [
  ["labor_usd_hour", "Ishchi soati, $", "Masalan: 4.5"],
  ["machinery_usd_day", "Texnika ijarasi, $ / kun", "kran, mikser… jami"],
  ["penalty_usd_day", "Jarima, $ / kechikkan kun", "shartnomadan"],
];
const LEVEL_LABELS = { danger: "Muhim", warn: "Diqqat", info: "Eslatma", ok: "Yaxshi" };
const LEVEL_ICONS = { danger: "alert", warn: "alert", info: "bell", ok: "checkCircle" };

/** 324000 -> "$324 000", 500.5 -> "$500,50" (the same format as the server's tip texts). */
export function usd(value) {
  const cents = Math.round(value * 100) % 100 !== 0;
  return "$" + Number(value).toLocaleString("ru-RU", { minimumFractionDigits: cents ? 2 : 0, maximumFractionDigits: 2 })
    .replace(/ /g, " ");
}

function scrollToRates(view) {
  const form = view.querySelector("#rates");
  form?.scrollIntoView({ block: "start", behavior: "smooth" });
  form?.querySelector("input")?.focus({ preventScroll: true });
}

export function tipsSection(view, id, overview) {
  return h("section", { class: "card tips", "aria-label": "Tavsiyalar" },
    h("h2", { class: "section-title" }, icon("clock"), "Bugun nima qilish kerak"),
    h("ul", { class: "tip-list" }, ...overview.tips.map((t) => h("li", { class: `tip tip-${t.level}`, "data-code": t.code },
      h("span", { class: "tip-icon" }, icon(LEVEL_ICONS[t.level] ?? "info")),
      h("span", { class: "tip-body" },
        h("span", { class: "tip-level" }, LEVEL_LABELS[t.level]),
        h("span", { class: "tip-text" }, t.text)),
      t.link === "#rates"
        // "#rates" is a place on this page, not a route: a link would send the router to "not found"
        ? h("button", { class: "btn btn-ghost btn-small tip-go", type: "button", onclick: () => scrollToRates(view) }, "Kiritish")
        : t.link ? h("a", { class: "btn btn-ghost btn-small tip-go", href: siteHash(id, t.link) }, "Ochish") : null))),
    h("p", { class: "muted small" }, "Tavsiyalar ob'ekt ma'lumotlaridan belgilangan qoidalar bo'yicha chiqariladi."),
  );
}

function headline(cost) {
  if (cost.status === "no_forecast") {
    return h("p", { class: "muted cost-head" }, "Prognoz hali yo'q — kamida bitta qavat qabul qilinganda hisoblanadi.");
  }
  if (cost.status === "on_time") {
    return h("p", { class: "cost-head cost-ok" }, "Prognoz bo'yicha muddatga ulguriladi — kechikish zarari yo'q.");
  }
  return h("div", { class: "cost-head" },
    h("span", { class: "muted" }, `Prognoz bo'yicha ${cost.delay_days} kun kechikish:`),
    cost.total_usd === null
      ? h("strong", { class: "cost-total cost-unknown" }, "hisoblab bo'lmaydi — narxlarni kiriting")
      : h("strong", { class: "cost-total" }, (cost.missing.length ? "kamida " : "") + usd(cost.total_usd)));
}

function unknownReason(part, overview) {
  if (part === "labor" && overview.rates.labor_usd_hour !== null && overview.labor_hours_per_day === null) {
    return "davomat yo'q";
  }
  return "kiritilmagan";
}

function breakdown(overview) {
  const { cost } = overview;
  const late = cost.status === "late";
  const cell = (value, part) => (value === null
    ? h("td", { class: "num muted" }, unknownReason(part, overview))
    : h("td", { class: "num" }, usd(value)));
  const knownPerDay = PARTS.map(([p]) => cost.per_day[p]).filter((v) => v !== null);
  return h("div", { class: "table-wrap" },
    h("table", { class: "cost-table" },
      h("thead", {}, h("tr", {},
        h("th", { scope: "col" }, ""), h("th", { scope: "col", class: "num" }, "1 kunga"),
        late ? h("th", { scope: "col", class: "num" }, `${cost.delay_days} kunga`) : null)),
      h("tbody", {}, ...PARTS.map(([part, label]) => h("tr", { "data-part": part },
        h("th", { scope: "row" }, label), cell(cost.per_day[part], part), late ? cell(cost.parts[part], part) : null))),
      h("tfoot", {}, h("tr", {},
        h("th", { scope: "row" }, "Jami"),
        h("td", { class: "num" }, knownPerDay.length ? usd(knownPerDay.reduce((a, b) => a + b, 0)) : "—"),
        late ? h("td", { class: "num" }, cost.total_usd === null ? "—" : usd(cost.total_usd)) : null))));
}

function laborNote(overview) {
  const hours = overview.labor_hours_per_day;
  return hours === null
    ? "Ishchi kuchi davomatdan olinadi: hali to'liq kunlik davomat yo'q."
    : `Ishchi kuchi davomatdan: so'nggi kunlarda kuniga o'rtacha ${number(hours)} soat (dam olish kunlari ham hisobga olingan).`;
}

export function costSection(id, overview, onSaved) {
  const inputs = Object.fromEntries(RATE_FIELDS.map(([name, , placeholder]) => [name, h("input", {
    id: `rate-${name}`, type: "number", min: "0", step: "0.01", inputmode: "decimal", placeholder,
    value: overview.rates[name] ?? "" })]));
  const form = apiForm({
    className: "rates-form", submitLabel: "Saqlash",
    fields: RATE_FIELDS.map(([name, label]) => [name, label, inputs[name]]),
    values: () => Object.fromEntries(RATE_FIELDS.map(([name]) => [name, inputs[name].value])),
    async onSubmit(data) {
      onSaved(await api(`/api/sites/${id}/cost-rates/`, { method: "PUT", json: data }));
    },
  });
  form.id = "rates";
  return h("section", { class: "card cost" },
    h("h2", {}, "Kechikish narxi"),
    headline(overview.cost),
    breakdown(overview),
    h("p", { class: "muted small" }, laborNote(overview)),
    h("h3", { class: "rates-title" }, "Narxlar (shartnoma va xarajatlaringizdan)"),
    form,
    h("p", { class: "muted small" }, "Bo'sh qoldirilgan narx «kiritilmagan» deb ko'rsatiladi va hisobga kirmaydi."),
  );
}
