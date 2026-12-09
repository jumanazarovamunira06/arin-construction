// Company: one approved site, "Qavatlar" tab — floors drawn as a building, and the actions allowed on each floor.
// Which buttons appear comes from the server ("actions" of each floor), never from rules copied here.
// Above the building: today's tips and the delay cost (site-overview.js), refreshed after every floor change.
import { api } from "../api.js";
import { elementsText, FLOOR_STATUSES } from "../choices.js";
import { h, mount } from "../dom.js";
import { dateTime, day, number } from "../format.js";
import { siteError, siteHash, siteHeader, stillOn as stillOnHash } from "./site-nav.js";
import { costSection, tipsSection } from "./site-overview.js";

const MIN_STOP_REASON = 5;     // management.models.MIN_STOP_REASON
const MAX_STOP_REASON = 1000;  // management.models.MAX_STOP_REASON

function stillOn(id) {
  return stillOnHash(siteHash(id));
}

function floorsUrl(id, number, action) {
  return `/api/sites/${id}/floors/` + (number ? `${number}/` : "") + (action ? `${action}/` : "");
}

/** Floor to show first: one that needs attention (stopped, active), else the next one to start, else the 1st. */
function defaultFloor(floors) {
  const pick = (test) => floors.find(test)?.number;
  return pick((f) => f.status === "stopped") ?? pick((f) => f.status === "active")
    ?? pick((f) => f.actions.includes("start")) ?? floors[0]?.number;
}

function summarySection(data) {
  const s = data.summary;
  return h("section", { class: "card site-summary" },
    h("div", { class: "summary-line" },
      h("strong", { class: "summary-percent" }, `${s.progress}%`),
      h("span", { class: "muted" }, `qurilgan · ${s.done} / ${s.total} qavat qabul qilingan`),
    ),
    h("progress", { class: "summary-bar", max: "100", value: String(s.progress), "aria-label": "Umumiy bajarilish" }),
    h("ul", { class: "legend" }, ...FLOOR_STATUSES.map(([status, label]) =>
      h("li", {}, h("span", { class: `swatch floor-${status}` }), `${label}: ${s[status]}`))),
  );
}

/** A coloured phrase: red when late / behind, green when early / ahead. */
function delayTag(days, late, early, onTime) {
  if (days > 0) return h("span", { class: "tag tag-late" }, late(days));
  if (days < 0) return h("span", { class: "tag tag-early" }, early(-days));
  return h("span", { class: "tag tag-early" }, onTime);
}

function deadlineText(days) {
  if (days > 0) return `${days} kun qoldi`;
  if (days === 0) return "bugun";
  return h("span", { class: "tag tag-late" }, `${-days} kun oldin o'tgan`);
}

function forecastRow(s) {
  if (s.status === "finished") {
    return [`Qurilish tugagan: ${day(s.forecast_finish)} `,
      delayTag(s.forecast_delay_days, (d) => `muddatdan ${d} kun kech`, (d) => `muddatdan ${d} kun oldin`, "aynan muddatda")];
  }
  if (s.status === "forecast") {
    return [`${day(s.forecast_finish)} `,
      delayTag(s.forecast_delay_days, (d) => `${d} kun kechikadi`, (d) => `${d} kun oldin tugaydi`, "aynan muddatda"),
      h("span", { class: "muted small schedule-pace" }, ` · tezlik: 1 qavatga ${number(s.days_per_floor)} kun`)];
  }
  if (s.status === "no_forecast") {
    return h("span", { class: "muted" }, "Ma'lumot yetarli emas: kamida bitta qavat qabul qilinishi kerak.");
  }
  return h("span", { class: "muted" }, "Ish hali boshlanmagan.");
}

function scheduleSection(s) {
  const rows = [
    ["Muddat", [`${day(s.deadline)} · `, deadlineText(s.days_to_deadline)]],
    ["Prognoz", forecastRow(s)],
  ];
  if (s.status !== "finished") {
    rows.push(["Reja va haqiqat", [
      `${number(s.planned_floors)} qavat bo'lishi kerak, ${number(s.built_floors)} qurilgan `,
      delayTag(s.lag_days, (d) => `${d} kun orqada`, (d) => `${d} kun oldinda`, "reja bo'yicha"),
    ]]);
  }
  return h("section", { class: "card schedule" },
    h("h2", {}, "Muddat va prognoz"),
    h("dl", { class: "facts" }, ...rows.flatMap(([label, value]) => [h("dt", {}, label), h("dd", {}, value)])),
  );
}

function deviationText(floor) {
  const d = floor.deviation_days;
  if (d === null || d === undefined) return "—";
  if (floor.status === "done") {
    return delayTag(d, (n) => `${n} kun kech qabul qilingan`, (n) => `${n} kun oldin qabul qilingan`, "o'z vaqtida");
  }
  return h("span", { class: "tag tag-late" }, `rejadagi muddatdan ${d} kun o'tdi`);
}

function building(data, selected, onSelect) {
  const top = [...data.floors].reverse();   // drawn like a building: the top floor first
  return h("section", { class: "card" },
    h("h2", {}, "Qavatlar"),
    h("ol", { class: "building", reversed: true },
      ...top.map((f) => h("li", {},
        h("button", { type: "button", class: `floor floor-${f.status}`, "data-number": String(f.number),
                      "aria-pressed": String(f.number === selected), onclick: () => onSelect(f.number) },
          h("span", { class: "floor-name" }, `${f.number}-qavat`),
          h("span", { class: "floor-state" }, f.status === "active" ? `${f.status_label} · ${f.progress}%` : f.status_label),
        )))),
  );
}

function floorPanel(id, floor, data, redraw) {
  const message = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  const buttons = [];
  const errorBoxes = [];   // every field error of the panel: a new action clears the old ones (e.g. the stop reason)
  const errorBox = () => {
    const box = h("span", { class: "field-error", hidden: true });
    errorBoxes.push(box);
    return box;
  };
  const button = (label, cls, onclick) => {
    const b = h("button", { class: `btn ${cls}`, type: "button", onclick: (event) => {
      errorBoxes.forEach((box) => { box.hidden = true; });
      message.hidden = true;
      onclick(event);
    } });
    b.textContent = label;
    buttons.push(b);
    return b;
  };

  async function send(path, options, fieldBox) {
    buttons.forEach((b) => { b.disabled = true; });
    message.hidden = true;
    try {
      const fresh = await api(path, options);
      if (stillOn(id)) redraw(fresh, floor.number);
    } catch (error) {
      if (!stillOn(id)) return;
      const fieldText = Object.values(error.fields ?? {})[0]?.join(" ");
      if (fieldText && fieldBox) {
        fieldBox.textContent = fieldText;
        fieldBox.hidden = false;
      } else {
        message.textContent = error.message;
        message.hidden = false;
      }
      buttons.forEach((b) => { b.disabled = false; });
      if (error.status === 409) {   // the state changed elsewhere: show the real one, keep the message
        try {
          const fresh = await api(floorsUrl(id));
          if (stillOn(id)) redraw(fresh, floor.number, error.message);
        } catch { /* the message above is enough */ }
      }
    }
  }

  const parts = [];
  const can = (action) => floor.actions.includes(action);

  if (can("start")) {
    parts.push(h("div", { class: "actions actions-left" },
      button("Boshlash", "", () => send(floorsUrl(id, floor.number, "start"), { method: "POST" }))));
  }
  if (can("progress")) {
    const error = errorBox();
    const output = h("output", { for: "floor-progress", class: "progress-value" }, `${floor.progress}%`);
    const range = h("input", { id: "floor-progress", type: "range", min: "0", max: "100", step: "1",
                               value: String(floor.progress), "aria-label": "Bajarilish foizi" });
    range.addEventListener("input", () => { output.textContent = `${range.value}%`; error.hidden = true; });
    parts.push(h("div", { class: "field" },
      h("label", { for: "floor-progress" }, "Bajarilish foizi"),
      h("div", { class: "input-row range-row" }, range, output,
        button("Saqlash", "btn-ghost btn-small", () => send(floorsUrl(id, floor.number), {
          method: "PATCH", json: { progress: Number(range.value) } }, error))),
      error));
  }
  if (can("accept")) {
    const error = errorBox();
    parts.push(h("div", { class: "actions actions-left" },
      button("Qabul qilish", "", () => {
        if (confirm(`${floor.number}-qavatni qabul qilasizmi? Qabul qilingan qavatni o'zgartirib bo'lmaydi.`)) {
          send(floorsUrl(id, floor.number, "accept"), { method: "POST" }, error);
        }
      })), error);
  } else if (floor.status === "active") {
    // the server accepts only at 100 %: the button is shown, but stays off (and outside `buttons`, so a failed
    // request elsewhere does not switch it on)
    const hint = h("p", { class: "muted small", id: "accept-hint" },
      "Qabul qilish uchun bajarilish 100% bo'lishi kerak: foizni 100 ga qo'yib, saqlang.");
    const off = h("button", { class: "btn", type: "button", disabled: true, "aria-describedby": "accept-hint" });
    off.textContent = "Qabul qilish";
    parts.push(h("div", { class: "actions actions-left accept-locked" }, off), hint);
  }
  if (can("stop")) {
    const error = errorBox();
    const reason = h("textarea", { id: "stop-reason", rows: "2", maxlength: String(MAX_STOP_REASON),
                                   placeholder: "Masalan: armatura sertifikati yo'q." });
    reason.addEventListener("input", () => { error.hidden = true; });
    parts.push(h("div", { class: "field stop-field" },
      h("label", { for: "stop-reason" }, "To'xtatish sababi"), reason, error,
      h("div", { class: "actions actions-left" }, button("To'xtatish", "btn-danger", () => {
        if (reason.value.trim().length < MIN_STOP_REASON) {
          error.textContent = `Sababni yozing (kamida ${MIN_STOP_REASON} belgi).`;
          error.hidden = false;
          reason.focus();
          return;
        }
        send(floorsUrl(id, floor.number, "stop"), { method: "POST", json: { reason: reason.value.trim() } }, error);
      }))));
  }
  if (can("resume")) {
    parts.push(h("div", { class: "actions actions-left" },
      button("Davom ettirish", "", () => send(floorsUrl(id, floor.number, "resume"), { method: "POST" }))));
  }
  if (!floor.actions.length) {
    const text = floor.status === "done" ? "Qavat qabul qilingan. Uni o'zgartirib bo'lmaydi."
      : `Bu qavatni boshlash uchun avval ${floor.number - 1}-qavat qabul qilinishi kerak.`;
    parts.push(h("p", { class: "muted" }, text));
  }

  return h("section", { class: "card floor-panel", "aria-live": "polite" },
    h("div", { class: "site-card-head" },
      h("h2", {}, `${floor.number}-qavat`),
      h("span", { class: `badge floor-badge floor-${floor.status}` }, floor.status_label),
    ),
    h("dl", { class: "facts" },
      h("dt", {}, "Bajarilgan"), h("dd", {}, `${floor.progress}%`),
      h("dt", {}, "Reja"), h("dd", {}, `${day(floor.plan_start)} — ${day(floor.plan_end)}`),
      h("dt", {}, "Rejadan farq"), h("dd", {}, deviationText(floor)),
      h("dt", {}, "Boshlangan"), h("dd", {}, dateTime(floor.started_at)),
      h("dt", {}, "Qabul qilingan"), h("dd", {}, dateTime(floor.accepted_at)),
      ...(floor.bim ? [h("dt", {}, "Modelda"),
        h("dd", { class: "floor-bim" }, floor.bim.name, h("br"), h("span", { class: "muted small" },
          elementsText(floor.bim.elements) || "element yo'q"))] : []),
    ),
    floor.status === "stopped" ? h("p", { class: "notice notice-error rejection-reason" }, floor.stop_reason) : null,
    message,
    ...parts,
  );
}

function overviewUrl(id) {
  return `/api/sites/${id}/overview/`;
}

function draw(view, id, data, selected, notice, overview) {
  const floor = data.floors.find((f) => f.number === selected) ?? data.floors[0];
  // a floor change can change the tips (a stop, an acceptance -> a new forecast): fetch them again
  const redraw = async (fresh, number, text) => {
    let next = overview;
    try { next = await api(overviewUrl(id)); } catch { /* keep the previous tips rather than break the page */ }
    if (stillOn(id)) draw(view, id, fresh, number, text, next);
  };
  const ratesSaved = (fresh) => { if (stillOn(id)) draw(view, id, data, floor.number, null, fresh); };
  mount(view,
    ...siteHeader(id, data.site.name, "", `${data.site.floors} qavatli ob'ekt`,
      h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => renderSitePage(view, [String(id)]) },
        "Yangilash")),
    notice ? h("p", { class: "notice notice-error", role: "alert" }, notice) : null,
    overview ? tipsSection(view, id, overview) : null,
    summarySection(data),
    data.schedule ? scheduleSection(data.schedule) : null,
    overview ? costSection(id, overview, ratesSaved) : null,
    h("div", { class: "site-grid" },
      building(data, floor.number, (n) => {
        draw(view, id, data, n, null, overview);
        view.querySelector(".floor-panel")?.scrollIntoView({ block: "nearest" });   // on phones it sits above
      }),
      floor ? floorPanel(id, floor, data, redraw) : null,
    ),
  );
}

export async function renderSitePage(view, [id]) {
  mount(view, h("p", { class: "muted" }, "Yuklanmoqda…"));
  try {
    const [data, overview] = await Promise.all([api(floorsUrl(id)), api(overviewUrl(id))]);
    if (stillOn(id)) draw(view, id, data, defaultFloor(data.floors), null, overview);
  } catch (error) {
    if (!stillOn(id)) return;
    mount(view, ...siteError(error, () => renderSitePage(view, [id])));
  }
}
