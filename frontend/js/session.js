// Who is logged in (from /api/auth/me/) and the user area in the top bar.
import { api, hasSession, logout } from "./api.js";
import { h, mount } from "./dom.js";

let currentUser = null;   // {username, role, company, sites} or null

export function getUser() {
  return currentUser;
}

export function clearUser() {
  currentUser = null;
}

/** After a fresh /api/auth/me/ (e.g. an application was just approved): keep the menu in step with it. */
export function setUser(user) {
  currentUser = user;
  renderSideNav();
}

/** Restores the user after a page load; null if there is no valid session. */
export async function loadUser() {
  if (!hasSession()) return (currentUser = null);
  try {
    currentUser = await api("/api/auth/me/");
  } catch {
    currentUser = null;
  }
  return currentUser;
}

/** Start page for each kind of visitor. */
export function homeFor(user) {
  if (!user) return "#/";
  return user.role === "admin" ? "#/admin" : "#/my";
}

export function renderUserBar(el) {
  const user = currentUser;
  if (!user) return mount(el);
  const label = user.role === "admin" ? "Administrator" : (user.company?.name || user.username);
  mount(el,
    h("span", { class: "topbar-name" }, label),
    h("button", {
      class: "btn btn-ghost btn-small", type: "button",
      onclick: async () => {
        await logout();
        clearUser();
        location.hash = "#/login";
      },
    }, "Chiqish"),
  );
}

// Sections of an approved site, in the order the company works through them.
const SITE_SECTIONS = [["", "Qavatlar"], ["/workers", "Ishchilar"], ["/attendance", "Davomat"],
                       ["/materials", "Materiallar"], ["/budget", "Budjet"], ["/bim", "BIM"],
                       ["/details", "Ma'lumotlar"]];
let sideNavEl = null;

function navLink(href, label, exact) {
  const here = location.hash;
  const current = here === href || (!exact && here.startsWith(`${href}/`));
  return h("a", { class: "sidenav-link", href, "aria-current": current ? "page" : null }, label);
}

/** The company's menu, always visible after login: application status, then every approved site's sections. */
export function renderSideNav(el = sideNavEl) {
  sideNavEl = el;
  if (!el) return;
  const user = currentUser;
  if (!user || user.role !== "company") return mount(el);
  const approved = (user.sites ?? []).filter((site) => site.status === "approved");
  mount(el,
    h("nav", { class: "sidenav", "aria-label": "Bo'limlar" },
      navLink("#/my", "Ariza holati", false),   // also a new application and one application's page
      approved.length ? navLink("#/payroll", "Ish haqi", false) : null,   // the whole company's, not one site's
      ...approved.map((site) => h("div", { class: "sidenav-group" },
        h("p", { class: "sidenav-site" }, site.name),
        ...SITE_SECTIONS.map(([path, label]) => navLink(`#/sites/${site.id}${path}`, label, path === ""))),
      ),
    ),
  );
  // on a phone the menu is one scrollable row: bring the open section into view
  const nav = el.firstElementChild;
  const current = nav.querySelector('[aria-current="page"]');
  if (current && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = current.offsetLeft - 16;
}
