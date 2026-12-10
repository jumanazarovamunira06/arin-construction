// Entry point: draws the shell, restores the session, starts the router.
import { h, mount } from "./dom.js";
import { icon, logo } from "./icons.js";
import { renderActivityPage } from "./pages/activity.js";
import { renderAttendanceWeekPage } from "./pages/attendance-week.js";
import { renderAttendancePage } from "./pages/attendance.js";
import { renderBudgetPage } from "./pages/budget.js";
import { renderBimPage } from "./pages/site-bim.js";
import { renderSiteDetailsPage } from "./pages/site-details.js";
import { renderAdminDetail } from "./pages/admin-detail.js";
import { renderAdminList } from "./pages/admin-list.js";
import { renderHome } from "./pages/home.js";
import { renderLogin } from "./pages/login.js";
import { renderMaterialPage } from "./pages/material.js";
import { renderMaterialsPage } from "./pages/materials.js";
import { renderMyApplications } from "./pages/my-applications.js";
import { renderOrdersPage } from "./pages/orders.js";
import { renderPasswordPage } from "./pages/password.js";
import { renderPayrollPage } from "./pages/payroll.js";
import { renderRegister } from "./pages/register.js";
import { renderApplication, renderNewSite } from "./pages/site-application.js";
import { renderSitePage } from "./pages/site.js";
import { renderTeamPage } from "./pages/team.js";
import { renderWorkersPage } from "./pages/workers.js";
import { startRouter } from "./router.js";
import { loadUser } from "./session.js";
import { installUzbekValidation } from "./validation.js";

// Phones (< 768 px): the side menu is a drawer opened by the ☰ button and closed by the backdrop, Esc or a page change.
function setNavOpen(open) {
  document.body.classList.toggle("nav-open", open);
  document.querySelector(".nav-toggle")?.setAttribute("aria-expanded", String(open));
}

function renderShell(root) {
  const userBar = h("div", { class: "topbar-user", id: "topbar-user" });
  const view = h("main", { class: "view", id: "view" });
  const sideNav = h("aside", { class: "sidenav-area", id: "sidenav" });
  mount(root,
    h("header", { class: "topbar" },
      h("div", { class: "topbar-left" },
        h("button", {
          class: "btn btn-quiet btn-icon nav-toggle", type: "button", "aria-label": "Menyu",
          "aria-controls": "sidenav", "aria-expanded": "false",
          onclick: () => setNavOpen(!document.body.classList.contains("nav-open")),
        }, icon("menu", { width: 20, height: 20 })),
        h("a", { class: "brand", href: "#/" },
          h("span", { class: "brand-mark" }, logo()),
          h("span", { class: "brand-name" }, "ARIN ", h("b", {}, "Construction")),
        ),
      ),
      userBar,
    ),
    h("div", { class: "layout" }, sideNav, view),
    h("div", { class: "sidenav-backdrop", onclick: () => setNavOpen(false) }),
  );
  window.addEventListener("hashchange", () => setNavOpen(false));
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") setNavOpen(false); });
  return { view, userBar, sideNav };
}

const pages = {
  home: renderHome,
  login: renderLogin,
  register: renderRegister,
  myApplications: renderMyApplications,
  newSite: renderNewSite,
  application: renderApplication,
  payroll: renderPayrollPage,
  site: renderSitePage,
  workers: renderWorkersPage,
  attendance: renderAttendancePage,
  attendanceWeek: renderAttendanceWeekPage,
  materials: renderMaterialsPage,
  material: renderMaterialPage,
  orders: renderOrdersPage,
  budget: renderBudgetPage,
  bim: renderBimPage,
  siteDetails: renderSiteDetailsPage,
  team: renderTeamPage,
  activity: renderActivityPage,
  password: renderPasswordPage,
  adminList: renderAdminList,
  adminDetail: renderAdminDetail,
};

installUzbekValidation();   // the browser's own form messages in Uzbek, on every page
const shell = renderShell(document.getElementById("app"));
await loadUser();
startRouter(shell, pages);
