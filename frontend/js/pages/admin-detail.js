// Admin: one application — company and site data, documents, satellite image, approve/reject.
import { api, apiBlob } from "../api.js";
import { LEGAL_FORMS, REGIONS, SITE_TYPES, labelOf } from "../choices.js";
import { h, mount } from "../dom.js";
import { loading } from "../ui.js";
import { dateTime, day, number } from "../format.js";
import { statusBadge } from "./my-applications.js";
import { historyList } from "./site-details.js";

const MIN_REASON = 10;    // sites.models.MIN_REJECTION_REASON
const MAX_REASON = 2000;  // sites.serializers.RejectSerializer
const DOCUMENTS = [
  ["permit", "Qurilish ruxsatnomasi"],
  ["cadastre", "Kadastr hujjati"],
  ["certificate", "Davlat ro'yxatidan o'tganlik guvohnomasi"],
  ["license", "Litsenziya"],
  ["project", "Loyiha chizmalari"],
];
const NOT_SUBMITTED = "yuborilmagan";   // optional documents, and applications made before they existed

function facts(rows) {
  return h("dl", { class: "facts" }, ...rows.flatMap(([label, value]) => [h("dt", {}, label), h("dd", {}, value)]));
}

function siteSection(site) {
  return h("section", { class: "card" },
    h("h2", {}, "Qurilish ob'ekti"),
    facts([
      ["Turi", labelOf(SITE_TYPES, site.site_type)],
      ["Hudud", `${labelOf(REGIONS, site.region)}, ${site.district}`],
      ["Manzil", site.address],
      ["Koordinatalar", `${site.latitude}, ${site.longitude}`],
      ["Kadastr raqami", site.cadastral_number],
      ["Ruxsatnoma", `${site.permit_number} (${day(site.permit_date)})`],
      ["Qavatlar", String(site.floors)],
      ["Umumiy maydon", number(site.total_area_m2, " m²")],
      ["Byudjet", number(site.budget_usd, " $")],
      ["Muddat", `${day(site.start_date)} — ${day(site.deadline)}`],
      ["Yuborilgan", dateTime(site.created_at)],
    ]),
  );
}

function licenceText(company) {
  if (!company.license_number) return h("span", { class: "muted" }, NOT_SUBMITTED);
  if (!company.license_valid_until) return `${company.license_number} (muddati ko'rsatilmagan)`;
  const expired = company.license_valid_until < new Date().toLocaleDateString("sv");   // local YYYY-MM-DD
  return h("span", {}, `${company.license_number} (${day(company.license_valid_until)} gacha)`,
    expired ? h("span", { class: "licence-expired" }, " — muddati o'tgan") : null);
}

function companySection(company) {
  return h("section", { class: "card" },
    h("h2", {}, "Kompaniya"),
    facts([
      ["Nomi", company.name],
      ["Tashkiliy shakli", labelOf(LEGAL_FORMS, company.legal_form)],
      ["STIR", company.tin],
      ["Yuridik manzil", company.legal_address],
      ["Direktor", company.director_full_name],
      ["Telefon", company.phone],
      ["Email", company.email],
      ["Litsenziya", licenceText(company)],
    ]),
  );
}

export async function download(link, button, errorBox) {
  // Only the path is used: the bearer token must never be sent to another origin.
  const path = new URL(link, location.origin).pathname;
  button.disabled = true;
  errorBox.hidden = true;
  try {
    const { blob, filename } = await apiBlob(path);
    const url = URL.createObjectURL(blob);
    const a = h("a", { href: url, download: filename, hidden: true });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  } finally {
    button.disabled = false;
  }
}

function documentsSection(site) {
  const errorBox = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  return h("section", { class: "card" },
    h("h2", {}, "Hujjatlar"),
    errorBox,
    h("ul", { class: "doc-list" }, ...DOCUMENTS.map(([kind, label]) => {
      if (!site.documents[kind]) {
        return h("li", { "data-kind": kind }, h("span", {}, label), h("span", { class: "doc-missing" }, NOT_SUBMITTED));
      }
      const button = h("button", { class: "btn btn-ghost btn-small", type: "button", "data-kind": kind }, "Yuklab olish");
      button.addEventListener("click", () => download(site.documents[kind], button, errorBox));
      return h("li", {}, h("span", {}, label), button);
    })),
  );
}

function satelliteSection(sat) {
  const failed = h("p", { class: "notice notice-error", hidden: true },
    "Sun'iy yo'ldosh tasviri yuklanmadi. Internetni tekshiring yoki xaritadan ko'ring.");
  const img = h("img", { class: "satellite", src: sat.image_url, width: "800", height: "800", loading: "lazy",
                         alt: `Sun'iy yo'ldosh tasviri: ${sat.latitude}, ${sat.longitude} atrofida ${sat.radius_m * 2} m`,
                         onerror: () => { img.hidden = true; failed.hidden = false; } });
  return h("section", { class: "card" },
    h("h2", {}, "Sun'iy yo'ldosh tasviri"),
    h("p", { class: "muted" }, `Markaz — ko'rsatilgan koordinata, hudud ${sat.radius_m * 2} × ${sat.radius_m * 2} m.`),
    h("div", { class: "satellite-frame" }, img, h("span", { class: "satellite-center", "aria-hidden": "true" })),
    failed,
    h("p", { class: "notice notice-info" }, sat.note),
    h("p", { class: "muted small" }, sat.attribution, " · ",
      h("a", { href: sat.map_url, target: "_blank", rel: "noopener noreferrer" }, "Xaritada ochish ↗")),
  );
}

function reviewedSection(site) {
  return h("section", { class: "card" },
    h("h2", {}, "Qaror"),
    facts([
      ["Holat", statusBadge(site.status)],
      ["Ko'rib chiqdi", site.reviewed_by ?? "—"],
      ["Sana", site.reviewed_at ? dateTime(site.reviewed_at) : "—"],
    ]),
    site.status === "rejected" ? h("p", { class: "notice notice-error rejection-reason" }, site.rejection_reason) : null,
  );
}

const DECISIONS = { approved: "Tasdiqlandi", rejected: "Rad etildi" };

/** Every decision so far, oldest first: a resubmitted application shows why it was rejected before (phase 12). */
function historySection(reviews) {
  if (!reviews?.length) return null;   // a first application has none
  return h("section", { class: "card admin-history" },
    h("h2", {}, "Qarorlar tarixi"),
    h("ol", { class: "review-history" }, reviews.map((item) => h("li", { "data-decision": item.decision },
      h("div", { class: "review-head" },
        h("b", {}, DECISIONS[item.decision] ?? item.decision),
        h("span", { class: "muted" }, `${item.reviewed_by} · ${dateTime(item.reviewed_at)}`)),
      item.reason ? h("p", { class: "review-reason" }, item.reason) : null))),
  );
}

function decisionSection(site, view) {
  const message = h("p", { class: "notice notice-error", role: "alert", hidden: true });
  const counter = h("span", { class: "field-hint" }, `0 / ${MAX_REASON}`);
  const reasonError = h("span", { class: "field-error", hidden: true });
  const reason = h("textarea", { id: "reject-reason", name: "reason", rows: "4", required: true,
                                 minlength: String(MIN_REASON), maxlength: String(MAX_REASON),
                                 placeholder: "Masalan: ruxsatnoma raqami reyestrda topilmadi." });
  const field = h("div", { class: "field" },
    h("label", { for: "reject-reason" }, "Rad etish sababi (kompaniya ko'radi)"), reason, counter, reasonError);
  const approveBtn = h("button", { class: "btn", type: "button" }, "Tasdiqlash");
  const rejectBtn = h("button", { class: "btn btn-danger", type: "submit" }, "Rad etish");

  reason.addEventListener("input", () => {
    counter.textContent = `${reason.value.length} / ${MAX_REASON}`;
    field.classList.remove("has-error");
    reasonError.hidden = true;
  });

  async function decide(action, body) {
    approveBtn.disabled = rejectBtn.disabled = true;
    message.hidden = true;
    try {
      const updated = await api(`/api/admin/sites/${site.id}/${action}/`, { method: "POST", json: body });
      if (stillOn(site.id)) renderSite(view, updated);
    } catch (error) {
      if (!stillOn(site.id)) return;
      if (error.status === 409) {
        // someone else decided first: show the real state and say why nothing changed
        await renderAdminDetail(view, [String(site.id)]);
        view.prepend(h("p", { class: "notice notice-error", role: "alert" }, error.message));
        return;
      }
      if (error.fields.reason) {
        reasonError.textContent = error.fields.reason.join(" ");
        reasonError.hidden = false;
        field.classList.add("has-error");
      } else {
        message.textContent = error.message;
        message.hidden = false;
      }
      approveBtn.disabled = rejectBtn.disabled = false;
    }
  }

  approveBtn.addEventListener("click", () => {
    if (confirm(`"${site.name}" arizasini tasdiqlaysizmi? Bu qarorni o'zgartirib bo'lmaydi.`)) decide("approve");
  });
  const form = h("form", { novalidate: true, onsubmit: (event) => {
    event.preventDefault();
    const text = reason.value.trim();
    if (text.length < MIN_REASON) {
      reasonError.textContent = `Sabab kamida ${MIN_REASON} ta belgidan iborat bo'lsin.`;
      reasonError.hidden = false;
      field.classList.add("has-error");
      reason.focus();
      return;
    }
    decide("reject", { reason: text });
  } }, field, h("div", { class: "actions actions-split" }, approveBtn, rejectBtn));

  return h("section", { class: "card decision" },
    h("h2", {}, "Qaror"),
    h("p", { class: "muted" }, "Hujjatlar va sun'iy yo'ldosh tasvirini tekshirgach, qaror qabul qiling."),
    message,
    form,
  );
}

function renderSite(view, site) {
  mount(view,
    h("a", { class: "back-link", href: "#/admin" }, "← Arizalar"),
    h("section", { class: "page-head" },
      h("div", {}, h("h1", {}, site.name), h("p", { class: "muted" }, site.company.name, " · STIR ", site.company.tin)),
      statusBadge(site.status),
    ),
    site.status === "pending" ? decisionSection(site, view) : reviewedSection(site),
    historySection(site.reviews),
    site.changes?.length
      ? h("section", { class: "card admin-changes" }, h("h2", {}, "Ob'ekt o'zgarishlari (kompaniya)"), historyList(site.changes, true))
      : null,
    h("div", { class: "detail-grid" },
      h("div", {}, siteSection(site), companySection(site.company), documentsSection(site)),
      h("div", {}, satelliteSection(site.satellite)),
    ),
  );
}

/** False once the admin has navigated elsewhere: a late response must not overwrite the new page. */
function stillOn(id) {
  return location.hash === `#/admin/sites/${id}`;
}

export async function renderAdminDetail(view, [id]) {
  mount(view, loading());
  try {
    const site = await api(`/api/admin/sites/${id}/`);
    if (stillOn(id)) renderSite(view, site);
  } catch (error) {
    if (!stillOn(id)) return;
    mount(view,
      h("a", { class: "back-link", href: "#/admin" }, "← Arizalar"),
      h("section", { class: "card" },
        h("p", { class: "notice notice-error", role: "alert" }, error.status === 404 ? "Ariza topilmadi." : error.message),
        error.status === 404 ? null
          : h("button", { class: "btn", type: "button", onclick: () => renderAdminDetail(view, [id]) }, "Qayta urinish"),
      ),
    );
  }
}
