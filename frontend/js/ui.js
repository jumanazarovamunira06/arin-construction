// Shared look-only building blocks (phase 15): loading skeleton, empty state, key-figure card, progress ring,
// bar charts. They take ready values and return elements; no API calls and no business rules live here.
import { h, svg } from "./dom.js";
import { icon, logo } from "./icons.js";

/** Width of a bar in % (clamped 0..100), set through CSSOM: the CSP forbids style="" attributes. */
export function setWidth(el, percent) {
  el.style.width = `${Math.max(0, Math.min(100, Number(percent) || 0))}%`;
  return el;
}

const PERKS = [
  ["layers", "Qavatma-qavat nazorat", "Har bir qavatning holati, foizi va reja bo'yicha muddati bir qarashda."],
  ["users", "Ishchilar va davomat", "Kunlik davomat, haftalik soatlar va oylik ish haqi bitta joyda."],
  ["wallet", "Budjet va materiallar", "Xarajatlar, material qoldig'i va necha kunga yetishi oldindan ko'rinadi."],
];

/** Login and registration: a dark green brand panel on the left, the page's own form on the right. */
export function authShell(content, wide = false) {
  return h("div", { class: "auth" },
    h("aside", { class: "auth-brand" },
      h("span", { class: "auth-badge" }, h("span", { class: "brand-mark" }, logo({ width: 14, height: 14 })), "Qurilish nazorati"),
      h("div", {},
        h("h2", {}, "Qurilish ob'ektlarini ", h("em", {}, "nazorat"), " qilish platformasi"),
        h("p", {}, "Ob'ekt, qavatlar, ishchilar va xarajatlar — barchasi bir tizimda, aniq raqamlar bilan.")),
      h("ul", { class: "auth-perks" }, PERKS.map(([iconName, title, text]) => h("li", {},
        h("span", { class: "perk-icon" }, icon(iconName)),
        h("div", {}, h("strong", {}, title), h("span", {}, text))))),
      h("p", { class: "auth-foot" }, "© ARIN Construction"),
    ),
    h("div", { class: "auth-main" }, content),
  );
}

/** Grey placeholder shapes while a page loads. The hidden text keeps "Yuklanmoqda…" for screen readers. */
export function loading(kind = "page") {
  return h("section", { class: "skeleton", role: "status", "aria-busy": "true" },
    h("span", { class: "sr-only" }, "Yuklanmoqda…"),
    h("div", { class: "skeleton-line skeleton-title" }),
    h("div", { class: "skeleton-line w-40" }),
    kind === "page" ? h("div", { class: "skeleton-row" }, [1, 2, 3, 4].map(() => h("div", { class: "skeleton-block" }))) : null,
    h("div", { class: "skeleton-block" }),
    h("div", { class: "skeleton-line w-80" }),
    h("div", { class: "skeleton-line w-60" }),
  );
}

/** Nothing to show yet: an icon, one line of explanation and, when given, the first action to take. */
export function emptyState({ iconName = "inbox", title, text, action = null }) {
  return h("div", { class: "empty-state" },
    h("span", { class: "empty-state-icon" }, icon(iconName)),
    title ? h("h3", {}, title) : null,
    text ? h("p", { class: "empty" }, text) : null,
    action,
  );
}

/** A key figure: label + icon on top, the big number, a short caption. tone: primary | good | warn | danger. */
export function kpi({ label, value, unit = "", note = "", iconName, tone = "", visual = null, attrs = {} }) {
  const number = h("div", { class: "kpi-value" }, value, unit ? h("small", {}, unit) : null);
  return h("article", { class: `kpi${tone ? ` tone-${tone}` : ""}`, ...attrs },
    h("div", { class: "kpi-head" },
      h("span", { class: "kpi-label" }, label),
      iconName && !visual ? h("span", { class: "kpi-icon" }, icon(iconName)) : null),
    visual ? h("div", { class: "kpi-body" }, visual, h("div", {}, number, note ? h("div", { class: "kpi-note" }, note) : null))
           : [number, note ? h("div", { class: "kpi-note" }, note) : null],
  );
}

function fileSize(bytes) {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/** Wraps a real <input type=file> in a drop zone. The input stays (invisible) over the whole zone, so a click
 *  or a dropped file goes to it natively and every existing check and form submit works unchanged. */
export function fileDrop(input) {
  const name = h("span", { class: "dropzone-file" }, "Fayl tanlanmagan");
  const zone = h("div", { class: "dropzone" },
    h("span", { class: "dropzone-icon" }, icon("upload")),
    h("span", { class: "dropzone-text" },
      h("strong", {}, "Faylni shu yerga tashlang yoki ", h("u", {}, "tanlang")),
      name),
    input,
  );
  const show = () => {
    const file = input.files?.[0];
    zone.classList.toggle("has-file", Boolean(file));
    name.textContent = file ? `${file.name} · ${fileSize(file.size)}` : "Fayl tanlanmagan";
  };
  input.addEventListener("change", show);
  input.addEventListener("dragenter", () => zone.classList.add("is-drag"));
  for (const type of ["dragleave", "drop"]) input.addEventListener(type, () => zone.classList.remove("is-drag"));
  return zone;
}

/** A circular progress mark (0..100). */
export function ring(percent, size = 60, label = `${percent}%`) {
  const stroke = 7;
  const r = (size - stroke) / 2;
  const length = 2 * Math.PI * r;
  const done = Math.max(0, Math.min(100, Number(percent) || 0)) / 100;
  return svg("svg", { class: "ring", width: size, height: size, viewBox: `0 0 ${size} ${size}`, role: "img", "aria-label": label },
    svg("circle", { class: "ring-track", cx: size / 2, cy: size / 2, r, fill: "none", "stroke-width": stroke }),
    svg("circle", { class: "ring-value", cx: size / 2, cy: size / 2, r, fill: "none", "stroke-width": stroke,
                    "stroke-dasharray": length.toFixed(2), "stroke-dashoffset": (length * (1 - done)).toFixed(2),
                    transform: `rotate(-90 ${size / 2} ${size / 2})` }),
  );
}

/** Horizontal bars, one per item: [{label, value, text}] — widths relative to the largest value. */
export function hbars(items) {
  const max = Math.max(...items.map((i) => i.value), 0);
  return h("ul", { class: "hbars" }, items.map((item, index) => h("li", {},
    h("div", { class: "hbar-head" },
      h("span", {}, h("span", { class: `hbar-swatch tone-${(index % 6) + 1}` }), item.label),
      h("strong", {}, item.text)),
    h("div", { class: "hbar-track" },
      setWidth(h("span", { class: `hbar-fill tone-${(index % 6) + 1}` }), max > 0 ? (item.value / max) * 100 : 0)),
  )));
}

/** A small column chart: [{label, value, text}], heights relative to the largest value. Pure SVG, no library. */
export function columnChart(items, { height = 160, title = "" } = {}) {
  const width = Math.max(items.length * 64, 520);   // a wide viewBox keeps the labels small in a narrow card
  const top = 22, bottom = 26, plot = height - top - bottom;
  const max = Math.max(...items.map((i) => i.value), 0) || 1;
  const step = width / items.length;
  const bar = Math.min(36, step * 0.55);
  return svg("svg", { class: "chart", viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": title },
    [0, 0.5, 1].map((f) => svg("line", { class: "grid-line", x1: 0, x2: width, y1: top + plot * (1 - f), y2: top + plot * (1 - f) })),
    items.map((item, i) => {
      const barHeight = Math.max(item.value > 0 ? 2 : 0, (item.value / max) * plot);
      const x = i * step + (step - bar) / 2;
      return svg("g", {},
        svg("rect", { class: "bar", x, y: top + plot - barHeight, width: bar, height: barHeight, rx: 4 },
          svg("title", {}, `${item.label}: ${item.text}`)),
        svg("text", { class: "bar-label", x: x + bar / 2, y: top + plot - barHeight - 6, "text-anchor": "middle" }, item.short ?? ""),
        svg("text", { x: x + bar / 2, y: height - 8, "text-anchor": "middle" }, item.label),
      );
    }),
  );
}
