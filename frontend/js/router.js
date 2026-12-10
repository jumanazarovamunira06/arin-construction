// Hash router: #/path -> page. Role checks here are for convenience only;
// the real protection is on the server (a company calling an admin API gets 403).
import { onSessionExpired } from "./api.js";
import { h, mount } from "./dom.js";
import { clearUser, getUser, homeFor, renderSideNav, renderUserBar } from "./session.js";

// access: "guest" = only when logged out, "company" / "admin" = that role only
const ROUTES = [
  { pattern: /^\/$/, access: "guest", page: "home" },
  { pattern: /^\/login$/, access: "guest", page: "login" },
  { pattern: /^\/register$/, access: "guest", page: "register" },
  { pattern: /^\/my$/, access: "company", page: "myApplications" },
  { pattern: /^\/my\/new$/, access: "company", page: "newSite" },
  { pattern: /^\/my\/sites\/(\d+)$/, access: "company", page: "application" },
  { pattern: /^\/payroll(?:\/(\d{4}-\d{2}))?$/, access: "company", page: "payroll" },
  { pattern: /^\/sites\/(\d+)$/, access: "company", page: "site" },
  { pattern: /^\/sites\/(\d+)\/workers$/, access: "company", page: "workers" },
  { pattern: /^\/sites\/(\d+)\/attendance$/, access: "company", page: "attendance" },
  { pattern: /^\/sites\/(\d+)\/attendance\/week$/, access: "company", page: "attendanceWeek" },
  { pattern: /^\/sites\/(\d+)\/materials$/, access: "company", page: "materials" },
  { pattern: /^\/sites\/(\d+)\/materials\/(\d+)$/, access: "company", page: "material" },
  { pattern: /^\/sites\/(\d+)\/orders$/, access: "company", page: "orders" },
  { pattern: /^\/sites\/(\d+)\/budget$/, access: "company", page: "budget" },
  { pattern: /^\/sites\/(\d+)\/bim$/, access: "company", page: "bim" },
  { pattern: /^\/sites\/(\d+)\/details$/, access: "company", page: "siteDetails" },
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
  return user.role === route.access ? null : homeFor(user);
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
  window.addEventListener("hashchange", render);
  return render();
}

/** Navigate after a successful action (e.g. login): go to the user's start page. */
export function goHome() {
  location.hash = homeFor(getUser());
}
