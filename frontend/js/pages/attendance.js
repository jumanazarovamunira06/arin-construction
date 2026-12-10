// Company: "Davomat" tab — the daily attendance sheet of one site.
// The server holds every rule (who may be marked, hours, one site per day); this page only collects the
// sheet and shows the server's answer. Saving sends the whole sheet: an unmarked worker has no mark that day.
import { api } from "../api.js";
import { h, mount } from "../dom.js";
import { SITE_STAFF, avatar, can } from "../session.js";
import { loading } from "../ui.js";
import { day as formatDay } from "../format.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

const STATUSES = [["present", "Keldi"], ["absent", "Kelmadi"], ["sick", "Kasal"], ["leave", "Ta'tilda"]];
const DEFAULT_HOURS = 8;
let latestRequest = 0;   // a slow answer for an earlier date must not replace the sheet of a later one

/** "Kunlik | Haftalik" switch shared by the daily sheet and the weekly view. */
export function attendanceSwitch(id, active) {
  const link = (value, path, label) => h("a", {
    class: "seg", href: siteHash(id, path), "aria-current": value === active ? "page" : null }, label);
  return h("nav", { class: "segmented", "aria-label": "Davomat ko'rinishi" },
    link("day", "/attendance", "Kunlik"), link("week", "/attendance/week", "Haftalik"));
}

function sheetUrl(id, date) {
  return `/api/sites/${id}/attendance/` + (date ? `?date=${date}` : "");
}

/** "2026-12-02" ± n days, computed in UTC so the local zone and DST cannot shift the date. */
function shiftDate(iso, n) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

function editableRows(sheet) {
  return sheet.rows.map((r) => ({ ...r, hours: r.status === "present" ? r.hours : null }));
}

function counts(rows) {
  const free = rows.filter((r) => !r.elsewhere);
  const parts = STATUSES.map(([value, label]) => `${label}: ${free.filter((r) => r.status === value).length}`);
  parts.push(`Belgilanmagan: ${free.filter((r) => !r.status).length}`);
  return parts.join(" · ");
}

function rowView(row, state, onChange) {
  const w = row.worker;
  const name = h("div", { class: "att-who" },
    avatar(w.full_name, true),
    h("div", { class: "att-name" },
      h("strong", {}, w.full_name),
      h("span", { class: "muted small" }, w.is_active ? w.trade_label : `${w.trade_label} · arxivda`)));
  if (row.elsewhere) {
    return h("li", { class: "att-row att-busy", "data-worker": String(w.id) }, name,
      h("span", { class: "muted small att-busy-text" }, `Band: ${row.elsewhere}`));
  }
  const error = state.errors[w.id];
  const select = h("select", { class: "att-status", "aria-label": `${w.full_name}: holat` },
    h("option", { value: "", selected: !row.status }, "— belgilanmagan —"),
    ...STATUSES.map(([value, label]) => h("option", { value, selected: row.status === value }, label)));
  select.dataset.status = row.status ?? "";
  const hours = h("input", { class: "att-hours", type: "number", min: "0.5", max: "24", step: "0.5", inputmode: "decimal",
                             "aria-label": `${w.full_name}: soat`, value: row.hours ?? "", disabled: row.status !== "present" });
  select.addEventListener("change", () => {
    row.status = select.value || null;
    select.dataset.status = row.status ?? "";   // colour of the choice (CSS): green / red / yellow / blue
    if (row.status === "present") {
      if (row.hours === null) row.hours = DEFAULT_HOURS;
      hours.disabled = false;
      hours.value = row.hours;
    } else {
      row.hours = null;
      hours.disabled = true;
      hours.value = "";
    }
    onChange(w.id);
  });
  hours.addEventListener("input", () => {
    row.hours = hours.value === "" ? null : Number(hours.value);
    onChange(w.id);
  });
  return h("li", { class: `att-row${error ? " has-error" : ""}`, "data-worker": String(w.id) },
    name,
    h("div", { class: "att-inputs" }, select, h("label", { class: "att-hours-label" }, hours, h("span", { class: "muted small" }, "soat"))),
    error ? h("p", { class: "field-error att-error", role: "alert" }, error.join(" ")) : null);
}

function draw(view, id, state) {
  const hash = siteHash(id, "/attendance");
  const redraw = () => { if (stillOn(hash)) draw(view, id, state); };
  const summary = h("p", { class: "muted att-counts" }, counts(state.rows));
  const dirtyNote = h("span", { class: "att-dirty", hidden: !state.dirty }, "Saqlanmagan o'zgarishlar bor");
  const saveButton = h("button", { class: "btn", type: "button" }, "Saqlash");

  const changed = (workerId) => {
    state.dirty = true;
    dirtyNote.hidden = false;
    summary.textContent = counts(state.rows);
    if (state.errors[workerId]) {          // the user is fixing this row: its old error no longer applies
      delete state.errors[workerId];
      view.querySelector(`.att-row[data-worker="${workerId}"] .att-error`)?.remove();
      view.querySelector(`.att-row[data-worker="${workerId}"]`)?.classList.remove("has-error");
    }
  };

  async function goTo(date) {
    // nothing before the site started (the server refuses it too) and nothing in the future
    if (date > state.today || date < state.site.start_date || date === state.date) {
      dateInput.value = state.date;   // a typed day outside the range does not stay in the field
      return;
    }
    if (state.dirty && !confirm("Saqlanmagan o'zgarishlar yo'qoladi. Boshqa kunga o'tilsinmi?")) {
      dateInput.value = state.date;
      return;
    }
    await load(view, id, date, state.today);
  }

  async function save() {
    saveButton.disabled = true;
    const rows = state.rows.filter((r) => !r.elsewhere && r.status)
      .map((r) => ({ worker: r.worker.id, status: r.status, ...(r.status === "present" ? { hours: r.hours } : {}) }));
    try {
      const fresh = await api(sheetUrl(id, state.date), { method: "PUT", json: { rows } });
      if (!stillOn(hash)) return;
      Object.assign(state, { rows: editableRows(fresh), errors: {}, dirty: false,
                             notice: { kind: "success", text: `Saqlandi: ${formatDay(state.date)}` } });
    } catch (error) {
      if (!stillOn(hash)) return;
      state.errors = {};
      const general = [];
      for (const [key, messages] of Object.entries(error.fields ?? {})) {
        if (/^\d+$/.test(key)) state.errors[key] = messages;
        else general.push(...messages);
      }
      const rowCount = Object.keys(state.errors).length;
      const text = general.length ? general.join(" ")
        : rowCount ? `Saqlanmadi: ${rowCount} ta qatorda xato bor. Hech narsa yozilmadi — xatolarni tuzatib, qayta saqlang.`
        : error.message;
      state.notice = { kind: "error", text };
    }
    redraw();
    view.querySelector(".att-row.has-error select")?.focus();
  }
  saveButton.addEventListener("click", save);

  const dateInput = h("input", { type: "date", class: "att-date", value: state.date, min: state.site.start_date, max: state.today,
                                "aria-label": "Sana" });
  dateInput.addEventListener("change", () => { if (dateInput.value) goTo(dateInput.value); });

  const free = state.rows.filter((r) => !r.elsewhere);
  const allPresent = h("button", { class: "btn btn-ghost btn-small", type: "button", disabled: !free.length, onclick: () => {
    for (const r of free) {
      r.status = "present";
      r.hours = DEFAULT_HOURS;
      changed(r.worker.id);
    }
    redraw();
  } }, `Hammasi keldi — ${DEFAULT_HOURS} soat`);

  const readOnly = !can(SITE_STAFF);   // an accountant sees the sheet; the foreman or the owner fills it in (phase 18)
  mount(view,
    ...siteHeader(id, state.site.name, "/attendance", "Kunlik davomat"),
    state.notice ? h("p", { class: `notice notice-${state.notice.kind}`, role: state.notice.kind === "error" ? "alert" : "status" },
      state.notice.text) : null,
    h("section", { class: "card" },
      h("div", { class: "att-toolbar" },
        h("div", { class: "att-day" },
          h("button", { class: "btn btn-ghost btn-small", type: "button", "aria-label": "Oldingi kun",
                        disabled: state.date <= state.site.start_date, onclick: () => goTo(shiftDate(state.date, -1)) }, "◀"),
          dateInput,
          h("button", { class: "btn btn-ghost btn-small", type: "button", "aria-label": "Keyingi kun",
                        disabled: state.date >= state.today, onclick: () => goTo(shiftDate(state.date, 1)) }, "▶"),
          state.date === state.today ? h("span", { class: "muted small" }, "bugun") : null),
        h("div", { class: "att-tools" }, readOnly ? null : allPresent, attendanceSwitch(id, "day"))),
      summary,
      state.rows.length
        ? h("ul", { class: "att-list" }, ...state.rows.map((r) => rowView(r, state, changed)))
        : h("p", { class: "muted empty" }, "Faol ishchi yo'q. Avval ",
            h("a", { href: siteHash(id, "/workers") }, "«Ishchilar»"), " bo'limida ishchi qo'shing."),
      readOnly
        ? h("p", { class: "muted small att-readonly" }, "Davomatni prorab yoki kompaniya egasi kiritadi — siz faqat ko'rasiz.")
        : h("div", { class: "actions actions-left att-save" }, saveButton, dirtyNote),
    ),
  );
  if (readOnly) view.querySelectorAll(".att-list select, .att-list input").forEach((el) => { el.disabled = true; });
  // Leaving through any link (tabs, "Haftalik", back) would drop unsaved marks: ask first.
  for (const link of view.querySelectorAll('a[href^="#/"]')) {
    link.addEventListener("click", (event) => {
      if (state.dirty && !confirm("Saqlanmagan o'zgarishlar yo'qoladi. Sahifadan chiqilsinmi?")) event.preventDefault();
    });
  }
}

async function load(view, id, date, today) {
  const hash = siteHash(id, "/attendance");
  const request = ++latestRequest;
  try {
    const sheet = await api(sheetUrl(id, date));
    if (!stillOn(hash) || request !== latestRequest) return;
    draw(view, id, { site: sheet.site, date: sheet.date, today: today ?? sheet.date,
                     rows: editableRows(sheet), errors: {}, dirty: false, notice: null });
  } catch (error) {
    if (stillOn(hash) && request === latestRequest) {
      mount(view, ...siteError(error, () => renderAttendancePage(view, [id])));
    }
  }
}

export async function renderAttendancePage(view, [id]) {
  mount(view, loading());
  await load(view, id, null, null);   // no date: the server answers with its "today" (Tashkent), used as the limit
}
