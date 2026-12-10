// Option lists for forms. Values must match the backend choices
// (companies.models.Company.LegalForm, sites.models.ConstructionSite.SiteType / Region, Worker.Trade);
// the server rejects anything else, so a mismatch shows up as a form error, never as bad data.

export const LEGAL_FORMS = [
  ["llc", "MChJ — mas'uliyati cheklangan jamiyat"],
  ["jsc", "AJ — aksiyadorlik jamiyati"],
  ["pe", "XK — xususiy korxona"],
  ["sole", "YaTT — yakka tartibdagi tadbirkor"],
];

export const SITE_TYPES = [
  ["residential", "Turar-joy"],
  ["commercial", "Savdo"],
  ["social", "Ijtimoiy"],
  ["industrial", "Sanoat"],
];

export const REGIONS = [
  ["tashkent_city", "Toshkent shahri"],
  ["tashkent", "Toshkent viloyati"],
  ["andijan", "Andijon"],
  ["namangan", "Namangan"],
  ["fergana", "Farg'ona"],
  ["samarkand", "Samarqand"],
  ["jizzakh", "Jizzax"],
  ["syrdarya", "Sirdaryo"],
  ["bukhara", "Buxoro"],
  ["navoi", "Navoiy"],
  ["kashkadarya", "Qashqadaryo"],
  ["surkhandarya", "Surxondaryo"],
  ["khorezm", "Xorazm"],
  ["karakalpakstan", "Qoraqalpog'iston"],
];

export const STATUS_LABELS = {
  pending: "Tekshiruvda",
  approved: "Tasdiqlangan",
  rejected: "Rad etilgan",
};

export function labelOf(list, value) {
  return list.find(([v]) => v === value)?.[1] ?? value;
}

// management.models.Worker.Trade
export const WORKER_TRADES = [
  ["concrete", "Betonchi"],
  ["rebar", "Armaturachi"],
  ["welder", "Payvandchi"],
  ["crane_operator", "Kran operatori"],
  ["electrician", "Elektrik"],
  ["mason", "G'isht teruvchi"],
  ["helper", "Yordamchi ishchi"],
  ["other", "Boshqa"],
];

// management.models.Material.Unit
export const MATERIAL_UNITS = [
  ["t", "t"],
  ["kg", "kg"],
  ["m3", "m³"],
  ["m2", "m²"],
  ["m", "m"],
  ["piece", "dona"],
  ["thousand", "ming dona"],
  ["litre", "litr"],
];

// management.ifc.CATEGORIES — element kinds counted per storey of a BIM model
// 4D floor statuses in legend order (management.models.Floor.Status)
export const FLOOR_STATUSES = [["plan", "Reja"], ["active", "Jarayonda"], ["stopped", "To'xtatilgan"], ["done", "Qabul qilingan"]];

/** A BIM element's status (Faza 20), the same values as BimElement.Status on the server. */
export const BIM_ELEMENT_STATUSES = [["not_started", "Boshlanmagan"], ["in_progress", "Jarayonda"],
  ["under_review", "Tekshiruvda"], ["completed", "Tugagan"], ["rejected", "Rad etilgan"]];

export const BIM_CATEGORIES = [
  ["wall", "devor"],
  ["column", "ustun"],
  ["beam", "to'sin"],
  ["slab", "plita"],
  ["door", "eshik"],
  ["window", "deraza"],
  ["stair", "zina"],
  ["railing", "panjara"],
  ["roof", "tom"],
  ["ramp", "pandus"],
  ["plate", "plastina"],
  ["member", "karkas elementi"],
  ["covering", "qoplama"],
  ["curtain_wall", "vitraj devor"],
  ["footing", "poydevor"],
  ["pile", "qoziq"],
  ["other", "boshqa"],
];

/** {"wall": 12, "column": 8} -> "12 devor, 8 ustun" in the BIM_CATEGORIES order; "" when empty. */
export function elementsText(elements = {}) {
  return BIM_CATEGORIES.filter(([key]) => elements[key]).map(([key, label]) => `${elements[key]} ${label}`).join(", ");
}
