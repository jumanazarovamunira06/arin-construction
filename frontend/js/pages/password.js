// "Parolni o'zgartirish" (phase 18): any company account; a new staff account lands here and can do nothing else
// until the temporary password from the owner is replaced (the server refuses every other call meanwhile).
import { changePassword } from "../api.js";
import { h, mount } from "../dom.js";
import { goHome } from "../router.js";
import { getUser, loadUser, renderSideNav } from "../session.js";
import { buildField, showFieldError } from "../site-form.js";

const FIELDS = [
  { name: "old_password", label: "Joriy parol", type: "password", autocomplete: "current-password" },
  { name: "new_password", label: "Yangi parol", type: "password", autocomplete: "new-password", minlength: 8,
    hint: "Kamida 8 belgi; login bilan o'xshash yoki faqat raqamdan iborat bo'lmasin." },
  { name: "new_password_confirm", label: "Yangi parol (takror)", type: "password", autocomplete: "new-password",
    minlength: 8 },
];

export function renderPasswordPage(view) {
  const user = getUser();
  const forced = Boolean(user?.must_change_credentials);
  const noSite = !forced && user?.team_role !== "owner" && !(user?.sites ?? []).some((s) => s.status === "approved");
  const inputs = {};
  const message = h("div", { class: "notice notice-error", role: "alert", hidden: true });
  const submit = h("button", { class: "btn", type: "submit" }, "Parolni saqlash");
  const form = h("form", { class: "password-form", novalidate: true },
    message,
    ...FIELDS.map((spec) => buildField(spec, inputs, "pw")),
    h("div", { class: "actions actions-left" }, submit),
  );

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    message.hidden = true;
    if (!form.reportValidity()) return;
    if (inputs.new_password.input.value !== inputs.new_password_confirm.input.value) {
      showFieldError(inputs.new_password_confirm, ["Parollar bir xil emas."]);
      return;
    }
    submit.disabled = true;
    try {
      await changePassword(Object.fromEntries(FIELDS.map(({ name }) => [name, inputs[name].input.value])));
      await loadUser();          // must_change_credentials is now false: the menu opens up
      renderSideNav();
      if (forced) goHome();
      else mount(view, page(h("p", { class: "notice notice-success", role: "status" },
        "Parol o'zgartirildi. Boshqa qurilmalardagi kirishlar yopildi.")));
    } catch (error) {
      let placed = false;
      for (const [name, messages] of Object.entries(error.fields ?? {})) {
        if (inputs[name]) { showFieldError(inputs[name], messages); placed = true; }
      }
      if (!placed) {
        message.textContent = error.message;
        message.hidden = false;
      }
    } finally {
      submit.disabled = false;
    }
  });

  function page(body) {
    return h("section", { class: "card password-card" },
      h("h1", {}, "Parolni o'zgartirish"),
      forced
        ? h("p", { class: "notice notice-warn", role: "status" },
            "Siz egasi bergan vaqtinchalik parol bilan kirdingiz. Ishni boshlashdan oldin o'zingizning parolingizni o'rnating.")
        : h("p", { class: "muted" }, "Parol o'zgargach, boshqa qurilmalardagi kirishlar yopiladi."),
      noSite ? h("p", { class: "notice notice-info" }, "Sizga hali ob'ekt biriktirilmagan — kompaniya egasiga murojaat qiling.")
        : null,
      body);
  }

  mount(view, page(form));
}
