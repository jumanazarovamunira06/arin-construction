// "Jamoa" (phase 18, owner only): staff accounts — a foreman for chosen sites, an accountant for the money side.
// The owner gets a temporary password once and hands it over; the member replaces it at the first login.
import { api } from "../api.js";
import { h, mount } from "../dom.js";
import { icon } from "../icons.js";
import { avatar, getUser } from "../session.js";
import { buildField, clearFieldError, showFieldError } from "../site-form.js";
import { emptyState, loading } from "../ui.js";

const ROLE_OPTIONS = [["foreman", "Prorab"], ["accountant", "Hisobchi"]];
const ROLE_HELP = [
  ["Prorab", "faqat biriktirilgan ob'ektlarda: qavatlar, davomat, materiallar, buyurtma kelganini belgilash. "
    + "Ish haqi, budjet va kechikish narxini ko'rmaydi."],
  ["Hisobchi", "barcha ob'ektlarda: ish haqi, budjet, buyurtmalar, yetkazib beruvchilar, ishchilar. "
    + "Qavat va davomatni faqat ko'radi."],
];
const byName = (a, b) => a.full_name.localeCompare(b.full_name, "uz");

function approvedSites() {
  return (getUser()?.sites ?? []).filter((s) => s.status === "approved");
}

/** Checkboxes of the company's approved sites; shown only while the role is "foreman". */
function siteChoice(prefix, chosen = []) {
  const boxes = approvedSites().map((site) => {
    const box = h("input", { type: "checkbox", value: String(site.id), id: `${prefix}-site-${site.id}` });
    box.checked = chosen.includes(site.id);
    return { box, row: h("label", { class: "team-site", for: box.id }, box, site.name) };
  });
  const error = h("div", { class: "field-error", hidden: true });
  const wrapper = h("fieldset", { class: "field field-wide team-sites" },
    h("legend", {}, "Ob'ektlar (prorab faqat shularda ishlaydi)"), ...boxes.map((b) => b.row), error);
  const entry = { wrapper, error, input: wrapper };
  boxes.forEach((b) => b.box.addEventListener("change", () => clearFieldError(entry)));
  return { entry, wrapper, value: () => boxes.filter((b) => b.box.checked).map((b) => Number(b.box.value)) };
}

/** Add (no `member`) or edit form. onSubmit(data) may throw an ApiError with field errors. */
function memberForm({ prefix, member = null, onSubmit, onCancel }) {
  const inputs = {};
  const fields = [
    buildField({ name: "full_name", label: "F.I.Sh.", maxlength: 150, autocomplete: "off" }, inputs, prefix),
    member ? null : buildField({ name: "username", label: "Login", maxlength: 150, autocomplete: "off",
                                 hint: "Xodim shu login bilan kiradi: harf, raqam va @ . + - _" }, inputs, prefix),
    buildField({ name: "role", label: "Rol", options: ROLE_OPTIONS }, inputs, prefix),
  ];
  const sites = siteChoice(prefix, member ? member.sites.map((s) => s.id) : []);
  inputs.sites = sites.entry;
  if (member) {
    inputs.full_name.input.value = member.full_name;
    inputs.role.input.value = member.role;
  }
  const showSites = () => { sites.wrapper.hidden = inputs.role.input.value !== "foreman"; };
  inputs.role.input.addEventListener("change", showSites);
  showSites();

  const message = h("div", { class: "notice notice-error", role: "alert", hidden: true });
  const submit = h("button", { class: "btn", type: "submit" }, member ? "Saqlash" : "Xodim qo'shish");
  const form = h("form", { class: "team-form", novalidate: true },
    message, h("div", { class: "team-form-fields" }, ...fields, sites.wrapper),
    h("div", { class: "actions actions-left" }, submit,
      onCancel ? h("button", { class: "btn btn-ghost", type: "button", onclick: onCancel }, "Bekor qilish") : null));

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    message.hidden = true;
    if (!form.reportValidity()) return;
    const data = { full_name: inputs.full_name.input.value.trim(), role: inputs.role.input.value,
                   sites: inputs.role.input.value === "foreman" ? sites.value() : [] };
    if (!member) data.username = inputs.username.input.value.trim();
    if (data.role === "foreman" && !data.sites.length) {
      showFieldError(inputs.sites, ["Prorabga kamida bitta ob'ekt biriktiring."]);
      return;
    }
    submit.disabled = true;
    try {
      await onSubmit(data);
    } catch (error) {
      let placed = false;
      for (const [name, messages] of Object.entries(error.fields ?? {})) {
        if (inputs[name]) { showFieldError(inputs[name], messages); placed = true; }
      }
      if (!placed) { message.textContent = error.message; message.hidden = false; }
    } finally {
      submit.disabled = false;
    }
  });
  return form;
}

/** The temporary password, shown this once: the server keeps only its hash. */
function passwordCard(member, password, onClose) {
  return h("div", { class: "notice notice-info team-password", role: "status" },
    h("p", {}, h("strong", {}, member.full_name), ` (login: ${member.username}) — vaqtinchalik parol:`),
    h("p", {}, h("code", { class: "team-password-value" }, password)),
    h("p", { class: "small" }, "Faqat hozir ko'rinadi. Uni xodimga bering: birinchi kirishda u o'z parolini o'rnatadi."),
    h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: onClose }, "Yozib oldim"));
}

function memberRow(state, member, actions) {
  if (state.editing === member.id) {
    return h("li", { class: "worker-row team-row worker-editing", "data-id": String(member.id) },
      memberForm({ prefix: `team-edit-${member.id}`, member, onSubmit: (data) => actions.edit(member, data),
                   onCancel: () => actions.setEditing(null) }));
  }
  const where = member.role === "foreman" ? member.sites.map((s) => s.name).join(", ") : "barcha ob'ektlar";
  return h("li", { class: `worker-row team-row${member.is_active ? "" : " team-archived"}`, "data-id": String(member.id) },
    h("div", { class: "worker-who" },
      avatar(member.full_name),
      h("div", { class: "worker-info" },
        h("strong", { class: "worker-name" }, member.full_name, " ",
          h("span", { class: `pill ${member.role === "foreman" ? "pill-active" : "pill-plan"}` }, member.role_label),
          member.is_active ? null : h("span", { class: "pill pill-stopped" }, "Arxivda"),
          member.is_active && member.must_change_password
            ? h("span", { class: "pill pill-plan" }, "Parolini hali o'zgartirmagan") : null),
        h("span", { class: "muted small" }, `login: ${member.username} · ${where}`))),
    h("div", { class: "worker-actions" },
      member.is_active
        ? [h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.setEditing(member.id) }, "Tahrirlash"),
           h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.reset(member) }, "Parolni tiklash"),
           h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.archive(member) }, "Arxivlash")]
        : h("button", { class: "btn btn-ghost btn-small", type: "button", onclick: () => actions.restore(member) }, "Arxivdan qaytarish")),
  );
}

function draw(view, state) {
  const redraw = () => { if (location.hash === "#/team") draw(view, state); };
  const replace = (fresh) => {
    const { temporary_password: _, ...member } = fresh;
    state.members = [...state.members.filter((m) => m.id !== member.id), member].sort(byName);
    return member;
  };
  const failed = (error) => { state.notice = { kind: "error", text: error.message }; redraw(); };
  const actions = {
    setEditing(id) { state.editing = id; state.notice = null; redraw(); },
    async add(data) {
      const fresh = await api("/api/team/", { method: "POST", json: data });
      state.secret = { member: replace(fresh), password: fresh.temporary_password };
      state.notice = null;
      redraw();
    },
    async edit(member, data) {
      const fresh = replace(await api(`/api/team/${member.id}/`, { method: "PATCH", json: data }));
      state.editing = null;
      state.notice = { kind: "success", text: `Saqlandi: ${fresh.full_name}` };
      redraw();
    },
    async reset(member) {
      if (!confirm(`${member.full_name} uchun yangi vaqtinchalik parol berilsinmi? Eski parol va ochiq kirishlar ishlamay qoladi.`)) return;
      try {
        const fresh = await api(`/api/team/${member.id}/reset-password/`, { method: "POST" });
        state.secret = { member: replace(fresh), password: fresh.temporary_password };
        state.notice = null;
        redraw();
      } catch (error) { failed(error); }
    },
    async archive(member) {
      if (!confirm(`${member.full_name} arxivga o'tkazilsinmi? U darhol tizimdan chiqariladi; kiritgan ma'lumotlari saqlanadi.`)) return;
      try {
        replace(await api(`/api/team/${member.id}/archive/`, { method: "POST" }));
        state.notice = { kind: "success", text: `Arxivga o'tkazildi: ${member.full_name}` };
        redraw();
      } catch (error) { failed(error); }
    },
    async restore(member) {
      try {
        replace(await api(`/api/team/${member.id}/restore/`, { method: "POST" }));
        state.notice = { kind: "success", text: `Qaytarildi: ${member.full_name}` };
        redraw();
      } catch (error) { failed(error); }
    },
  };

  const active = state.members.filter((m) => m.is_active), archived = state.members.filter((m) => !m.is_active);
  mount(view,
    h("section", { class: "page-head" },
      h("div", {},
        h("h1", {}, "Jamoa"),
        h("p", { class: "muted" }, "Prorab va hisobchiga alohida login: har biri faqat o'z ishini ko'radi."))),
    state.notice ? h("p", { class: `notice notice-${state.notice.kind} page-notice`, role: "status" }, state.notice.text) : null,
    state.secret ? passwordCard(state.secret.member, state.secret.password, () => { state.secret = null; redraw(); }) : null,
    h("section", { class: "card" },
      h("h2", {}, icon("plus"), " Yangi xodim"),
      h("ul", { class: "team-help muted small" }, ...ROLE_HELP.map(([role, text]) => h("li", {}, h("strong", {}, role), " — ", text))),
      memberForm({ prefix: "team-new", onSubmit: actions.add })),
    h("section", { class: "card" },
      h("h2", {}, `Xodimlar (${active.length})`),
      active.length
        ? h("ul", { class: "worker-list team-list" }, ...active.map((m) => memberRow(state, m, actions)))
        : emptyState({ iconName: "users", title: "Hali xodim yo'q", text: "Yuqoridagi forma orqali prorab yoki hisobchi qo'shing." }),
      archived.length
        ? [h("h3", { class: "team-archived-title" }, `Arxivda (${archived.length})`),
           h("ul", { class: "worker-list team-list" }, ...archived.map((m) => memberRow(state, m, actions)))]
        : null),
  );
}

export async function renderTeamPage(view) {
  mount(view, loading());
  try {
    const members = await api("/api/team/");
    if (location.hash !== "#/team") return;
    draw(view, { members: members.sort(byName), editing: null, notice: null, secret: null });
  } catch (error) {
    if (location.hash !== "#/team") return;
    mount(view, h("section", { class: "card" },
      h("p", { class: "notice notice-error", role: "alert" }, error.message),
      h("button", { class: "btn", type: "button", onclick: () => renderTeamPage(view) }, "Qayta urinish")));
  }
}
