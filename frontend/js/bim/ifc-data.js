// What the IFC file says about an element (Faza 19): its identity, property sets, base quantities and materials,
// read on demand with web-ifc from the model the viewer already has open. Only what the file holds is returned —
// a missing value stays missing (the inspector writes "Mavjud emas"), nothing is guessed or computed here.
// The one computed figure, the element's bounding box, is labelled as such by the inspector.
import { BIM_CATEGORIES } from "../choices.js";

const CATEGORY_OF = { IFCWALL: "wall", IFCWALLSTANDARDCASE: "wall", IFCCOLUMN: "column", IFCBEAM: "beam", IFCSLAB: "slab",
                      IFCDOOR: "door", IFCWINDOW: "window", IFCSTAIR: "stair", IFCSTAIRFLIGHT: "stair", IFCRAILING: "railing",
                      IFCROOF: "roof", IFCPLATE: "plate", IFCMEMBER: "member", IFCCOVERING: "covering", IFCFOOTING: "footing" };
const CATEGORY_LABEL = Object.fromEntries(BIM_CATEGORIES);
const PREFIXES = { MILLI: "m", CENTI: "c", DECI: "d", KILO: "k" };
const UNIT_NAMES = { METRE: "m", SQUARE_METRE: "m²", CUBIC_METRE: "m³", GRAM: "g", SECOND: "s" };
const QUANTITY_UNIT = { IFCQUANTITYLENGTH: "LENGTHUNIT", IFCQUANTITYAREA: "AREAUNIT", IFCQUANTITYVOLUME: "VOLUMEUNIT",
                        IFCQUANTITYWEIGHT: "MASSUNIT", IFCQUANTITYTIME: "TIMEUNIT" };

/** "IFCWALL" -> "devor"; a type ARIN has no word for keeps its IFC name ("IFCPILE" -> "pile"). */
export function kindLabel(type) {
  const category = CATEGORY_OF[type.toUpperCase()];
  return category ? CATEGORY_LABEL[category] : type.toUpperCase().replace(/^IFC/, "").toLowerCase();
}

const text = (attr) => (attr?.value === undefined || attr?.value === null || attr.value === "" ? null : String(attr.value));

/** The file's SI units, e.g. {LENGTHUNIT: "m", AREAUNIT: "m²"}; a unit the file does not declare is absent. */
function units(viewer) {
  viewer.cache.units ??= (() => {
    const { ifcApi, modelId, ifc } = viewer;
    const found = {};
    const ids = ifcApi.GetLineIDsWithType(modelId, ifc.IFCSIUNIT);
    for (let i = 0; i < ids.size(); i++) {
      const unit = ifcApi.GetLine(modelId, ids.get(i));
      const name = UNIT_NAMES[unit.Name?.value];
      if (!name) continue;
      const prefix = unit.Prefix?.value ? PREFIXES[unit.Prefix.value] : "";
      if (prefix !== undefined) found[unit.UnitType.value] = prefix + name;
    }
    return found;
  })();
  return viewer.cache.units;
}

/** A property value as the user reads it: booleans in Uzbek, numbers without float noise. */
export function formatValue(value) {
  if (value === true || value === "T") return "Ha";
  if (value === false || value === "F") return "Yo'q";
  if (value === "UNKNOWN" || value === "U") return "Noma'lum";
  if (typeof value === "number") return String(Number(value.toFixed(4)));
  return String(value);
}

function propertyValue(prop) {
  if (prop.NominalValue) return formatValue(prop.NominalValue.value);
  for (const list of [prop.EnumerationValues, prop.ListValues]) {
    if (Array.isArray(list) && list.length) return list.map((v) => formatValue(v.value)).join(", ");
  }
  if (prop.LowerBoundValue || prop.UpperBoundValue) {
    return `${prop.LowerBoundValue ? formatValue(prop.LowerBoundValue.value) : "…"} – `
      + `${prop.UpperBoundValue ? formatValue(prop.UpperBoundValue.value) : "…"}`;
  }
  return null;
}

/** Every IfcMaterial name under a (recursively read) material definition: layers, profiles, constituents. */
function materialNames(definition, ifc, found = new Set(), depth = 0) {
  if (!definition || typeof definition !== "object" || depth > 8) return found;
  if (Array.isArray(definition)) {
    for (const item of definition) materialNames(item, ifc, found, depth + 1);
    return found;
  }
  if (definition.type === ifc.IFCMATERIAL && text(definition.Name)) found.add(text(definition.Name));
  for (const [key, value] of Object.entries(definition)) {
    if (key !== "type" && typeof value === "object") materialNames(value, ifc, found, depth + 1);
  }
  return found;
}

/** Everything the file says about one element. */
export async function elementData(viewer, id) {
  const { ifcApi, modelId, ifc } = viewer;
  const line = ifcApi.GetLine(modelId, id);
  // getPropertySets(..., includeTypeProperties = true) returns nothing for the element itself in this web-ifc
  // version, so the element's own sets and its type's (IfcWallType...) sets are read separately.
  const own = await ifcApi.properties.getPropertySets(modelId, id, true);
  const types = await ifcApi.properties.getTypeProperties(modelId, id, true);
  const fromType = types.flatMap((type) => (type.HasPropertySets ?? []).filter((set) => set && typeof set === "object"));
  const unitOf = units(viewer);
  const psets = [], quantities = [];
  for (const set of [...own, ...fromType]) {
    const name = (text(set.Name) ?? "Nomsiz to'plam") + (fromType.includes(set) ? " (tur)" : "");
    if (set.type === ifc.IFCELEMENTQUANTITY) {
      for (const q of set.Quantities ?? []) {
        const kind = ifcApi.GetNameFromTypeCode(q.type).toUpperCase();
        const key = Object.keys(q).find((k) => k.endsWith("Value") && typeof q[k]?.value === "number");
        if (!key) continue;
        quantities.push({ set: name, name: text(q.Name) ?? "—", value: formatValue(q[key].value),
                          unit: unitOf[QUANTITY_UNIT[kind]] ?? "" });
      }
    } else if (set.HasProperties) {
      psets.push({ name, props: set.HasProperties.map((p) => ({ name: text(p.Name) ?? "—", value: propertyValue(p) })) });
    }
  }
  const materials = [...materialNames(await ifcApi.properties.getMaterialsProperties(modelId, id, true), ifc)];
  return {
    type: ifcApi.GetNameFromTypeCode(line.type),
    globalId: text(line.GlobalId), name: text(line.Name), description: text(line.Description),
    objectType: text(line.ObjectType), tag: text(line.Tag),
    psets, quantities, materials, lengthUnit: unitOf.LENGTHUNIT ?? "",
  };
}

/** The element's own name (Name attribute), or null: the model tree lists elements by it. */
export function elementName(viewer, id) {
  return text(viewer.ifcApi.GetLine(viewer.modelId, id)?.Name);
}

/**
 * The drawn elements the file marks exterior: a property set (usually Pset_*Common) holding IsExternal = true.
 * `declared` is false when no element says IsExternal at all — then "exterior" cannot be known from this file.
 */
export function exteriorElements(viewer) {
  viewer.cache.exterior ??= (() => {
    const { ifcApi, modelId, ifc } = viewer;
    const external = new Set();
    let declared = false;
    const verdict = new Map();                           // property set id -> true / false / null (not stated)
    const rels = ifcApi.GetLineIDsWithType(modelId, ifc.IFCRELDEFINESBYPROPERTIES);
    for (let i = 0; i < rels.size(); i++) {
      const rel = ifcApi.GetLine(modelId, rels.get(i));
      const setId = rel.RelatingPropertyDefinition?.value;
      if (!verdict.has(setId)) {
        const set = ifcApi.GetLine(modelId, setId);
        let says = null;
        if (set?.type === ifc.IFCPROPERTYSET) {
          for (const ref of set.HasProperties ?? []) {
            const prop = ifcApi.GetLine(modelId, ref.value);
            if (text(prop?.Name) === "IsExternal" && prop.NominalValue) says = prop.NominalValue.value === true
              || prop.NominalValue.value === "T";
          }
        }
        verdict.set(setId, says);
      }
      const says = verdict.get(setId);
      if (says === null) continue;
      declared = true;
      if (says) for (const ref of rel.RelatedObjects ?? []) if (viewer.elements.has(ref.value)) external.add(ref.value);
    }
    return { ids: external, declared };
  })();
  return viewer.cache.exterior;
}
