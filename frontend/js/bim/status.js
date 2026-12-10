// An element's status and inspection history in the inspector (Faza 20), and the same for a group of elements
// (a kind on one storey, from the model tree). Which status buttons appear is the server's answer ("actions"):
// the transition rules and who may decide live there only. Completed / rejected is always a person's decision.
import { api } from "../api.js";
import { BIM_ELEMENT_STATUSES } from "../choices.js";
import { h } from "../dom.js";
import { dateTime } from "../format.js";
import { download } from "../pages/admin-detail.js";

const LABEL = Object.fromEntries(BIM_ELEMENT_STATUSES);
const VERB = { in_progress: "Ishni boshlash", under_review: "Tekshiruvga yuborish", completed: "Qabul qilish",
               rejected: "Rad etish" };

export const statusBadge = (status) => h("span", { class: `badge bim-status bim-status-${status}` }, LABEL[status]);

const elementUrl = (siteId, globalId) => `/api/sites/${siteId}/bim/elements/${encodeURIComponent(globalId)}/`;

/** The first error the server gave, as one line. */
function firstError(error) {
  const fields = error.fields ?? {};
  return Object.values(fields).flat()[0] ?? error.message;
}

/**
 * The form under an element or a group: note, files (one element only) and one button per allowed status.
 * send(fields) posts them; the form shows the server's refusal itself.
 */
function changeForm(siteId, globalIds, actions, onChanged) {
  const single = globalIds.length === 1;
  const note = h("textarea", { class: "bim-note", rows: "2", maxlength: "2000", "aria-label": "Izoh",
                               placeholder: "Izoh (rad etish va qayta ochishda majburiy)" });
  const files = single ? h("input", { type: "file", multiple: true, accept: ".pdf,.jpg,.jpeg,.png",
                                      "aria-label": "Dalil fayllari (PDF, JPG, PNG; 5 tagacha, har biri 10 MB gacha)" }) : null;
  const error = h("p", { class: "notice notice-error bim-status-error", role: "alert", hidden: true });
  const buttons = [];
  const send = async (status, button) => {
    const data = new FormData();
    for (const id of globalIds) data.append("global_ids", id);
    data.append("status", status);
    data.append("note", note.value);
    for (const file of files?.files ?? []) data.append("files", file);
    error.hidden = true;
    for (const b of buttons) b.disabled = true;
    try {
      await api(`/api/sites/${siteId}/bim/inspections/`, { method: "POST", form: data });
      await onChanged();
    } catch (failure) {
      error.textContent = firstError(failure);
      error.hidden = false;
      for (const b of buttons) b.disabled = false;
      button.focus();
    }
  };
  for (const status of actions.statuses) {
    const verb = actions.current === "completed" && status === "in_progress" ? "Qayta ochish" : VERB[status];
    const button = h("button", { class: `btn btn-small ${status === "rejected" ? "btn-danger" : ""}`, type: "button",
                                 "data-status": status }, verb ?? LABEL[status]);
    button.addEventListener("click", () => send(status, button));
    buttons.push(button);
  }
  if (actions.note && single) {
    const button = h("button", { class: "btn btn-ghost btn-small", type: "button", "data-status": "" }, "Izoh qo'shish");
    button.addEventListener("click", () => send(actions.current, button));
    buttons.push(button);
  }
  if (!buttons.length) return null;
  return h("div", { class: "bim-status-form" }, note, files, h("div", { class: "bim-status-buttons" }, ...buttons), error);
}

function historyList(siteId, history) {
  if (!history.length) return h("p", { class: "muted small" }, "Hali yozuv yo'q.");
  const errorBox = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  return h("div", {}, h("ol", { class: "bim-history" }, ...[...history].reverse().map((entry) => h("li", {},
    h("div", { class: "bim-history-head" },
      entry.previous_status === entry.status ? h("span", {}, "Izoh")
        : h("span", {}, LABEL[entry.previous_status], " → ", statusBadge(entry.status))),
    h("div", { class: "muted small" }, `${dateTime(entry.created_at)} · ${entry.author.name} (${entry.author.role})`),
    entry.note ? h("p", { class: "bim-history-note" }, entry.note) : null,
    entry.evidence.length ? h("div", { class: "bim-evidence" }, ...entry.evidence.map((file) => {
      const button = h("button", { class: "btn btn-ghost btn-small", type: "button" }, file.name);
      button.addEventListener("click", () => download(`/api/sites/${siteId}/bim/evidence/${file.id}/`, button, errorBox));
      return button;
    })) : null))), errorBox);
}

/** "Holat va tekshiruvlar" for one element. onChanged() reloads the statuses after a saved change. */
export async function elementStatus(siteId, globalId, onChanged) {
  const title = h("h4", {}, "Holat va tekshiruvlar");
  if (!globalId) return h("section", { class: "bim-inspector-section" }, title, h("p", { class: "muted small" }, "Mavjud emas"));
  let detail;
  try {
    detail = await api(elementUrl(siteId, globalId));
  } catch (error) {
    const text = error.status === 404 ? "Bu element serverdagi ro'yxatda yo'q — modelni qayta yuklang."
      : "Holatni yuklab bo'lmadi.";
    return h("section", { class: "bim-inspector-section" }, title, h("p", { class: "muted small" }, text));
  }
  return h("section", { class: "bim-inspector-section bim-status-section", "data-status": detail.status },
    title,
    h("p", {}, statusBadge(detail.status), detail.in_model ? null : h("span", { class: "muted small" }, " · hozirgi modelda yo'q")),
    changeForm(siteId, [globalId], { ...detail.actions, current: detail.status }, onChanged),
    historyList(siteId, detail.history));
}

/**
 * A group's status (a kind on one storey): how many in each status, and — when they all stand in one status —
 * the buttons the server allows for its first element (the rules are the same for all of them).
 */
export async function groupStatus(siteId, label, rows, onChanged) {
  const counts = new Map();
  for (const row of rows) counts.set(row.status, (counts.get(row.status) ?? 0) + 1);
  const section = h("section", { class: "bim-inspector-section bim-group" },
    h("h3", {}, label),
    h("ul", { class: "bim-group-counts" }, ...BIM_ELEMENT_STATUSES.filter(([s]) => counts.has(s))
      .map(([s]) => h("li", {}, statusBadge(s), ` ${counts.get(s)} ta`))));
  if (counts.size !== 1) {
    section.append(h("p", { class: "muted small" }, "Elementlar har xil holatda: guruhga bitta amal qo'llanmaydi. "
      + "Elementlarni alohida tanlang."));
    return section;
  }
  try {
    const first = await api(elementUrl(siteId, rows[0].global_id));
    const form = changeForm(siteId, rows.map((r) => r.global_id), { statuses: first.actions.statuses, note: false, current: rows[0].status }, onChanged);
    section.append(form ?? h("p", { class: "muted small" }, "Bu holatdan siz uchun amal yo'q."));
  } catch {
    section.append(h("p", { class: "muted small" }, "Holatni yuklab bo'lmadi."));
  }
  return section;
}
