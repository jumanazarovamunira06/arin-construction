// Who is logged in (from /api/auth/me/) and the user area in the top bar.
import { api, hasSession, logout } from "./api.js";
import { h, mount } from "./dom.js";
import { icon, initials, tone } from "./icons.js";

let currentUser = null;   // {username, role, team_role, must_change_credentials, company, sites} or null

// Who may do what (phase 18) — the same table as the server's sites/permissions.py. Only for showing the right
// menu and buttons: the server checks every call itself.
export const EVERYONE = ["owner", "foreman", "accountant"];
export const SITE_STAFF = ["owner", "foreman"];   // floors, attendance, materials
export const OFFICE = ["owner", "accountant"];    // payroll, budget, suppliers, orders, cost rates
export const OWNER = ["owner"];
export const ROLE_LABELS = { owner: "Egasi", foreman: "Prorab", accountant: "Hisobchi" };

/** Whether the logged-in company account's role is one of `roles`. */
export function can(roles) {
  return roles.includes(currentUser?.team_role);
}

export function getUser() {
  return currentUser;
}

export function clearUser() {
  currentUser = null;
  siteProgress.clear();   // the next user must not see this company's figures
  progressAsked.clear();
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
  if (user.role === "admin") return "#/admin";
  if (user.must_change_credentials) return "#/password";
  if (user.team_role === "owner") return "#/my";
  // staff: straight to their (first) site; the applications page is the owner's
  const site = (user.sites ?? []).find((s) => s.status === "approved");
  return site ? `#/sites/${site.id}` : "#/password";
}

async function signOut() {
  await logout();
  clearUser();
  location.hash = "#/login";
}

/** A circle with the name's initials. The letters come from CSS (attr), so the bar's text stays "name + Chiqish". */
export function avatar(name, small = false) {
  return h("span", { class: small ? "avatar avatar-sm" : "avatar", "data-initials": initials(name),
                     "data-tone": String(tone(name)), "aria-hidden": "true" });
}

export function renderUserBar(el) {
  const user = currentUser;
  if (!user) return mount(el);
  const staff = user.team_role && user.team_role !== "owner";
  const label = user.role === "admin" ? "Administrator" : (staff ? user.username : (user.company?.name || user.username));
  mount(el,
    avatar(label),
    h("span", { class: "topbar-name" }, label,
      staff ? h("span", { class: "topbar-role" }, ROLE_LABELS[user.team_role]) : null),
    user.role === "company"
      ? h("a", { class: "btn btn-ghost btn-small topbar-password", href: "#/password", title: "Parolni o'zgartirish" },
          icon("keyRound"), "Parol")   // phones: hidden here, the same link sits at the foot of the menu
      : null,
    h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: signOut }, icon("logOut"), "Chiqish"),
  );
}

// Sections of an approved site, in the order the company works through them, and who sees each.
const SITE_SECTIONS = [["", "Qavatlar", "layers", EVERYONE], ["/workers", "Ishchilar", "users", EVERYONE],
                       ["/attendance", "Davomat", "calendarCheck", EVERYONE],
                       ["/materials", "Materiallar", "package", EVERYONE], ["/orders", "Buyurtmalar", "truck", EVERYONE],
                       ["/budget", "Budjet", "wallet", OFFICE], ["/bim", "BIM", "box", EVERYONE],
                       ["/details", "Ma'lumotlar", "info", OFFICE]];
let sideNavEl = null;
const siteProgress = new Map();   // site id -> floors summary
const progressAsked = new Set();  // site ids already requested once, so a failing request is not repeated per page

function navLink(href, label, exact, iconName) {
  const here = location.hash;
  const current = here === href || (!exact && here.startsWith(`${href}/`));
  return h("a", { class: "sidenav-link", href, "aria-current": current ? "page" : null }, icon(iconName), label);
}

/** The open site's state in one word, from the floor counts: a stop outweighs everything, then work in progress. */
function siteState(summary) {
  if (summary.stopped > 0) return ["pill-stopped", "To'xtagan qavat bor"];
  if (summary.total > 0 && summary.done === summary.total) return ["pill-done", "Tugallangan"];
  if (summary.active > 0 || summary.done > 0) return ["pill-active", "Jarayonda"];
  return ["pill-plan", "Reja"];
}

function siteCard(site) {
  const summary = siteProgress.get(String(site.id));
  if (!summary) return h("p", { class: "sidenav-site" }, site.name);
  const [pill, word] = siteState(summary);
  const fill = h("span", { class: "meter-fill" });
  fill.style.width = `${Math.min(100, summary.progress)}%`;   // CSSOM, not a style attribute: the CSP forbids those
  return h("div", { class: "sidenav-site-card" },
    h("p", { class: "sidenav-site" }, site.name),
    h("div", { class: "sidenav-site-meta" },
      h("span", { class: `pill ${pill}` }, word),
      h("strong", {}, `${summary.progress}%`)),
    h("div", { class: "meter", role: "img", "aria-label": `Qurilgan: ${summary.progress}%` }, fill),
  );
}

/** Called by the site page with fresh floor data, so the menu's status and % match what the page shows. */
export function showSiteProgress(siteId, summary) {
  siteProgress.set(String(siteId), summary);
  renderSideNav();
}

/** The company's menu, always visible after login: application status, then every approved site's sections. */
export function renderSideNav(el = sideNavEl) {
  sideNavEl = el;
  if (!el) return;
  const user = currentUser;
  document.body.classList.toggle("has-nav", Boolean(user && user.role === "company"));
  if (!user || user.role !== "company") return mount(el);
  const approved = (user.sites ?? []).filter((site) => site.status === "approved");
  const openId = /^#\/sites\/(\d+)/.exec(location.hash)?.[1];
  const name = user.company?.name || user.username;
  const locked = user.must_change_credentials;   // nothing but the password form until it is changed
  mount(el,
    h("nav", { class: "sidenav", "aria-label": "Bo'limlar" },
      h("p", { class: "sidenav-heading" }, "Kompaniya"),
      can(OWNER) ? navLink("#/my", "Ariza holati", false, "fileText") : null,   // also new and one application
      approved.length && can(OFFICE) && !locked ? navLink("#/payroll", "Ish haqi", false, "banknote") : null,
      approved.length && can(OWNER) ? navLink("#/team", "Jamoa", false, "shieldCheck") : null,
      approved.length && !locked ? navLink("#/activity", "Jurnal", true, "activity") : null,
      ...(locked ? [] : approved).map((site) => h("div", { class: "sidenav-group" },
        String(site.id) === openId ? siteCard(site) : h("p", { class: "sidenav-site" }, site.name),
        ...SITE_SECTIONS.filter(([, , , roles]) => can(roles)).map(([path, label, iconName]) =>
          navLink(`#/sites/${site.id}${path}`, label, path === "", iconName)),
        navLink(`#/activity?site=${site.id}`, "Jurnal", true, "activity")),   // this site's part of the journal
      ),
      h("div", { class: "sidenav-foot" },
        avatar(name, true),
        h("span", { class: "sidenav-foot-name", title: name }, name),
        h("a", { class: "btn btn-quiet btn-small", href: "#/password", title: "Parolni o'zgartirish" },
          icon("keyRound"), h("span", { class: "sr-only" }, "Parolni o'zgartirish")),
        h("button", { class: "btn btn-quiet btn-small", type: "button", onclick: signOut, title: "Chiqish" },
          icon("logOut"), h("span", { class: "sr-only" }, "Chiqish")),
      ),
    ),
  );
  // opened on another section first: ask for the floors once; afterwards the site page keeps the figure fresh
  if (openId && !locked && !siteProgress.has(openId) && !progressAsked.has(openId) && approved.some((s) => String(s.id) === openId)) {
    progressAsked.add(openId);
    api(`/api/sites/${openId}/floors/`).then((data) => showSiteProgress(openId, data.summary)).catch(() => {});
  }
  // a long menu: bring the open section into view
  const current = el.querySelector('[aria-current="page"]');
  if (current && el.scrollHeight > el.clientHeight) current.scrollIntoView({ block: "nearest" });
}
