import { h, mount } from "../dom.js";

export function renderHome(view) {
  mount(view, h("section", { class: "card hero" },
    h("h1", {}, "Qurilishni boshqarish platformasi"),
    h("p", { class: "muted" },
      "Qurilish kompaniyasi ob'ektini hujjatlari bilan ro'yxatdan o'tkazadi, ",
      "administrator arizani tekshirib tasdiqlaydi."),
    h("div", { class: "actions" },
      h("a", { class: "btn", href: "#/register" }, "Ro'yxatdan o'tish"),
      h("a", { class: "btn btn-ghost", href: "#/login" }, "Kirish"),
    ),
  ));
}
