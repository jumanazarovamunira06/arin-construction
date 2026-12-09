// The construction-site part of an application, shared by registration, a new site and a fixed rejected one
// (backend/sites/application.py keeps the same fields and rules in one place). Field names are the API's names,
// so server errors map straight onto inputs.
import { REGIONS, SITE_TYPES } from "./choices.js";
import { h } from "./dom.js";
import { fileDrop } from "./ui.js";

// Same rules as backend/core/validators.py: ordinary documents vs. project drawings.
export const FILE_RULES = {
  document: { maxBytes: 10 * 1024 * 1024, extensions: [".pdf", ".jpg", ".jpeg", ".png"],
    hint: "PDF, JPG yoki PNG, 10 MB gacha", typeError: "Faqat PDF, JPG yoki PNG fayl yuklash mumkin." },
  project: { maxBytes: 50 * 1024 * 1024, extensions: [".pdf"],
    hint: "Bitta PDF fayl, 50 MB gacha", typeError: "Faqat PDF fayl yuklash mumkin." },
};
export const today = () => new Date().toISOString().slice(0, 10);

export const SITE_FIELDS = [
  { name: "site_name", label: "Ob'ekt nomi" },
  { name: "site_type", label: "Ob'ekt turi", options: SITE_TYPES },
  { name: "site_region", label: "Viloyat", options: REGIONS },
  { name: "site_district", label: "Tuman" },
  { name: "site_address", label: "Manzil", wide: true },
  { name: "site_latitude", label: "Kenglik (latitude)", type: "number", step: "any", min: 37.1, max: 45.6,
    placeholder: "41.311081", hint: "Hujjatdagi koordinata, 37.1 – 45.6" },
  { name: "site_longitude", label: "Uzunlik (longitude)", type: "number", step: "any", min: 55.9, max: 73.2,
    placeholder: "69.240562", hint: "55.9 – 73.2" },
  { name: "site_cadastral_number", label: "Kadastr raqami" },
  { name: "site_cadastral_document", label: "Kadastr hujjati", type: "file" },
  { name: "site_permit_number", label: "Qurilish ruxsatnomasi raqami" },
  { name: "site_permit_date", label: "Ruxsatnoma sanasi", type: "date", max: today },
  { name: "site_permit_document", label: "Ruxsatnoma hujjati", type: "file", wide: true },
  { name: "site_project_document", label: "Loyiha chizmalari", type: "file", files: "project", optional: true,
    wide: true },
  { name: "site_floors", label: "Qavatlar soni", type: "number", min: 1, max: 200, step: 1 },
  { name: "site_total_area_m2", label: "Umumiy maydon, m²", type: "number", min: 0.01, step: "0.01" },
  { name: "site_start_date", label: "Boshlanish sanasi", type: "date" },
  { name: "site_deadline", label: "Tugash muddati", type: "date" },
  { name: "site_budget_usd", label: "Budjet, $", type: "number", min: 0.01, step: "0.01" },
];

export const DEADLINE_AFTER_START = "Tugash muddati boshlanish sanasidan keyin bo'lishi kerak.";

/** The deadline must come after the start (as ConstructionSite.clean()), checked in the browser too, so "Keyingi"
 *  stops on step 2 instead of the server refusing the whole form at the end. Returns the check, to run it now. */
export function watchSiteDates(inputs) {
  const start = inputs.site_start_date.input;
  const deadline = inputs.site_deadline.input;
  const sync = () => deadline.setCustomValidity(
    start.value && deadline.value && deadline.value <= start.value ? DEADLINE_AFTER_START : "");
  for (const input of [start, deadline]) {
    input.addEventListener("input", sync);
    input.addEventListener("change", sync);
  }
  return sync;
}

export function checkFile(input, rules) {
  const file = input.files[0];
  let problem = "";
  if (file) {
    const name = file.name.toLowerCase();
    if (!rules.extensions.some((ext) => name.endsWith(ext))) problem = rules.typeError;
    else if (file.size > rules.maxBytes) problem = `Fayl hajmi ${rules.maxBytes / (1024 * 1024)} MB dan oshmasligi kerak.`;
    else if (file.size === 0) problem = "Fayl bo'sh.";
  }
  input.setCustomValidity(problem);
}

/** One labelled input with its hint and error line; registers {input, wrapper, error} in inputs[spec.name].
 *  prefix: id prefix, so two forms never share ids. */
export function buildField(spec, inputs, prefix = "reg") {
  const id = `${prefix}-${spec.name}`;
  const required = !spec.optional;
  const rules = FILE_RULES[spec.files || "document"];
  let input;
  if (spec.options) {
    input = h("select", { id, name: spec.name, required },
      h("option", { value: "" }, "— tanlang —"),
      spec.options.map(([value, label]) => h("option", { value }, label)));
  } else {
    input = h("input", {
      id, name: spec.name, type: spec.type || "text", required,
      pattern: spec.pattern, inputmode: spec.inputmode, maxlength: spec.maxlength, minlength: spec.minlength,
      placeholder: spec.placeholder, title: spec.title, autocomplete: spec.autocomplete,
      min: typeof spec.min === "function" ? spec.min() : spec.min,
      max: typeof spec.max === "function" ? spec.max() : spec.max, step: spec.step,
      accept: spec.type === "file" ? rules.extensions.join(",") : null,
    });
    if (spec.type === "file") input.addEventListener("change", () => checkFile(input, rules));
  }
  const error = h("div", { class: "field-error", id: `${id}-error`, hidden: true });
  const wrapper = h("div", { class: `field${spec.wide ? " field-wide" : ""}` },
    h("label", { for: id }, spec.label, spec.optional ? h("span", { class: "optional" }, " (ixtiyoriy)") : null),
    spec.type === "file" ? fileDrop(input) : input,
    spec.type === "file" ? h("div", { class: "field-hint" }, rules.hint) : null,
    spec.hint ? h("div", { class: "field-hint" }, spec.hint) : null,
    error,
  );
  input.addEventListener("input", () => clearFieldError(inputs[spec.name]));
  inputs[spec.name] = { input, wrapper, error };
  return wrapper;
}

export function clearFieldError(entry) {
  entry.wrapper.classList.remove("has-error");
  entry.error.hidden = true;
  entry.error.textContent = "";
}

export function showFieldError(entry, messages) {
  entry.wrapper.classList.add("has-error");
  entry.error.textContent = messages.join(" ");
  entry.error.hidden = false;
}
