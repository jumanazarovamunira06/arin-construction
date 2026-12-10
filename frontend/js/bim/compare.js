// Faza 21: what changed between two versions of the model (GET /api/sites/{id}/bim/compare/) — shared by the
// "Versiyalar" card and the 3D view's "O'zgarishlar" colours. The server decides what changed and what needs
// attention (accepted or reviewed work whose shape, type or floor changed); nothing here changes a status.
import { api } from "../api.js";
import { h } from "../dom.js";
import { kindLabel } from "./ifc-data.js";
import { statusBadge } from "./status.js";

const WHAT = { shape: "shakli yoki joyi", type: "turi", floor: "qavati", name: "nomi" };
const PARTS = [["changed", "O'zgargan"], ["added", "Qo'shilgan"], ["removed", "Olib tashlangan"]];

/** Legend of the 3D colours: [palette key suffix, text]. */
export const CHANGE_LEGEND = [["added", "Yangi qo'shilgan"], ["changed", "O'zgargan"],
  ["attention", "Tekshirilgan / qabul qilingan ish o'zgargan"], ["same", "O'zgarmagan"]];

export const compareVersions = (siteId, from, to = null) =>
  api(`/api/sites/${siteId}/bim/compare/?from=${from}${to ? `&to=${to}` : ""}`);

/** GlobalId -> "added" | "changed" | "attention"; an element not listed is unchanged. */
export function changeKinds(result) {
  const kinds = new Map(result.added.map((row) => [row.global_id, "added"]));
  for (const row of result.changed) kinds.set(row.global_id, row.attention ? "attention" : "changed");
  return kinds;
}

export const summaryText = (r) => `${r.from}-versiya → ${r.to}-versiya: ${r.added.length} ta qo'shilgan, `
  + `${r.changed.length} ta o'zgargan, ${r.removed.length} ta olib tashlangan, ${r.unchanged} ta o'zgarmagan.`;

function changeRow(row, part, onPick) {
  const detail = part === "changed" ? `${row.changes.map((c) => WHAT[c]).join(", ")} o'zgargan`
    : part === "added" ? "yangi" : "olib tashlangan";
  const content = [
    h("span", { class: "bim-change-name" }, row.name || row.global_id),
    h("span", { class: "muted small" }, `${kindLabel(row.ifc_type)} · ${row.floor}-qavat · ${detail}`),
    h("span", { class: "bim-change-badges" }, statusBadge(row.status),
      row.attention ? h("span", { class: "badge bim-attention" }, "E'tibor bering") : null),
  ];
  const attrs = { class: "bim-change", "data-global-id": row.global_id, "data-part": part };
  if (!onPick) return h("div", attrs, ...content);
  const button = h("button", { ...attrs, type: "button", title: "3D da ko'rsatish" }, ...content);
  button.addEventListener("click", () => onPick(row));
  return button;
}

/** The changed / added / removed lists. onPick(row) makes rows of elements in the open model clickable. */
export function changeLists(result, onPick = null) {
  const lists = PARTS.filter(([part]) => result[part].length).map(([part, title]) =>
    h("div", { class: "bim-change-group" },
      h("h3", {}, `${title}: ${result[part].length}`),
      h("div", { class: "bim-change-list" },
        ...result[part].map((row) => changeRow(row, part, part === "removed" ? null : onPick)))));
  return lists.length ? lists : [h("p", { class: "muted" }, "Elementlarda farq yo'q.")];
}
