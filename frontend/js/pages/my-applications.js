// Company: its applications and their review status (always fetched fresh from /api/auth/me/).
import { api } from "../api.js";
import { STATUS_LABELS } from "../choices.js";
import { h, mount } from "../dom.js";
import { icon } from "../icons.js";
import { emptyState, loading } from "../ui.js";
import { setUser } from "../session.js";

export const STATUS_TEXT = {
  pending: "Administrator hujjatlaringizni tekshirmoqda. Natija shu sahifada ko'rinadi.",
  approved: "Ariza tasdiqlandi. Endi qavatlar bo'yicha qurilish jarayonini yuritishingiz mumkin.",
  rejected: "Ariza rad etildi. Sababi quyida; arizani tuzatib qayta yuborishingiz mumkin.",
};

export function statusBadge(status) {
  return h("span", { class: `badge badge-${status}` }, STATUS_LABELS[status] ?? status);
}

function siteCard(site) {
  return h("article", { class: "card site-card", "data-status": site.status },
    h("div", { class: "site-card-head" },
      h("h2", {}, site.name),
      statusBadge(site.status),
    ),
    h("p", { class: "muted" }, STATUS_TEXT[site.status] ?? ""),
    site.status === "rejected"
      ? h("p", { class: "notice notice-error rejection-reason" }, site.rejection_reason)
      : null,
    h("div", { class: "actions actions-left" },
      site.status === "approved" ? h("a", { class: "btn", href: `#/sites/${site.id}` }, "Ob'ektni ochish") : null,
      site.status === "rejected"
        ? h("a", { class: "btn", href: `#/my/sites/${site.id}` }, "Tuzatib qayta yuborish")
        : h("a", { class: "btn btn-ghost", href: `#/my/sites/${site.id}` }, "Arizani ko'rish"),
    ),
  );
}

export async function renderMyApplications(view) {
  const here = location.hash;
  mount(view, loading());
  let me;
  try {
    me = await api("/api/auth/me/");
  } catch (error) {
    if (location.hash !== here) return;   // the user moved on: a late answer must not overwrite the new page
    mount(view, h("section", { class: "card" },
      h("p", { class: "notice notice-error", role: "alert" }, error.message),
      h("button", { class: "btn", type: "button", onclick: () => renderMyApplications(view) }, "Qayta urinish"),
    ));
    return;
  }
  if (location.hash !== here) return;
  setUser(me);   // a site approved since login appears in the menu at once

  mount(view,
    h("section", { class: "page-head" },
      h("div", {},
        h("h1", {}, "Mening arizalarim"),
        h("p", { class: "muted" }, me.company.name, " · STIR ", me.company.tin),
      ),
      h("div", { class: "page-head-actions" },
        h("a", { class: "btn btn-small", href: "#/my/new" }, "Yangi ob'ekt arizasi"),
        h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => renderMyApplications(view) },
          "Yangilash"),
      ),
    ),
    me.sites.length
      ? me.sites.map(siteCard)
      : h("section", { class: "card" }, emptyState({ iconName: "fileText", text: "Hozircha ariza yo'q.",
        action: h("a", { class: "btn", href: "#/my/new" }, icon("plus"), "Birinchi ob'ekt arizasini yuboring") })),
  );
}
