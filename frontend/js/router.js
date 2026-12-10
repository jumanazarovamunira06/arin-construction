// Hash router: #/path -> page. Role checks here are for convenience only;
// the real protection is on the server (a company calling an admin API gets 403).
import { onPasswordChangeRequired, onSessionExpired } from "./api.js";
import { h, mount } from "./dom.js";
import { OFFICE, OWNER, clearUser, getUser, homeFor, loadUser, renderSideNav, renderUserBar } from "./session.js";

// access: "guest" = only when logged out, "company" / "admin" = that role only;
// roles: which company accounts (phase 18) — missing means every one
const ROUTES = [
  { pattern: /^\/$/, access: "guest", page: "home" },
  { pattern: /^\/login$/, access: "guest", page: "login" },
  { pattern: /^\/register$/, access: "guest", page: "register" },
  { pattern: /^\/my$/, access: "company", roles: OWNER, page: "myApplications" },
  { pattern: /^\/my\/new$/, access: "company", roles: OWNER, page: "newSite" },
  { pattern: /^\/my\/sites\/(\d+)$/, access: "company", roles: OWNER, page: "application" },
  { pattern: /^\/team$/, access: "company", roles: OWNER, page: "team" },
  { pattern: /^\/activity(?:\?(.*))?$/, access: "company", page: "activity" },
  { pattern: /^\/password$/, access: "company", page: "password" },
  { pattern: /^\/payroll(?:\/(\d{4}-\d{2}))?$/, access: "company", roles: OFFICE, page: "payroll" },
  { pattern: /^\/sites\/(\d+)$/, access: "company", page: "site" },
  { pattern: /^\/sites\/(\d+)\/workers$/, access: "company", page: "workers" },
  { pattern: /^\/sites\/(\d+)\/attendance$/, access: "company", page: "attendance" },
  { pattern: /^\/sites\/(\d+)\/attendance\/week$/, access: "company", page: "attendanceWeek" },
  { pattern: /^\/sites\/(\d+)\/materials$/, access: "company", page: "materials" },
  { pattern: /^\/sites\/(\d+)\/materials\/(\d+)$/, access: "company", page: "material" },
  { pattern: /^\/sites\/(\d+)\/orders$/, access: "company", page: "orders" },
  { pattern: /^\/sites\/(\d+)\/budget$/, access: "company", roles: OFFICE, page: "budget" },
  { pattern: /^\/sites\/(\d+)\/bim$/, access: "company", page: "bim" },
  { pattern: /^\/sites\/(\d+)\/details$/, access: "company", roles: OFFICE, page: "siteDetails" },
  { pattern: /^\/admin$/, access: "admin", page: "adminList" },
  { pattern: /^\/admin\/sites\/(\d+)$/, access: "admin", page: "adminDetail" },
];

function currentPath() {
  return location.hash.replace(/^#/, "") || "/";
}

/** Where this visitor must go instead, or null if the route is allowed. */
function redirectFor(route, user) {
  if (route.access === "guest") return user ? homeFor(user) : null;
  if (!user) return "#/login";
  if (user.role !== route.access) return homeFor(user);
  if (user.must_change_credentials && route.page !== "password") return "#/password";
  if (route.roles && !route.roles.includes(user.team_role)) return homeFor(user);
  return null;
}

function notFound() {
  return h("section", { class: "card hero" },
    h("h1", {}, "Sahifa topilmadi"),
    h("p", { class: "muted" }, "Bunday manzil mavjud emas."),
    h("div", { class: "actions" }, h("a", { class: "btn", href: homeFor(getUser()) }, "Bosh sahifaga")),
  );
}

/**
 * pages: {name: (view, params) => void}. userBar: element for the name + logout button; sideNav: the company menu.
 */
export function startRouter({ view, userBar, sideNav }, pages) {
  async function render() {
    const path = currentPath();
    const user = getUser();
    renderUserBar(userBar);
    renderSideNav(sideNav);
    for (const route of ROUTES) {
      const match = route.pattern.exec(path);
      if (!match) continue;
      const target = redirectFor(route, user);
      if (target) {
        location.replace(target);   // replace, so "Back" does not bounce into the redirect again
        return;
      }
      window.scrollTo(0, 0);
      await pages[route.page](view, match.slice(1));
      return;
    }
    mount(view, notFound());
  }

  onSessionExpired(() => {
    clearUser();
    location.hash = "#/login";
  });
  // the owner reset this account's password while it was open: refresh who we are, then the form
  onPasswordChangeRequired(async () => {
    await loadUser();
    if (location.hash === "#/password") render();
    else location.hash = "#/password";
  });
  window.addEventListener("hashchange", render);
  return render();
}

/** Navigate after a successful action (e.g. login): go to the user's start page. */
export function goHome() {
  location.hash = homeFor(getUser());
}
