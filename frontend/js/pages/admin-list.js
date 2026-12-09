// Admin: list of applications with status/region filters, search and pagination (GET /api/admin/sites/).
import { api } from "../api.js";
import { REGIONS, SITE_TYPES, STATUS_LABELS, labelOf } from "../choices.js";
import { h, mount } from "../dom.js";
import { emptyState, loading } from "../ui.js";
import { statusBadge } from "./my-applications.js";

const PAGE_SIZE = 20;   // must match REST_FRAMEWORK["PAGE_SIZE"] in backend settings

// Kept at module level so the filters survive a visit to an application and the way back.
const state = { status: "pending", region: "", search: "", page: 1 };
let latestRequest = 0;  // a slower, older response must not overwrite a newer one

function query() {
  const params = new URLSearchParams();
  for (const key of ["status", "region", "search"]) if (state[key]) params.set(key, state[key]);
  if (state.page > 1) params.set("page", state.page);
  const text = params.toString();
  return "/api/admin/sites/" + (text ? `?${text}` : "");
}

function select(name, options, allLabel) {
  return h("select", { name, "aria-label": allLabel },
    h("option", { value: "" }, allLabel),
    ...options.map(([value, label]) => h("option", { value, selected: state[name] === value }, label)),
  );
}

function formatDate(iso) {
  return new Date(iso).toLocaleDateString("uz-UZ", { year: "numeric", month: "2-digit", day: "2-digit" });
}

function row(site) {
  const href = `#/admin/sites/${site.id}`;
  return h("tr", { class: "clickable", onclick: () => { location.hash = href; } },
    h("td", {}, h("a", { href }, site.name), h("div", { class: "muted small" }, labelOf(SITE_TYPES, site.site_type))),
    h("td", {}, site.company_name, h("div", { class: "muted small" }, "STIR ", site.company_tin)),
    h("td", {}, labelOf(REGIONS, site.region)),
    h("td", {}, statusBadge(site.status)),
    h("td", {}, formatDate(site.created_at)),
  );
}

function pager(data, reload) {
  const first = (state.page - 1) * PAGE_SIZE + 1;
  const last = first + data.results.length - 1;
  const go = (page) => { state.page = page; reload(); };
  return h("div", { class: "pager" },
    h("span", { class: "muted" }, `${first}–${last} / ${data.count}`),
    h("div", { class: "pager-buttons" },
      h("button", { class: "btn btn-ghost btn-small", type: "button", disabled: !data.previous,
                    onclick: () => go(state.page - 1) }, "← Oldingi"),
      h("button", { class: "btn btn-ghost btn-small", type: "button", disabled: !data.next,
                    onclick: () => go(state.page + 1) }, "Keyingi →"),
    ),
  );
}

async function loadInto(results) {
  const requestId = ++latestRequest;
  const reload = () => loadInto(results);
  mount(results, loading("list"));
  let data;
  try {
    data = await api(query());
  } catch (error) {
    if (requestId !== latestRequest) return;
    if (error.status === 404 && state.page > 1) {   // the page vanished (e.g. items were reviewed): start over
      state.page = 1;
      return reload();
    }
    mount(results,
      h("p", { class: "notice notice-error", role: "alert" }, error.message),
      h("button", { class: "btn", type: "button", onclick: reload }, "Qayta urinish"),
    );
    return;
  }
  if (requestId !== latestRequest) return;

  if (!data.results.length) {
    mount(results, emptyState({ iconName: "inbox", text: "Bu shartlarga mos ariza topilmadi." }));
    return;
  }
  mount(results,
    h("div", { class: "table-wrap" },
      h("table", {},
        h("thead", {}, h("tr", {},
          ...["Ob'ekt", "Kompaniya", "Hudud", "Holat", "Yuborilgan"].map((t) => h("th", {}, t)))),
        h("tbody", {}, ...data.results.map(row)),
      ),
    ),
    pager(data, reload),
  );
}

export function renderAdminList(view) {
  const results = h("div", { class: "admin-results" });
  const searchInput = h("input", { type: "search", name: "search", value: state.search, maxlength: "100",
                                   placeholder: "Nomi, STIR, ruxsatnoma yoki kadastr raqami",
                                   "aria-label": "Qidiruv" });
  const apply = () => { state.page = 1; loadInto(results); };

  const filters = h("form", { class: "filters", role: "search",
    onsubmit: (event) => { event.preventDefault(); state.search = searchInput.value.trim(); apply(); } },
    h("div", { class: "input-row filters-search" },
      searchInput,
      h("button", { class: "btn btn-small", type: "submit" }, "Qidirish"),
    ),
    select("status", Object.entries(STATUS_LABELS), "Barcha holatlar"),
    select("region", REGIONS, "Barcha hududlar"),
  );
  filters.addEventListener("change", (event) => {
    if (event.target.tagName !== "SELECT") return;
    state[event.target.name] = event.target.value;
    apply();
  });

  mount(view,
    h("section", { class: "page-head" },
      h("div", {}, h("h1", {}, "Arizalar"), h("p", { class: "muted" }, "Qurilish kompaniyalari yuborgan arizalar")),
      h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => loadInto(results) }, "Yangilash"),
    ),
    h("section", { class: "card" }, filters, results),
  );
  loadInto(results);
}
