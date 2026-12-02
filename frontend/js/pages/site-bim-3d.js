// BIM tab: the building as an isometric SVG drawing, one box per floor, coloured by its 4D status.
// No 3D library: a floor is three polygons (left, right, top faces); upper floors are drawn later and cover the
// lower ones' tops. Colours come only from CSS classes (floor-<status>), because the CSP forbids inline styles.
import { elementsText, FLOOR_STATUSES } from "../choices.js";
import { h, svg } from "../dom.js";

const COS30 = Math.cos(Math.PI / 6);
const WIDTH = 130;                 // footprint along the right axis
const DEPTH = 80;                  // footprint along the left axis
const TOTAL_HEIGHT = 360;          // the building's height when every floor gets the same share...
const FLOOR_MAX = 22, FLOOR_MIN = 3;   // ...within these limits (1 floor is not a tower, 200 floors stay visible)
const PAD = 10, LABEL_ROOM = 34;

/** For a building `height` units tall: z -> corners of the floor outline lifted by z (front, right, back, left). */
function cornersFor(height) {
  const rx = WIDTH * COS30, ry = WIDTH / 2, lx = DEPTH * COS30, ly = DEPTH / 2;
  return (z) => {
    const fx = PAD + lx, fy = PAD + ry + ly + height - z;
    return { front: [fx, fy], right: [fx + rx, fy - ry], back: [fx + rx - lx, fy - ry - ly], left: [fx - lx, fy - ly] };
  };
}

const points = (...pts) => pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");

/** Which floors get a number next to them: all when there is room, else the 1st, the top and every 5th. */
function labelled(number, count, floorHeight) {
  return floorHeight >= 12 || number === 1 || number === count || number % 5 === 0;
}

function floorTitle(f) {
  return f.status === "active" ? `${f.number}-qavat: ${f.status_label}, ${f.progress}%` : `${f.number}-qavat: ${f.status_label}`;
}

function drawing(floors, onSelect) {
  const count = floors.length;
  const floorHeight = Math.min(FLOOR_MAX, Math.max(FLOOR_MIN, TOTAL_HEIGHT / count));
  const buildingHeight = floorHeight * count;
  const at = cornersFor(buildingHeight);
  const width = PAD * 2 + (WIDTH + DEPTH) * COS30 + LABEL_ROOM;
  const height = PAD * 2 + (WIDTH + DEPTH) / 2 + buildingHeight;

  const boxes = floors.map((f, i) => {
    const low = at(i * floorHeight), high = at((i + 1) * floorHeight);
    const box = svg("g", { class: `iso-floor floor-${f.status}`, "data-number": String(f.number), tabindex: "0",
                           role: "button", "aria-pressed": "false", "aria-label": floorTitle(f) },
      svg("title", {}, floorTitle(f)),
      svg("polygon", { class: "iso-left", points: points(low.front, low.left, high.left, high.front) }),
      svg("polygon", { class: "iso-right", points: points(low.front, low.right, high.right, high.front) }),
      svg("polygon", { class: "iso-top", points: points(high.front, high.right, high.back, high.left) }),
      labelled(f.number, count, floorHeight)
        ? svg("text", { class: "iso-label", x: (low.right[0] + 6).toFixed(1),
                        y: ((low.right[1] + high.right[1]) / 2 + 4).toFixed(1) }, String(f.number))
        : null,
    );
    box.addEventListener("click", () => onSelect(f.number));
    box.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();     // Space would scroll the page
      onSelect(f.number);
    });
    return box;
  });
  return svg("svg", { class: "iso-building", viewBox: `0 0 ${width.toFixed(0)} ${height.toFixed(0)}`,
                      role: "group", "aria-label": `Bino: ${count} qavat. Qavatni tanlang.` }, ...boxes);
}

function details(floor) {
  if (!floor) return [h("p", { class: "muted" }, "Qavatni bosing (yoki Tab bilan tanlab, Enter): tafsilot shu yerda.")];
  const elements = elementsText(floor.bim?.elements);
  return [
    h("h3", {}, `${floor.number}-qavat `, h("span", { class: `badge floor-badge floor-${floor.status}` }, floor.status_label)),
    h("dl", { class: "facts" },
      h("dt", {}, "Bajarilgan"), h("dd", {}, `${floor.progress}%`),
      h("dt", {}, "Modeldagi nomi"), h("dd", {}, floor.bim?.name ?? "—"),
      h("dt", {}, "Elementlar"), h("dd", {}, elements || "element yo'q"),
    ),
    floor.status === "stopped" ? h("p", { class: "notice notice-error" }, floor.stop_reason) : null,
  ];
}

/** "3D ko'rinish" card for the floors of GET /api/sites/<id>/floors/ (each with its 4D status and model storey). */
export function building3dCard(floors) {
  const panel = h("div", { class: "iso-details", "aria-live": "polite" }, ...details(null));
  let picture;
  const select = (number) => {
    for (const box of picture.querySelectorAll(".iso-floor")) {
      box.setAttribute("aria-pressed", String(box.dataset.number === String(number)));
    }
    panel.replaceChildren(...details(floors.find((f) => f.number === number)).filter(Boolean));
  };
  picture = drawing(floors, select);
  return h("section", { class: "card bim-3d" },
    h("h2", {}, "3D ko'rinish"),
    h("ul", { class: "legend" }, ...FLOOR_STATUSES.map(([status, label]) =>
      h("li", {}, h("span", { class: `swatch floor-${status}` }), label))),
    h("div", { class: "iso-grid" }, h("div", { class: "iso-wrap" }, picture), panel),
  );
}
