// Inline SVG icons. Shapes are from Lucide (https://lucide.dev, ISC licence — see frontend/licenses/LUCIDE.txt),
// copied into the project so the app needs no CDN. Each icon is a list of SVG children: a string is a path's "d",
// an array is [tag, attributes].
import { svg } from "./dom.js";

const ICONS = {
  layers: ["m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z",
           "m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65", "m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"],
  users: ["M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2", ["circle", { cx: 9, cy: 7, r: 4 }],
          "M22 21v-2a4 4 0 0 0-3-3.87", "M16 3.13a4 4 0 0 1 0 7.75"],
  calendarCheck: ["M8 2v4", "M16 2v4", ["rect", { width: 18, height: 18, x: 3, y: 4, rx: 2 }], "M3 10h18", "m9 16 2 2 4-4"],
  package: ["m7.5 4.27 9 5.15",
            "M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z",
            "m3.3 7 8.7 5 8.7-5", "M12 22V12"],
  wallet: ["M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1",
           "M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"],
  box: ["M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z",
        "m3.3 7 8.7 5 8.7-5", "M12 22V12"],
  truck: ["M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2", "M15 18H9",
          "M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14",
          ["circle", { cx: 17, cy: 18, r: 2 }], ["circle", { cx: 7, cy: 18, r: 2 }]],
  info: [["circle", { cx: 12, cy: 12, r: 10 }], "M12 16v-4", "M12 8h.01"],
  fileText: ["M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z", "M14 2v4a2 2 0 0 0 2 2h4",
             "M10 9H8", "M16 13H8", "M16 17H8"],
  banknote: [["rect", { width: 20, height: 12, x: 2, y: 6, rx: 2 }], ["circle", { cx: 12, cy: 12, r: 2 }], "M6 12h.01M18 12h.01"],
  logOut: ["M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4", "m16 17 5-5-5-5", "M21 12H9"],
  menu: ["M4 6h16", "M4 12h16", "M4 18h16"],
  x: ["M18 6 6 18", "m6 6 12 12"],
  alert: ["m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3", "M12 9v4", "M12 17h.01"],
  bell: ["M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9", "M10.3 21a1.94 1.94 0 0 0 3.4 0"],
  checkCircle: ["M22 11.08V12a10 10 0 1 1-5.93-9.14", "m9 11 3 3L22 4"],
  check: ["M20 6 9 17l-5-5"],
  clock: [["circle", { cx: 12, cy: 12, r: 10 }], "M12 6v6l4 2"],
  trendingUp: ["m22 7-8.5 8.5-5-5L2 17", "M16 7h6v6"],
  activity: ["M22 12h-4l-3 9L9 3l-3 9H2"],
  upload: ["M4 14.9A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.24", "M12 12v9", "m16 16-4-4-4 4"],
  building: ["M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z", "M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2",
             "M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2", "M10 6h4", "M10 10h4", "M10 14h4", "M10 18h4"],
  keyRound: ["M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z",
             ["circle", { cx: 16.5, cy: 7.5, r: 0.5, fill: "currentColor" }]],
  shieldCheck: ["M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z",
                "m9 12 2 2 4-4"],
  chart: ["M3 3v18h18", "M18 17V9", "M13 17V5", "M8 17v-3"],
  plus: ["M5 12h14", "M12 5v14"],
  chevronLeft: ["m15 18-6-6 6-6"],
  chevronRight: ["m9 18 6-6-6-6"],
  inbox: ["M22 12h-6l-2 3h-4l-2-3H2",
          "M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"],
  hardHat: ["M2 18a1 1 0 0 0 1 1h18a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1H3a1 1 0 0 0-1 1v2z", "M10 10V5a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v5",
            "M4 15v-3a6 6 0 0 1 6-6", "M14 6a6 6 0 0 1 6 6v3"],
  refresh: ["M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8", "M21 3v5h-5",
            "M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16", "M8 16H3v5"],
  arrowLeft: ["m12 19-7-7 7-7", "M19 12H5"],
  pieChart: ["M21.21 15.89A10 10 0 1 1 8 2.83", "M22 12A10 10 0 0 0 12 2v10z"],
};

/** An inline Lucide icon; aria-hidden because the text next to it already says what it means. */
export function icon(name, attrs = {}) {
  const shapes = ICONS[name] ?? [];
  return svg("svg", {
    viewBox: "0 0 24 24", width: 18, height: 18, fill: "none", stroke: "currentColor", "stroke-width": 2,
    "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", focusable: "false", ...attrs,
  }, shapes.map((s) => (typeof s === "string" ? svg("path", { d: s }) : svg(s[0], s[1]))));
}

/** The ARIN mark: a building whose floors go up, with a crane jib over the top. Own drawing, not from Lucide. */
export function logo(attrs = {}) {
  return svg("svg", { viewBox: "0 0 24 24", width: 20, height: 20, fill: "none", "aria-hidden": "true", focusable: "false", ...attrs },
    svg("path", { d: "M4 21h16", stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round" }),
    svg("rect", { x: 6, y: 16, width: 9, height: 3.2, rx: 0.8, fill: "currentColor" }),
    svg("rect", { x: 6, y: 11.6, width: 9, height: 3.2, rx: 0.8, fill: "currentColor", opacity: 0.8 }),
    svg("rect", { x: 6, y: 7.2, width: 9, height: 3.2, rx: 0.8, fill: "currentColor", opacity: 0.55 }),
    svg("path", { d: "M18 21V4M18 4H9M18 4l3 2.5M12 4v2.4", stroke: "currentColor", "stroke-width": 1.6,
                  "stroke-linecap": "round", "stroke-linejoin": "round" }),
  );
}

/** "Navro'z Qurilish" -> "NQ": the letters on an avatar circle. */
export function initials(name = "") {
  const all = String(name).replace(/["'“”«»]/g, "").split(/\s+/).filter(Boolean);
  const letters = all.filter((w) => /^\p{L}/u.test(w));   // "Sinov 13 Qurilish" -> SQ, not S1
  const words = letters.length ? letters : all;
  return (words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? "?").slice(0, 2)).toUpperCase();
}

/** A stable colour (0..4) for a name, so the same person always gets the same avatar colour. */
export function tone(name = "") {
  let sum = 0;
  for (const ch of String(name)) sum = (sum * 31 + ch.codePointAt(0)) % 9973;
  return sum % 5;
}
