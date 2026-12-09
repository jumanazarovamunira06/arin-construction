import { login } from "../api.js";
import { h, mount } from "../dom.js";
import { goHome } from "../router.js";
import { loadUser } from "../session.js";
import { authShell } from "../ui.js";

export function renderLogin(view) {
  const message = h("div", { class: "notice notice-error", role: "alert", hidden: true });
  const username = h("input", { id: "login-username", name: "username", autocomplete: "username",
                                required: true, autofocus: true });
  const password = h("input", { id: "login-password", name: "password", type: "password",
                                autocomplete: "current-password", required: true });
  const toggle = h("button", {
    type: "button", class: "btn btn-ghost btn-small", "aria-label": "Parolni ko'rsatish",
    onclick: () => {
      const show = password.type === "password";
      password.type = show ? "text" : "password";
      toggle.textContent = show ? "Yashirish" : "Ko'rsatish";
    },
  }, "Ko'rsatish");
  const submit = h("button", { class: "btn", type: "submit" }, "Kirish");

  function showError(text) {
    message.textContent = text;
    message.hidden = false;
  }

  async function onSubmit(event) {
    event.preventDefault();
    message.hidden = true;
    submit.disabled = true;
    submit.textContent = "Kirilmoqda…";
    try {
      await login(username.value.trim(), password.value);
      await loadUser();   // the page is not reloaded, so the session must be filled in here
      goHome();
    } catch (error) {
      showError(error.message);
      password.value = "";
      password.focus();
      submit.disabled = false;
      submit.textContent = "Kirish";
    }
  }

  mount(view, authShell(h("section", { class: "card narrow" },
    h("h1", { class: "auth-title" }, "Kirish"),
    h("p", { class: "muted" }, "Kompaniya yoki administrator hisobi bilan kiring."),
    message,
    h("form", { onsubmit: onSubmit, novalidate: false },
      h("div", { class: "field" },
        h("label", { for: "login-username" }, "Foydalanuvchi nomi"),
        username,
      ),
      h("div", { class: "field" },
        h("label", { for: "login-password" }, "Parol"),
        h("div", { class: "input-row" }, password, toggle),
      ),
      h("div", { class: "actions actions-stretch" }, submit),
    ),
    h("p", { class: "muted center" }, "Hisobingiz yo'qmi? ", h("a", { href: "#/register" }, "Ro'yxatdan o'ting")),
  )));
}
