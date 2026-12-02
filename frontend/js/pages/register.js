// Company registration: 3 steps, one multipart request to POST /api/auth/register/.
// Browser checks here are for convenience; the server validates everything again.
import { ApiError, publicPost } from "../api.js";
import { LEGAL_FORMS, REGIONS, SITE_TYPES } from "../choices.js";
import { h, mount } from "../dom.js";

// Same rules as backend/core/validators.py: ordinary documents vs. project drawings.
const FILE_RULES = {
  document: { maxBytes: 10 * 1024 * 1024, extensions: [".pdf", ".jpg", ".jpeg", ".png"],
    hint: "PDF, JPG yoki PNG, 10 MB gacha", typeError: "Faqat PDF, JPG yoki PNG fayl yuklash mumkin." },
  project: { maxBytes: 50 * 1024 * 1024, extensions: [".pdf"],
    hint: "Bitta PDF fayl, 50 MB gacha", typeError: "Faqat PDF fayl yuklash mumkin." },
};
const today = () => new Date().toISOString().slice(0, 10);

// Field names are exactly the API's field names, so server errors map straight onto inputs.
const STEPS = [
  {
    title: "Kompaniya",
    fields: [
      { name: "company_name", label: "Kompaniya nomi", autocomplete: "organization" },
      { name: "company_legal_form", label: "Tashkiliy shakli", options: LEGAL_FORMS },
      { name: "company_tin", label: "STIR", pattern: "\\d{9}", inputmode: "numeric", maxlength: 9,
        hint: "9 ta raqam", title: "STIR 9 ta raqamdan iborat bo'lishi kerak" },
      { name: "company_director_full_name", label: "Rahbarning F.I.Sh." },
      { name: "company_legal_address", label: "Yuridik manzil", wide: true, autocomplete: "street-address" },
      { name: "company_phone", label: "Telefon", type: "tel", pattern: "\\+998\\d{9}", placeholder: "+998901234567",
        title: "Telefon +998XXXXXXXXX formatida", autocomplete: "tel" },
      { name: "company_email", label: "Email", type: "email", autocomplete: "email" },
      { name: "company_registration_certificate", label: "Davlat ro'yxatidan o'tganlik guvohnomasi", type: "file", wide: true },
      { name: "company_license_number", label: "Litsenziya raqami", optional: true,
        hint: "Litsenziya bo'lsa: raqami va hujjati birga" },
      { name: "company_license_valid_until", label: "Litsenziya amal qilish muddati", type: "date", optional: true,
        min: today },
      { name: "company_license_document", label: "Litsenziya hujjati", type: "file", optional: true, wide: true },
    ],
  },
  {
    title: "Qurilish ob'ekti",
    fields: [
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
    ],
  },
  {
    title: "Kirish ma'lumotlari",
    fields: [
      { name: "username", label: "Foydalanuvchi nomi", autocomplete: "username", wide: true,
        hint: "Keyingi kirishlar uchun" },
      { name: "password", label: "Parol", type: "password", autocomplete: "new-password", minlength: 8,
        hint: "Kamida 8 belgi; juda oddiy yoki login'ga o'xshash bo'lmasin" },
      { name: "password_confirm", label: "Parolni takrorlang", type: "password", autocomplete: "new-password" },
    ],
  },
];

function checkFile(input, rules) {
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

// Licence is optional, but number and document go together, and the date only with them (as in Company.clean()).
function syncLicence(inputs) {
  const number = inputs.company_license_number.input;
  const doc = inputs.company_license_document.input;
  const date = inputs.company_license_valid_until.input;
  const hasNumber = number.value.trim() !== "";
  const hasDoc = doc.files.length > 0;
  number.setCustomValidity(hasDoc && !hasNumber ? "Litsenziya hujjati bilan birga uning raqami ham yozilsin." : "");
  checkFile(doc, FILE_RULES.document);   // a real file problem wins over the pairing rule
  if (hasNumber && !hasDoc) doc.setCustomValidity("Litsenziya raqami bilan birga uning hujjati ham yuklansin.");
  date.setCustomValidity(date.value && !hasNumber && !hasDoc
    ? "Amal qilish muddati faqat litsenziya bilan birga kiritiladi." : "");
}

function buildField(spec, inputs) {
  const id = `reg-${spec.name}`;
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
    input,
    spec.type === "file" ? h("div", { class: "field-hint" }, rules.hint) : null,
    spec.hint ? h("div", { class: "field-hint" }, spec.hint) : null,
    error,
  );
  input.addEventListener("input", () => clearFieldError(inputs[spec.name]));
  inputs[spec.name] = { input, wrapper, error };
  return wrapper;
}

function clearFieldError(entry) {
  entry.wrapper.classList.remove("has-error");
  entry.error.hidden = true;
  entry.error.textContent = "";
}

function showFieldError(entry, messages) {
  entry.wrapper.classList.add("has-error");
  entry.error.textContent = messages.join(" ");
  entry.error.hidden = false;
}

export function renderRegister(view) {
  const inputs = {};
  let current = 0;

  const topError = h("div", { class: "notice notice-error", role: "alert", hidden: true });
  const indicator = h("ol", { class: "steps" },
    STEPS.map((step, i) => h("li", { "data-step": i }, h("span", {}, i + 1), step.title)));
  const sections = STEPS.map((step) => h("fieldset", { class: "step" },
    h("legend", {}, step.title),
    h("div", { class: "grid-2" }, step.fields.map((spec) => buildField(spec, inputs))),
  ));

  const back = h("button", { type: "button", class: "btn btn-ghost", onclick: () => go(current - 1) }, "Orqaga");
  const next = h("button", { type: "button", class: "btn", onclick: () => validStep(current) && go(current + 1) }, "Keyingi");
  const submit = h("button", { type: "submit", class: "btn" }, "Arizani yuborish");

  const confirm = inputs.password_confirm.input;
  const syncConfirm = () => confirm.setCustomValidity(
    confirm.value && confirm.value !== inputs.password.input.value ? "Parollar bir xil emas." : "");
  confirm.addEventListener("input", syncConfirm);
  inputs.password.input.addEventListener("input", syncConfirm);

  const licenceInputs = ["company_license_number", "company_license_document", "company_license_valid_until"];
  for (const name of licenceInputs) {
    const input = inputs[name].input;
    input.addEventListener(input.type === "file" ? "change" : "input", () => {
      syncLicence(inputs);
      licenceInputs.forEach((other) => clearFieldError(inputs[other]));
    });
  }

  function validStep(index) {
    const fields = STEPS[index].fields.map((f) => inputs[f.name].input);
    const firstBad = fields.find((input) => !input.checkValidity());
    if (firstBad) {
      firstBad.reportValidity();
      return false;
    }
    return true;
  }

  function go(index) {
    current = Math.max(0, Math.min(STEPS.length - 1, index));
    sections.forEach((section, i) => { section.hidden = i !== current; });
    indicator.querySelectorAll("li").forEach((li, i) => {
      li.classList.toggle("active", i === current);
      li.classList.toggle("done", i < current);
    });
    back.hidden = current === 0;
    next.hidden = current === STEPS.length - 1;
    submit.hidden = current !== STEPS.length - 1;
    window.scrollTo(0, 0);
  }

  function stepOfField(name) {
    return STEPS.findIndex((step) => step.fields.some((f) => f.name === name));
  }

  async function onSubmit(event) {
    event.preventDefault();
    // Enter on steps 1–2 means "next"; on the last step every step is re-checked before sending.
    if (current < STEPS.length - 1) {
      if (validStep(current)) go(current + 1);
      return;
    }
    const badStep = STEPS.findIndex((_, i) => STEPS[i].fields.some((f) => !inputs[f.name].input.checkValidity()));
    if (badStep !== -1) {
      go(badStep);
      validStep(badStep);
      return;
    }
    topError.hidden = true;
    Object.values(inputs).forEach(clearFieldError);
    submit.disabled = true;
    submit.textContent = "Yuborilmoqda…";
    try {
      const result = await publicPost("/api/auth/register/", { form: new FormData(form) });
      showSuccess(result);
    } catch (error) {
      submit.disabled = false;
      submit.textContent = "Arizani yuborish";
      if (!(error instanceof ApiError)) throw error;
      const general = [];
      let firstStep = STEPS.length;
      for (const [name, messages] of Object.entries(error.fields)) {
        if (inputs[name]) {
          showFieldError(inputs[name], messages);
          firstStep = Math.min(firstStep, stepOfField(name));
        } else {
          general.push(...messages);   // e.g. company_non_field_errors
        }
      }
      topError.textContent = [error.message, ...general].join(" ");
      topError.hidden = false;
      go(firstStep < STEPS.length ? firstStep : current);   // jump to the first step that has an error
    }
  }

  function showSuccess(result) {
    mount(view, h("section", { class: "card hero" },
      h("h1", {}, "Arizangiz qabul qilindi"),
      h("p", { class: "notice notice-success" },
        `"${result.company}" kompaniyasining arizasi tekshiruvga yuborildi. `,
        "Administrator hujjatlarni ko'rib chiqqach, natijani shu tizimda ko'rasiz."),
      h("p", { class: "muted" }, "Holati: Tekshiruvda"),
      h("div", { class: "actions" }, h("a", { class: "btn", href: "#/login" }, "Kirish")),
    ));
  }

  // novalidate: we validate step by step ourselves; otherwise the browser silently refuses
  // to submit because required fields on hidden steps cannot be focused.
  const form = h("form", { onsubmit: onSubmit, class: "register-form", novalidate: true },
    sections,
    h("div", { class: "actions actions-split" }, back, next, submit),
  );

  mount(view, h("section", { class: "card" },
    h("h1", {}, "Ro'yxatdan o'tish"),
    h("p", { class: "muted" }, "Kompaniya va birinchi qurilish ob'ekti ma'lumotlari. Ariza administrator tomonidan tekshiriladi."),
    indicator,
    topError,
    form,
    h("p", { class: "muted center" }, "Hisobingiz bormi? ", h("a", { href: "#/login" }, "Kiring")),
  ));
  go(0);
}
