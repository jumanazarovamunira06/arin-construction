// Faza 21: "Versiyalar" card of the BIM tab — every uploaded file of the model, newest first: who uploaded it, when
// and why, its file, opening an old one in the 3D view (read only), restoring it (the owner; the server uploads
// the old file again as the next version) and comparing any two versions as lists (works without WebGL too).
import { api } from "../api.js";
import { h } from "../dom.js";
import { dateTime } from "../format.js";
import { OWNER, can } from "../session.js";
import { download } from "./admin-detail.js";
import { changeLists, compareVersions, summaryText } from "../bim/compare.js";

const small = (label) => h("button", { class: "btn btn-ghost btn-small", type: "button" }, label);
const who = (v) => (v.uploaded_by ? `${v.uploaded_by.name} (${v.uploaded_by.role})` : "Qayd etilmagan");
const versionSelect = (id, label, versions, selected) => {
  const select = h("select", { id, "aria-label": label },
    ...versions.map((v) => h("option", { value: String(v.number) }, `${v.number}-versiya${v.current ? " (joriy)" : ""}`)));
  select.value = String(selected);
  return select;
};

/** versions: GET .../bim/versions/ "versions"; onOpen(version): show it in 3D; onRestored(model, number). */
export function versionsCard(id, versions, { onOpen, onRestored }) {
  const errorBox = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  const fail = (error) => { errorBox.textContent = error.fields?.file?.join(" ") || error.message; errorBox.hidden = false; };

  async function restore(version, button) {
    if (!confirm(`${version.number}-versiya fayli yangi versiya sifatida qayta yuklanadi; hozirgi versiya ham `
      + "saqlanib qoladi. Davom etasizmi?")) return;
    button.disabled = true;
    errorBox.hidden = true;
    try {
      const saved = await api(`/api/sites/${id}/bim/versions/${version.number}/restore/`, { method: "POST", json: {} });
      onRestored(saved.model, version.number);
    } catch (error) {
      if (!button.isConnected) return;
      fail(error);
      button.disabled = false;
    }
  }

  const rows = versions.map((version) => {
    const file = small("Yuklab olish");
    file.addEventListener("click", () => download(`/api/sites/${id}/bim/versions/${version.number}/file/`, file, errorBox));
    const actions = [file];
    if (!version.current) {
      const open = small("3D da ko'rish");
      open.addEventListener("click", () => onOpen(version));
      actions.push(open);
      if (can(OWNER)) {
        const back = small("Tiklash");
        back.addEventListener("click", () => restore(version, back));
        actions.push(back);
      }
    }
    return h("tr", { "data-number": String(version.number) },
      h("td", {}, `${version.number}-versiya`, version.current ? h("span", { class: "badge bim-current" }, "joriy") : null),
      h("td", {}, who(version)),
      h("td", {}, dateTime(version.uploaded_at)),
      h("td", { class: "bim-version-note" }, version.note || "—"),
      h("td", { class: "num" }, String(version.elements)),
      h("td", {}, h("div", { class: "bim-version-actions" }, ...actions)));
  });

  const card = h("section", { class: "card bim-versions" },
    h("h2", {}, "Versiyalar"),
    errorBox,
    h("div", { class: "table-wrap" },
      h("table", { class: "bim-table" },
        h("thead", {}, h("tr", {}, ...["Versiya", "Yuklagan", "Sana", "Izoh", "Elementlar", ""].map((t) => h("th", {}, t)))),
        h("tbody", {}, ...rows))));
  if (versions.length < 2) {
    card.append(h("p", { class: "muted small" }, "Yangi fayl yuklansa, u keyingi versiya bo'ladi va bu yerda "
      + "oldingisi bilan solishtirish mumkin."));
    return card;
  }

  const from = versionSelect("compare-from", "Qaysi versiyadan", versions, versions[1].number);
  const to = versionSelect("compare-to", "Qaysi versiyagacha", versions, versions[0].number);
  const go = h("button", { class: "btn btn-small", type: "submit" }, "Solishtirish");
  const result = h("div", { class: "bim-compare-result", "aria-live": "polite" });
  const form = h("form", { class: "bim-compare-form", novalidate: true }, from, h("span", { "aria-hidden": "true" }, "→"), to, go);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox.hidden = true;
    if (from.value === to.value) {
      result.replaceChildren(h("p", { class: "muted" }, "Ikki xil versiyani tanlang."));
      return;
    }
    go.disabled = true;
    try {
      const data = await compareVersions(id, from.value, to.value);
      if (!result.isConnected) return;
      result.dataset.summary = JSON.stringify({ added: data.added.length, changed: data.changed.length,
        removed: data.removed.length, attention: [...data.changed, ...data.removed].filter((r) => r.attention).length });
      result.replaceChildren(h("p", {}, summaryText(data)), ...changeLists(data));
    } catch (error) {
      if (result.isConnected) fail(error);
    } finally {
      go.disabled = false;
    }
  });
  card.append(h("h3", {}, "Ikki versiyani solishtirish"), form, result);
  return card;
}
