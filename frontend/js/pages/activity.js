// "Jurnal" (phase 22): who changed what and when, newest first (GET /api/activity/). Every role opens it; the server
// decides what each one sees (a foreman: only his sites). The filters live in the address (#/activity?site=4&kind=…),
// so a site's menu can link straight to its own journal and "Back" returns to the previous filter.
import { api } from "../api.js";
import { h, mount } from "../dom.js";
import { dateTime } from "../format.js";
import { avatar } from "../session.js";
import { emptyState, loading } from "../ui.js";

const FILTERS = ["site", "actor", "kind", "from", "to"];
const FIELD_LABELS = {
  name: "Nomi", unit: "O'lchov birligi", price_usd: "Narxi ($)", full_name: "F.I.Sh.", trade: "Kasbi",
  phone: "Telefon", note: "Izoh", role: "Rol", sites: "Ob'ektlar", work_days: "Ish kunlari",
  overtime_coefficient: "Ortiqcha ish koeffitsienti", labor_usd_hour: "Ishchi soati ($)",
  machinery_usd_day: "Texnika kuni ($)", penalty_usd_day: "Jarima kuni ($)",
};

function queryOf(values, keys) {
  const params = new URLSearchParams();
  for (const key of keys) if (values[key]) params.set(key, values[key]);
  const text = params.toString();
  return text ? `?${text}` : "";
}

export function activityHash(filters = {}) {
  return `#/activity${queryOf(filters, FILTERS)}`;
}

function readFilters(query = "") {
  const params = new URLSearchParams(query);
  return Object.fromEntries(FILTERS.map((key) => [key, params.get(key) ?? ""]));
}

const shown = (value) => (value === null || value === undefined || value === "" ? "—" : String(value));

/** "Nima o'zgardi": an edit keeps {field: [old, new]}, an attendance sheet a list of {worker, before, after}. */
function changeLines(changes) {
  const rows = Array.isArray(changes)
    ? changes.map((c) => [c.worker, c.before, c.after])
    : Object.entries(changes).map(([field, [before, after]]) => [FIELD_LABELS[field] ?? field, before, after]);
  if (!rows.length) return null;
  return h("details", { class: "activity-more" },
    h("summary", {}, "Nima o'zgardi"),
    h("ul", { class: "change-lines" }, rows.map(([label, before, after]) =>
      h("li", {}, h("b", {}, label), `: ${shown(before)} → ${shown(after)}`))));
}

function entryItem(entry) {
  return h("li", { class: "activity-item" },
    avatar(entry.actor.name, true),
    h("div", { class: "activity-body" },
      h("p", { class: "activity-summary" }, entry.summary),
      h("p", { class: "activity-meta muted small" },
        h("span", {}, h("b", {}, entry.actor.name), ` · ${entry.actor.role_label}`),
        entry.site ? h("span", {}, entry.site.name) : h("span", {}, "Kompaniya"),
        h("time", { datetime: entry.created_at }, dateTime(entry.created_at))),
      entry.details?.changes ? changeLines(entry.details.changes) : null,
    ),
  );
}

function select(name, label, options, value) {
  const known = options.some((o) => String(o.id) === value);
  return h("label", { class: "field" }, h("span", {}, label),
    h("select", { name },
      h("option", { value: "" }, "Hammasi"),
      // a filter from a link whose choice is gone from the list still shows, so the user sees why the list is short
      value && !known ? h("option", { value, selected: true }, `#${value}`) : null,
      options.map((o) => h("option", { value: String(o.id), selected: String(o.id) === value }, o.name))));
}

function filterForm(filters, choices) {
  const dateInput = (name, label) => h("label", { class: "field" }, h("span", {}, label),
    h("input", { type: "date", name, value: filters[name] }));
  const form = h("form", { class: "activity-filters", role: "search" },
    select("site", "Ob'ekt", choices.sites, filters.site),
    select("actor", "Kim", choices.actors, filters.actor),
    select("kind", "Bo'lim", choices.kinds, filters.kind),
    dateInput("from", "Sanadan"),
    dateInput("to", "Sanagacha"),
    FILTERS.some((key) => filters[key])
      ? h("a", { class: "btn btn-ghost btn-small activity-reset", href: activityHash() }, "Filtrni tozalash") : null,
  );
  form.addEventListener("change", () => {
    const next = Object.fromEntries(FILTERS.map((key) => [key, form.elements[key].value]));
    location.hash = activityHash(next);   // the router draws the page again with the new filter
  });
  form.addEventListener("submit", (event) => event.preventDefault());
  return form;
}

function errorText(error) {
  return error.fields && Object.keys(error.fields).length ? Object.values(error.fields).flat().join(" ") : error.message;
}

export async function renderActivityPage(view, [query]) {
  const hash = location.hash;
  const filters = readFilters(query);
  const url = (page) => `/api/activity/${queryOf({ ...filters, page }, [...FILTERS, "page"])}`;
  const head = h("section", { class: "page-head" },
    h("div", {}, h("h1", {}, "Jurnal"), h("p", { class: "muted" }, "Kim, qachon, nimani o'zgartirgan")),
    h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => renderActivityPage(view, [query]) },
      "Yangilash"));
  mount(view, head, loading("list"));

  let data;
  try {
    data = await api(url(null));
  } catch (error) {
    if (location.hash !== hash) return;
    mount(view, head, h("section", { class: "card" },
      h("p", { class: "notice notice-error", role: "alert" }, errorText(error)),
      error.status === 400 ? h("a", { class: "btn", href: activityHash() }, "Filtrni tozalash")
        : h("button", { class: "btn", type: "button", onclick: () => renderActivityPage(view, [query]) }, "Qayta urinish")));
    return;
  }
  if (location.hash !== hash) return;   // the user moved on while this was loading

  const list = h("ol", { class: "activity-list" }, data.entries.map(entryItem));
  const more = h("div", { class: "activity-more-row" });
  const showMore = (next) => {
    if (!next) return mount(more);
    const button = h("button", { class: "btn btn-ghost", type: "button" }, "Yana yuklash");
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        const page = await api(url(next));
        if (location.hash !== hash) return;
        list.append(...page.entries.map(entryItem));
        showMore(page.next_page);
      } catch (error) {
        button.disabled = false;
        mount(more, button, h("p", { class: "notice notice-error", role: "alert" }, errorText(error)));
      }
    });
    mount(more, button);
  };
  showMore(data.next_page);

  const filtered = FILTERS.some((key) => filters[key]);
  mount(view, head, h("section", { class: "card" },
    filterForm(filters, data.filters),
    data.entries.length ? [list, more] : emptyState({
      iconName: "activity",
      text: filtered ? "Bu filtrga mos yozuv yo'q." : "Hali hech narsa o'zgartirilmagan. O'zgarishlar shu yerda ko'rinadi.",
    })));
}
