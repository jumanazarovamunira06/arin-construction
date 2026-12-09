// Company: "Davomat" tab, weekly view — hours per day (Mon-Sun) of everyone marked on this site that week.
// Overtime (more than day_limit a day, more than week_limit a week) is computed by the server and shown in yellow.
// The weekly total includes hours on the company's other sites: the 40-hour limit is about the person.
import { api } from "../api.js";
import { h, mount } from "../dom.js";
import { avatar } from "../session.js";
import { loading } from "../ui.js";
import { day as formatDay, number } from "../format.js";
import { attendanceSwitch } from "./attendance.js";
import { siteError, siteHash, siteHeader, stillOn } from "./site-nav.js";

const WEEKDAYS = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"];
let latestRequest = 0;

function addDays(iso, n) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

function hoursText(value) {
  return value === undefined ? "—" : number(value);
}

function weekTable(data) {
  const dates = WEEKDAYS.map((_, i) => addDays(data.week_start, i));
  return h("div", { class: "table-wrap" },
    h("table", { class: "week-table" },
      h("thead", {}, h("tr", {},
        h("th", { scope: "col" }, "Ishchi"),
        ...dates.map((d, i) => h("th", { scope: "col", class: "num" }, WEEKDAYS[i], h("br"), h("span", { class: "muted" }, formatDay(d).slice(0, 5)))),
        h("th", { scope: "col", class: "num" }, "Boshqa", h("br"), h("span", { class: "muted" }, "ob'ektlar")),
        h("th", { scope: "col", class: "num" }, "Jami"))),
      h("tbody", {}, ...data.workers.map((w) => h("tr", { "data-worker": String(w.worker) },
        h("th", { scope: "row" }, h("span", { class: "att-who" }, avatar(w.full_name, true), w.full_name)),
        // yellow only where this site has the hours; a long day elsewhere shows in "Boshqa" and "Jami"
        ...dates.map((d) => h("td", {
          class: `num${d in w.days ? " cell-present" : ""}${d in w.days && w.overtime_days.includes(d) ? " over" : ""}` },
        hoursText(w.days[d]))),
        h("td", { class: "num muted" }, w.other_sites_hours ? number(w.other_sites_hours) : "—"),
        h("td", { class: `num total${w.over_week_limit ? " over" : ""}` }, number(w.total_hours))))),
    ));
}

function draw(view, id, data, currentWeek) {
  const overtime = data.workers.filter((w) => w.over_week_limit || w.overtime_days.length);
  const go = (weekStart) => load(view, id, weekStart, currentWeek);
  mount(view,
    ...siteHeader(id, data.site.name, "/attendance", "Haftalik hisobot"),
    h("section", { class: "card" },
      h("div", { class: "att-toolbar" },
        h("div", { class: "att-day" },
          h("button", { class: "btn btn-ghost btn-small", type: "button", "aria-label": "Oldingi hafta",
                        onclick: () => go(addDays(data.week_start, -7)) }, "◀"),
          h("strong", { class: "week-range" }, `${formatDay(data.week_start)} — ${formatDay(data.week_end)}`),
          h("button", { class: "btn btn-ghost btn-small", type: "button", "aria-label": "Keyingi hafta",
                        disabled: data.week_start >= currentWeek, onclick: () => go(addDays(data.week_start, 7)) }, "▶"),
          data.week_start === currentWeek ? h("span", { class: "muted small" }, "shu hafta") : null),
        attendanceSwitch(id, "week")),
      data.workers.length
        ? [
          h("p", { class: `notice ${overtime.length ? "notice-warn" : "notice-success"} week-note`, role: "status" },
            overtime.length
              ? `Ortiqcha ish: ${overtime.length} kishi. Sariq — kuniga ${number(data.day_limit)} soatdan yoki haftasiga ${number(data.week_limit)} soatdan ko'p.`
              : `Ortiqcha ish yo'q: hech kim kuniga ${number(data.day_limit)} soatdan va haftasiga ${number(data.week_limit)} soatdan oshmagan.`),
          weekTable(data),
          h("p", { class: "muted small" }, "«Jami» — ishchining shu haftadagi barcha ob'ektlardagi soatlari."),
        ]
        : h("p", { class: "muted empty" }, "Bu haftada bu ob'ektda davomat yozilmagan."),
    ),
  );
}

async function load(view, id, date, currentWeek) {
  const hash = siteHash(id, "/attendance/week");
  const request = ++latestRequest;
  try {
    const data = await api(`/api/sites/${id}/attendance/week/` + (date ? `?date=${date}` : ""));
    if (!stillOn(hash) || request !== latestRequest) return;
    draw(view, id, data, currentWeek ?? data.week_start);
  } catch (error) {
    if (stillOn(hash) && request === latestRequest) {
      mount(view, ...siteError(error, () => renderAttendanceWeekPage(view, [id])));
    }
  }
}

export async function renderAttendanceWeekPage(view, [id]) {
  mount(view, loading());
  await load(view, id, null, null);   // no date: the week of the server's today
}
