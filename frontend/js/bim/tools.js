// The BIM viewer's engineering tools (Faza 19): exploded view, section planes and point-to-point measurement.
// Each works on a viewer from bim/engine.js. web-ifc gives the scene Y up, in metres.

// Within one floor, the exploded view lifts the parts in this order (others after them): what holds the rest first.
const LAYER_ORDER = ["IFCFOOTING", "IFCSLAB", "IFCWALL", "IFCWALLSTANDARDCASE", "IFCCOLUMN", "IFCBEAM"];

/** The box around every element as it stands now (the exploded view moves them). */
function currentBox(viewer) {
  const box = new viewer.THREE.Box3();
  for (const part of viewer.meshes) box.expandByObject(part);
  return box;
}

/**
 * Exploded view. amount 0..1 (0 = the IFC placement, exactly); byLayer also separates the kinds of element
 * inside each floor (slab, walls, columns, beams...). Floors move up the vertical axis only.
 * Returns the model's height as it now stands, in metres.
 */
export function explode(viewer, amount, byLayer) {
  const { THREE, elements, modelBox } = viewer;
  const floors = Math.max(...[...elements.values()].map((e) => e.floor));
  const storeyHeight = (modelBox.max.y - modelBox.min.y) / floors;
  const layers = [...new Set([...elements.values()].map((e) => e.type))]
    .sort((a, b) => (LAYER_ORDER.indexOf(a) + 1 || 99) - (LAYER_ORDER.indexOf(b) + 1 || 99));
  const lift = new THREE.Matrix4();
  for (const e of elements.values()) {
    const step = byLayer ? (e.floor - 1) * layers.length + layers.indexOf(e.type) : e.floor - 1;
    const dy = amount * step * storeyHeight * (byLayer ? 0.9 : 1.5);
    lift.makeTranslation(0, dy, 0);
    for (const part of e.parts) part.matrix.copy(part.userData.base).premultiply(lift);
  }
  viewer.scene.updateMatrixWorld(true);
  viewer.render();
  const box = currentBox(viewer);
  return box.max.y - box.min.y;
}

/**
 * Section plane. axis: "" (none) | "y" (horizontal: keeps what is below) | "x" | "z" (vertical: keeps what is
 * before); position 0..1 across the model. Returns the plane's place in metres, or null.
 */
export function section(viewer, axis, position) {
  if (!axis) { viewer.clip([]); return null; }
  const { THREE } = viewer;
  const box = currentBox(viewer);
  const at = box.min[axis] + (box.max[axis] - box.min[axis]) * position;
  const normal = new THREE.Vector3(axis === "x" ? -1 : 0, axis === "y" ? -1 : 0, axis === "z" ? -1 : 0);
  viewer.clip([new THREE.Plane(normal, at)]);
  return at;
}

/**
 * Point-to-point measurement: every two picked surface points make one measured line, drawn over the model
 * with its length. labels: an element over the canvas that holds the length labels.
 */
export function measurer(viewer, labels) {
  const { THREE } = viewer;
  const lineMaterial = new THREE.LineBasicMaterial({ color: 0x111827, depthTest: false });
  const pointMaterial = new THREE.MeshBasicMaterial({ color: 0x111827, depthTest: false });
  const pointGeometry = new THREE.SphereGeometry(viewer.radius / 250, 12, 8);
  const done = [];                                       // {from, to, line, dots, label}
  let pending = null;                                    // {point, dot}: the first point of the next line

  const dot = (point) => {
    const mesh = new THREE.Mesh(pointGeometry, pointMaterial);
    mesh.position.copy(point);
    mesh.renderOrder = 10;
    viewer.overlay.add(mesh);
    viewer.overlay.updateMatrixWorld(true);
    return mesh;
  };
  const place = () => {
    const width = viewer.canvas.clientWidth, height = viewer.canvas.clientHeight;
    for (const m of done) {
      const mid = m.from.clone().add(m.to).multiplyScalar(0.5).project(viewer.camera);
      m.label.hidden = mid.z > 1;                        // behind the camera
      m.label.style.transform = `translate(${((mid.x + 1) / 2) * width}px, ${((1 - mid.y) / 2) * height}px) translate(-50%, -50%)`;
    }
  };
  viewer.afterRender.add(place);

  return {
    get count() { return done.length; },
    /** Adds a picked point; returns the finished distance in metres, or null after the first point. */
    add(point) {
      if (!pending) {
        pending = { point, dot: dot(point) };
        viewer.render();
        return null;
      }
      const from = pending.point, to = point;
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([from, to]), lineMaterial);
      line.renderOrder = 10;
      viewer.overlay.add(line);
      const distance = from.distanceTo(to);
      const label = document.createElement("span");
      label.className = "bim-measure-label";
      label.textContent = `${distance.toFixed(3)} m`;
      labels.append(label);
      done.push({ from, to, line, dots: [pending.dot, dot(to)], label });
      pending = null;
      viewer.render();
      return distance;
    },
    clear() {
      for (const m of done) {
        viewer.overlay.remove(m.line, ...m.dots);
        m.line.geometry.dispose();
        m.label.remove();
      }
      if (pending) viewer.overlay.remove(pending.dot);
      done.length = 0;
      pending = null;
      viewer.render();
    },
    dispose() {
      this.clear();
      viewer.afterRender.delete(place);
      lineMaterial.dispose();
      pointMaterial.dispose();
      pointGeometry.dispose();
    },
  };
}
