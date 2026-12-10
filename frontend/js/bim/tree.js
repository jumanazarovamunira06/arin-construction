// The model tree (Faza 19): building -> storeys -> kinds of element -> elements, built from the elements the viewer
// actually drew (so the tree and the 3D view can never disagree). Storey names come from the IFC file (the server
// read them, BimModel.storeys); element names are read from the file when their group is first opened.
//
// Each storey and kind has a checkbox (shown / hidden by the user) and "Faqat shu" (isolate); an element row
// selects the element. The 3D view selects back through reveal().
import { h } from "../dom.js";
import { elementName, kindLabel } from "./ifc-data.js";

/**
 * viewer: bim/engine.js; storeys: BimModel.storeys (lowest first); actions: {select(id), changed(), group(label,
 * ids), statusOf(id)} — changed() is called after the tree changed what is visible; group() opens a kind's status
 * (Faza 20); statusOf(id) gives the element's status (or null) for the dot on its row.
 */
export function modelTree(viewer, buildingName, storeys, actions) {
  const groups = [];                                     // {ids, box, node} of every storey and kind node
  const rows = new Map();                                // element id -> its row (only rendered ones)
  const openers = new Map();                             // element id -> opens its storey and kind nodes
  const kindOpeners = new Map();                         // element id -> opens its kind node (once the storey is filled)

  const setHidden = (ids, hide) => {
    const hidden = new Set(viewer.state.hidden);
    for (const id of ids) hide ? hidden.add(id) : hidden.delete(id);
    viewer.update({ hidden });
    actions.changed();
  };
  const group = (label, ids, className, fill, statusLabel = null) => {
    const box = h("input", { type: "checkbox", checked: true, "aria-label": `${label}: ko'rsatish` });
    box.addEventListener("change", () => setHidden(ids, !box.checked));
    const isolate = h("button", { class: "btn btn-ghost btn-small bim-tree-only", type: "button",
                                  title: "Faqat shuni ko'rsatish" }, "Faqat shu");
    isolate.addEventListener("click", (event) => {
      event.preventDefault();                            // inside <summary>: do not open or close the node
      viewer.update({ isolated: new Set(ids) });
      viewer.fit(ids);
      actions.changed();
    });
    box.addEventListener("click", (event) => event.stopPropagation());
    let status = null;
    if (statusLabel && actions.group) {             // no group actions on an old version (21.5)
      status = h("button", { class: "btn btn-ghost btn-small bim-tree-only", type: "button",
                             title: "Guruh holati va amallari" }, "Holat");
      status.addEventListener("click", (event) => { event.preventDefault(); actions.group(statusLabel, ids); });
    }
    const body = h("div", { class: "bim-tree-children" });
    const node = h("details", { class: `bim-tree-node ${className}` },
      h("summary", {}, box, h("span", { class: "bim-tree-label" }, label),
        h("span", { class: "bim-tree-count" }, String(ids.length)), isolate, status),
      body);
    let filled = false;
    const open = () => {
      if (!filled) { filled = true; fill(body); }
      node.open = true;
    };
    node.addEventListener("toggle", () => { if (node.open && !filled) { filled = true; fill(body); } });
    groups.push({ ids, box, node });
    return { node, open };
  };

  const elementRow = (id) => {
    const name = elementName(viewer, id);
    const row = h("button", { class: "bim-tree-element", type: "button", "data-id": String(id) },
      name ?? `#${id}`);
    row.addEventListener("click", () => actions.select(id));
    row.dataset.status = actions.statusOf(id) ?? "none";
    rows.set(id, row);
    return row;
  };

  const all = [...viewer.elements.values()];
  const storeyNodes = storeys.map((storey, index) => {
    const number = index + 1;
    const onStorey = all.filter((e) => e.floor === number);
    if (!onStorey.length) return null;
    const kinds = new Map();
    for (const e of onStorey) {
      const kind = kindLabel(e.type);
      if (!kinds.has(kind)) kinds.set(kind, []);
      kinds.get(kind).push(e.id);
    }
    let storeyOpen = null;
    const storeyGroup = group(storey.name || `${number}-qavat`, onStorey.map((e) => e.id), "bim-tree-storey", (body) => {
      for (const [kind, ids] of [...kinds].sort(([a], [b]) => a.localeCompare(b))) {
        const kindGroup = group(kind, ids, "bim-tree-kind", (inner) => inner.append(...ids.map(elementRow)),
                                `${storey.name || `${number}-qavat`} · ${kind}`);
        for (const id of ids) kindOpeners.set(id, kindGroup.open);
        body.append(kindGroup.node);
      }
    });
    storeyOpen = storeyGroup.open;
    for (const e of onStorey) openers.set(e.id, () => { storeyOpen(); kindOpeners.get(e.id)(); });
    return storeyGroup.node;
  });

  const root = h("div", { class: "bim-tree" },
    h("p", { class: "bim-tree-building" }, buildingName),
    ...storeyNodes.filter(Boolean));

  return {
    element: root,
    /** Shows the checkboxes and rows as the viewer now stands (after any visibility change). */
    refresh() {
      const hidden = viewer.state.hidden;
      for (const { ids, box } of groups) {
        const shown = ids.filter((id) => !hidden.has(id)).length;
        box.checked = shown > 0;
        box.indeterminate = shown > 0 && shown < ids.length;
      }
      for (const [id, row] of rows) {
        row.classList.toggle("is-hidden", !viewer.isVisible(id));
        row.dataset.status = actions.statusOf(id) ?? "none";
      }
    },
    /** Opens the element's storey and kind, marks its row and scrolls it into view; null clears the mark. */
    reveal(id) {
      for (const row of rows.values()) row.removeAttribute("aria-current");
      if (!id) return;
      openers.get(id)?.();
      const row = rows.get(id);
      if (!row) return;
      row.setAttribute("aria-current", "true");
      row.scrollIntoView({ block: "nearest" });
    },
  };
}
