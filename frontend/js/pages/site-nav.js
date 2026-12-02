// Shared top of every page of one approved site: back link, title, and the section tabs.
import { h } from "../dom.js";

const TABS = [["", "Qavatlar"], ["/workers", "Ishchilar"], ["/attendance", "Davomat"], ["/materials", "Materiallar"],
              ["/bim", "BIM"]];

export function siteHash(id, section = "") {
  return `#/sites/${id}${section}`;
}

/** False once the user has navigated elsewhere: a late response must not overwrite the new page. */
export function stillOn(hash) {
  return location.hash === hash;
}

/** subtitle: text under the name; action: an optional button on the right (e.g. "Yangilash"). */
export function siteHeader(id, name, section, subtitle, action) {
  return [
    h("a", { class: "back-link", href: "#/my" }, "← Mening arizalarim"),
    h("section", { class: "page-head" },
      h("div", {}, h("h1", {}, name), subtitle ? h("p", { class: "muted" }, subtitle) : null),
      action ?? null,
    ),
    h("nav", { class: "tabs", "aria-label": "Ob'ekt bo'limlari" },
      ...TABS.map(([path, label]) => h("a", {
        class: "tab", href: siteHash(id, path), "aria-current": path === section ? "page" : null,
      }, label))),
  ];
}

/** Page-level failure (no access, network): the message, and a retry button when retrying can help. */
export function siteError(error, retry, notFound = "Ob'ekt topilmadi.") {
  return [
    h("a", { class: "back-link", href: "#/my" }, "← Mening arizalarim"),
    h("section", { class: "card" },
      h("p", { class: "notice notice-error", role: "alert" }, error.status === 404 ? notFound : error.message),
      error.status === 404 || error.status === 403 ? null
        : h("button", { class: "btn", type: "button", onclick: retry }, "Qayta urinish"),
    ),
  ];
}
