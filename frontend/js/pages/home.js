// Guest start page: what the platform does and the two ways in. Everything on the right and in the feature
// cards is an illustration (marked "Namuna", hidden from screen readers) — no real data is loaded here.
import { h, mount, svg } from "../dom.js";
import { icon } from "../icons.js";
import { setWidth } from "../ui.js";

// a sample building for the picture: [floor, status, progress]
const SAMPLE_FLOORS = [[6, "plan", 0], [5, "plan", 0], [4, "active", 45], [3, "active", 80], [2, "done", 100], [1, "done", 100]];
const STATUS_WORDS = { plan: "Reja", active: "Jarayonda", done: "Qabul qilingan" };

function sampleBuilding() {
  return h("div", { class: "showcase", "aria-hidden": "true" },
    h("div", { class: "showcase-head" },
      h("div", {}, h("strong", {}, "Namuna: 6 qavatli turar-joy"), h("span", { class: "muted small" }, "Toshkent sh.")),
      h("span", { class: "pill pill-active" }, "Jarayonda")),
    h("div", { class: "showcase-kpis" },
      h("div", {}, h("span", { class: "muted small" }, "Qurilgan"), h("strong", {}, "37,5%")),
      h("div", {}, h("span", { class: "muted small" }, "Qolgan kunlar"), h("strong", {}, "214")),
      h("div", {}, h("span", { class: "muted small" }, "Budjet"), h("strong", {}, "41%"))),
    h("ol", { class: "building showcase-building" }, SAMPLE_FLOORS.map(([n, status, progress]) => h("li", {},
      h("div", { class: `floor floor-${status}` },
        setWidth(h("span", { class: "floor-fill" }), status === "done" ? 100 : progress),
        h("span", { class: "floor-name" }, `${n}-qavat`),
        h("span", { class: "floor-state" }, status === "active" ? `${STATUS_WORDS[status]} · ${progress}%` : STATUS_WORDS[status]))))),
  );
}

function miniWeek() {
  const cells = ["p", "p", "p", "a", "p", "s", "p", "p", "l", "p", "p", "p", "p", "p", "a", "p", "p", "p", "p", "p", "p"];
  return h("div", { class: "mini-week", "aria-hidden": "true" }, cells.map((c) => h("span", { class: `mini-cell mini-${c}` })));
}

function miniBars() {
  return h("div", { class: "mini-bars", "aria-hidden": "true" },
    [["Sement M400", 82, ""], ["Armatura", 18, "warn"], ["G'isht", 55, ""]].map(([name, width, tone]) => h("div", {},
      h("span", { class: "small" }, name),
      h("span", { class: "meter" }, setWidth(h("span", { class: `meter-fill${tone ? ` tone-${tone}` : ""}` }), width)))));
}

function miniColumns() {
  const values = [30, 52, 44, 70, 58, 86];
  return svg("svg", { class: "mini-columns", viewBox: "0 0 120 50", "aria-hidden": "true" },
    values.map((v, i) => svg("rect", { x: i * 20 + 4, y: 50 - v * 0.5, width: 12, height: v * 0.5, rx: 2 })));
}

function miniTips() {
  return h("ul", { class: "mini-tips", "aria-hidden": "true" },
    h("li", { class: "tip tip-warn" }, h("span", { class: "tip-icon" }, icon("alert")),
      h("span", { class: "tip-body" }, h("span", { class: "tip-level" }, "Diqqat"), h("span", {}, "Armatura 3 kunga yetadi"))),
    h("li", { class: "tip tip-ok" }, h("span", { class: "tip-icon" }, icon("checkCircle")),
      h("span", { class: "tip-body" }, h("span", { class: "tip-level" }, "Yaxshi"), h("span", {}, "3-qavat reja bo'yicha"))));
}

function miniIso() {   // three stacked isometric slabs in the 4D colours
  const slab = (y, cls) => svg("g", { class: cls },
    svg("polygon", { class: "iso-top", points: `60,${y} 96,${y + 12} 60,${y + 24} 24,${y + 12}` }),
    svg("polygon", { class: "iso-left", points: `24,${y + 12} 60,${y + 24} 60,${y + 32} 24,${y + 20}` }),
    svg("polygon", { class: "iso-right", points: `60,${y + 24} 96,${y + 12} 96,${y + 20} 60,${y + 32}` }));
  return svg("svg", { class: "mini-iso", viewBox: "0 0 120 72", "aria-hidden": "true" },
    slab(36, "iso-floor floor-done"), slab(20, "iso-floor floor-active"), slab(4, "iso-floor floor-plan"));
}

function feature(className, iconName, title, text, visual) {
  return h("article", { class: `bento-card ${className}` },
    h("span", { class: "bento-icon" }, icon(iconName)),
    h("h3", {}, title),
    h("p", { class: "muted" }, text),
    visual);
}

export function renderHome(view) {
  mount(view,
    h("div", { class: "landing" },
      h("section", { class: "hero landing-hero" },
        h("div", { class: "landing-copy" },
          h("span", { class: "landing-badge" }, h("span", { class: "landing-dot" }), "Qurilish kompaniyalari uchun"),
          h("h1", {}, "Qurilishni ", h("em", {}, "boshqarish"), " platformasi"),
          h("p", { class: "muted landing-lead" },
            "Qurilish kompaniyasi ob'ektini hujjatlari bilan ro'yxatdan o'tkazadi, ",
            "administrator arizani tekshirib tasdiqlaydi."),
          h("div", { class: "actions" },
            h("a", { class: "btn btn-lg btn-glow", href: "#/register" }, "Ro'yxatdan o'tish", icon("chevronRight")),
            h("a", { class: "btn btn-ghost btn-lg", href: "#/login" }, "Kirish"),
          ),
          h("ul", { class: "landing-points" },
            h("li", {}, icon("check"), "Hujjatlar administrator tomonidan tekshiriladi"),
            h("li", {}, icon("check"), "Ma'lumotlar faqat o'z kompaniyangizga ko'rinadi")),
        ),
        sampleBuilding(),
      ),
      h("section", { class: "landing-section" },
        h("p", { class: "landing-eyebrow" }, "Imkoniyatlar"),
        h("h2", { class: "landing-title" }, "Ob'ektdagi hamma narsa — bitta sahifada"),
        h("div", { class: "bento" },
          feature("bento-wide", "layers", "Qavatma-qavat nazorat",
            "Har bir qavatning holati va foizi, reja bo'yicha muddat va prognoz. Qabul qilish faqat 100% bajarilganda.",
            h("div", { class: "bento-floors", "aria-hidden": "true" },
              [100, 100, 80, 45, 0].map((p, i) => setWidth(h("span", { class: `bento-floor${i < 2 ? " is-done" : ""}` }), Math.max(p, 6))))),
          feature("", "calendarCheck", "Davomat", "Kunlik belgilash, haftalik soatlar va ortiqcha ish.", miniWeek()),
          feature("", "package", "Materiallar", "Qoldiq va u necha kunga yetishi — kam qolsa ogohlantiradi.", miniBars()),
          feature("", "wallet", "Budjet", "Sarflangan va qolgan pul, turlar va oylar bo'yicha.", miniColumns()),
          feature("", "box", "BIM model", "IFC modelni yuklang: qavatlar 3D ko'rinishda, holat rangida.", miniIso()),
          feature("bento-full", "clock", "Bugun nima qilish kerak",
            "Tizim ob'ekt ma'lumotlaridan muhim narsalarni o'zi topib, birinchi navbatda ko'rsatadi.", miniTips()),
        ),
      ),
      h("p", { class: "landing-note muted small" }, "O'ngdagi rasm va kartalardagi raqamlar — namuna, haqiqiy ma'lumot emas."),
    ),
  );
}
