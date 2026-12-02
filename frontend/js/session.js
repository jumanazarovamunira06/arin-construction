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
