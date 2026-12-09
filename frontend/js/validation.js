// Uzbek messages for the browser's own form checks (required, pattern, min/max, email...), installed once for the
// whole app. Without it the browser speaks its own language ("Please fill out this field").
// A form's own messages (setCustomValidity in the page) win: only the browser's built-in reasons are replaced.

const FLAG = "uzValidity";   // marks a custom message set here, so it can be dropped again on the next input

const day = (iso) => iso.split("-").reverse().join(".");                 // 2026-12-09 -> 09.12.2026
const bound = (el, value) => (el.type === "date" ? day(value) : value);

function message(el) {
  const v = el.validity;
  if (v.valueMissing) {
    if (el.type === "file") return "Faylni tanlang.";
    if (el.tagName === "SELECT") return "Ro'yxatdan tanlang.";
    if (el.type === "checkbox") return "Belgilang.";
    return "Bu maydonni to'ldiring.";
  }
  if (v.badInput) return el.type === "date" ? "Sanani to'liq kiriting." : "Son kiriting.";
  if (v.typeMismatch) return el.type === "email" ? "Email manzilini to'g'ri yozing (masalan, nom@example.com)." : "Qiymat noto'g'ri.";
  if (v.patternMismatch) return el.title || "Qiymat talab qilingan ko'rinishda emas.";
  if (v.tooShort) return `Kamida ${el.minLength} belgi yozing (hozir ${el.value.length} ta).`;
  if (v.tooLong) return `Ko'pi bilan ${el.maxLength} belgi yozing.`;
  if (v.rangeUnderflow) return el.type === "date" ? `Sana ${bound(el, el.min)} dan oldin bo'lmasin.` : `Qiymat ${el.min} dan kam bo'lmasin.`;
  if (v.rangeOverflow) return el.type === "date" ? `Sana ${bound(el, el.max)} dan keyin bo'lmasin.` : `Qiymat ${el.max} dan oshmasin.`;
  if (v.stepMismatch) return el.step === "1" ? "Butun son kiriting." : `Qiymat ${el.step} aniqlikda bo'lsin.`;
  return "Qiymat noto'g'ri.";
}

export function installUzbekValidation(root = document) {
  // "invalid" fires on checkValidity() / reportValidity() / a submit, before the browser shows its bubble.
  root.addEventListener("invalid", (event) => {
    const el = event.target;
    if (el.validity.customError && !el.dataset[FLAG]) return;   // the page's own message
    el.setCustomValidity("");
    if (!el.validity.valid) {
      el.setCustomValidity(message(el));
      el.dataset[FLAG] = "1";
    }
  }, true);
  // the next edit starts clean (capture: before the page's own input handlers set their messages)
  const reset = (event) => {
    const el = event.target;
    if (el.dataset?.[FLAG]) {
      el.setCustomValidity("");
      delete el.dataset[FLAG];
    }
  };
  root.addEventListener("input", reset, true);
  root.addEventListener("change", reset, true);
}
