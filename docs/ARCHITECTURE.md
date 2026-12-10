# Arxitektura

Bu hujjatda ikki holat bor:

1. **Hozirgi MVP** — ishlaydi (FastAPI + SQLite).
2. **Django arxitekturasi** — fazalar 1–6 **amalga oshirilgan va testdan o'tgan** (214+ test). Batafsil holat: `docs/PROGRESS.md`.

---

## 1. Hozirgi MVP (EXISTING AT INITIAL AUDIT)

```
Brauzer (static/app.html, bim.html, camera.html)
   │   HTTPS + JSON, har 1 soniyada GET /api/state
   ▼
main.py (FastAPI) ─── bitta faylda hamma qatlam:
   ├── CONFIG, MACHINERY, REGIONS        sozlamalar va ma'lumotnomalar
   ├── Pydantic modellar                 kiruvchi ma'lumotni tekshirish
   ├── calc_delay_cost(), forecast()     Oltin uchburchak va prognoz
   ├── recommendations()                 AI tavsiyalar
   ├── public_state()                    Facade: hamma natija bitta JSON'da
   ├── simulation_loop()                 har soniyalik fon jarayoni
   └── 34 ta API manzil
   │
   ├── SQLite (arin.db): companies, sessions, projects, alerts, telemetry_logs
   └── STATE (xotira): bitta aktiv loyihaning jonli holati
```

**Kamchiliklari** (Django'ga o'tish sabablari):

- hamma narsa bitta 1250 qatorli faylda — o'qish va o'zgartirish qiyin;
- bir vaqtda faqat **bitta aktiv loyiha** (xotirada);
- rollar yo'q (admin / kompaniya ajratilmagan);
- hujjat yuklash va tekshirish jarayoni yo'q;
- SQLite ko'p foydalanuvchili tizim uchun mo'ljallanmagan.

---

## 2. Django arxitekturasi (AMALGA OSHIRILGAN)

### Tuzilma

```
backend/
├── manage.py            Django buyruqlari (migrate, runserver, createsuperuser)
├── config/              settings.py (maxfiylar .env dan), urls.py, middleware.py (so'rov hajmi ≤ 100 MB)
├── core/                umumiy kod (Django ilovasi emas): fayl validatori, saqlash yo'li
├── accounts/            User + rol, ro'yxatdan o'tish, JWT kirish, /me, rol ruxsatlari
├── companies/           Company modeli
├── sites/               ConstructionSite, admin tekshiruvi API, hujjat yuklab olish, sun'iy yo'ldosh, tahrir (editing.py), site_approved va site_edited signallari
├── management/          tasdiqlangan ob'ektni boshqarish: qavatlar va progress, ishchilar va davomat, materiallar, BIM model (ifc.py — IFC o'quvchi), ish haqi (payroll.py), budjet (budget.py); kompaniya API; journal.py — jurnal matnlari
├── activity/            faoliyat jurnali (Faza 22): ActivityEntry, record() / logged(), GET /api/activity/
└── tests/               pytest-django testlari (PostgreSQL test-bazasida)
```

### API

| Manzil | Usul | Kim | Vazifasi |
|---|---|---|---|
| `/api/auth/register/` | POST (multipart) | hamma (10/soat) | Kompaniya + ob'ekt + hujjatlar (+ ixtiyoriy litsenziya va loyiha chizmalari) + login, bitta tranzaksiyada; so'rov > 100 MB → 413 |
| `/api/auth/login/` | POST | hamma (5/daqiqa) | access + refresh + role |
| `/api/auth/token/refresh/` | POST | refresh egasi | Yangi juftlik; eski refresh qora ro'yxatga |
| `/api/auth/logout/` | POST | refresh egasi | Refresh qora ro'yxatga |
| `/api/auth/me/` | GET | tizimga kirgan | Rol, `team_role` (owner / foreman / accountant), `must_change_credentials`, kompaniya, ochiladigan ob'ektlar (prorabga faqat biriktirilganlari) |
| `/api/auth/password/` | POST | tizimga kirgan (5/daqiqa) | O'z parolini almashtirish: joriy + yangi ×2; boshqa sessiyalar yopiladi, javobda yangi `access` + `refresh` |
| `/api/team/` | GET, POST | egasi | Xodimlar; POST `{username, full_name, role, sites}` → 201 + `temporary_password` (bir marta) |
| `/api/team/{id}/` | PATCH | egasi | F.I.Sh., rol, ob'ektlar |
| `/api/team/{id}/{archive\|restore\|reset-password}/` | POST | egasi | Arxiv (darhol chiqariladi), qaytarish, yangi vaqtinchalik parol |
| `/api/admin/sites/` | GET | admin | Arizalar: filtr, qidiruv, sahifa (20) |
| `/api/admin/sites/{id}/` | GET | admin | `reviews` — barcha qarorlar (admin nomi, vaqt, sabab); `changes` — tasdiqdan keyingi tahrirlar (D26, yangisi birinchi, muallifi bilan); to'liq ariza (litsenziya raqami va muddati bilan) + hujjat havolalari (yuborilmagan hujjat — `null`) + sun'iy yo'ldosh |
| `/api/admin/sites/{id}/documents/{permit\|cadastre\|certificate\|license\|project}/` | GET | admin | Hujjatni yuklab olish (yagona yo'l); yuborilmagan hujjat — 404 |
| `/api/admin/sites/{id}/approve/` | POST | admin | `pending` → `approved` (qator qulfi bilan) |
| `/api/admin/sites/{id}/reject/` | POST | admin | `pending` → `rejected`, sabab ≥ 10 belgi |
| `/api/sites/` | POST (multipart) | kompaniya (20/soat, qayta yuborish bilan umumiy) | Yangi ob'ekt arizasi: ro'yxatdan o'tishdagi `site_*` maydonlar va qoidalar → 201 `{id, name, status, rejection_reason}`, holat `pending`; xatolar `site_*` ostida (400); so'rov > 100 MB → 413 |
| `/api/sites/{id}/application/` | GET | kompaniya, faqat o'z arizasi (har qanday holatda) | `fields` (forma nomlari bilan), `documents` (faqat bor / yo'q — yo'l emas), `history` (qarorlar, eskisi birinchi; admin nomisiz), `can_resubmit` |
| `/api/sites/{id}/application/` | PUT (multipart) | kompaniya (20/soat, yangi ariza bilan umumiy) | Rad etilgan arizani tuzatib qayta yuborish → 200, holat `pending`; hujjatlar ixtiyoriy (yuborilmasa eskisi qoladi, almashtirilsa eskisi commit'dan keyin o'chadi); `pending` / `approved` → 409; begona → 404 |
| `/api/sites/{id}/details/` | GET | ob'ekt egasi, faqat `approved` (boshqa holat 403, begona 404) | `values` — tahrirlanadigan maydonlar (nomi, budjet, boshlanish, muddat, qavatlar, maydon), `fixed` — o'zgarmaydiganlari (ruxsatnoma, kadastr, turi, hudud, manzil) |
| `/api/sites/{id}/details/` | PATCH | ob'ekt egasi, faqat `approved` | Faqat o'zgargan maydonlar + `reason` (5–1000) → 200 yangi qiymatlar; darhol kuchga kiradi, `SiteChange` ga yoziladi (D26); boshqa maydon nomi, hech narsa o'zgarmasa, boshlangan qavatni olib tashlash yoki ish boshlangach boshlanish sanasi → 400 maydon ostida |
| `/api/sites/{id}/changes/` | GET | ob'ekt egasi, faqat `approved` | Tahrirlar tarixi, yangisi birinchi: `{changes: {maydon: [eski, yangi]}, reason, changed_at, changed_by}` |
| `/api/sites/{id}/floors/` | GET | ob'ekt egasi, faqat `approved` | Qavatlar (har birida `actions`, reja sanalari, rejadan farq); umumiy holat va foiz; `schedule` — muddat va prognoz |
| `/api/sites/{id}/floors/{n}/` | PATCH | ob'ekt egasi | `{"progress": 0–100}` — faqat jarayondagi qavat; `accept` faqat 100% da (aks holda 400 `progress`) |
| `/api/sites/{id}/floors/{n}/{start\|accept\|stop\|resume}/` | POST | ob'ekt egasi | Holat o'zgarishi (`stop`: `{"reason"}` 5–1000 belgi); 409 — qoidaga zid |
| `/api/sites/{id}/attendance/?date=` | GET | ob'ekt egasi, faqat `approved` | Kunlik varaq: kompaniyaning faol ishchilari (+ shu yerda belgisi bor arxivdagilar), `status`/`hours`, `elsewhere` — o'sha kuni band bo'lgan boshqa ob'ekt; `site.start_date` (sana maydonining `min`i, 14.4) |
| `/api/sites/{id}/attendance/?date=` | PUT | ob'ekt egasi | `{"rows": [...]}` — butun varaq, hammasi yoki hech narsa; 400 xatolar ishchi id bo'yicha; ob'ekt boshlanishidan oldingi kun → 400 `date` (14.4) |
| `/api/sites/{id}/attendance/week/?date=` | GET | ob'ekt egasi | Du–Ya hafta: kunlar bo'yicha soat, boshqa ob'ektlar soati, >8 soat kunlar, >40 soat belgisi |
| `/api/workers/[?active=1\|0]` | GET, POST | kompaniya | O'z ishchilari ro'yxati (sahifalanmaydi); qo'shish → 201 |
| `/api/workers/{id}/` | PATCH | kompaniya | F.I.Sh., kasb, telefon; F.I.Sh.da `<` `>` → 400 (14.5, qo'shishda ham) |
| `/api/workers/{id}/{archive\|restore}/` | POST | kompaniya | Arxivlash / qaytarish (o'chirish yo'q) |
| `/api/sites/{id}/materials/` | GET, POST | ob'ekt egasi, faqat `approved` | Materiallar: qoldiq, kunlik o'rtacha sarf (so'nggi 7 kun), necha kunga yetadi, `low` (< 3 kun); qo'shish → 201 |
| `/api/sites/{id}/materials/{mid}/` | PATCH, DELETE | ob'ekt egasi | Nomi, birligi (yozuvi bo'lmasa), narxi; o'chirish faqat yozuvsiz material → 204 |
| `/api/sites/{id}/materials/{mid}/movements/` | GET, POST | ob'ekt egasi | Material va uning daftari (yangisi birinchi); `{"kind": "receipt"\|"usage", "quantity", "date", "note", "price_usd"}` (narx faqat kirimda; berilmasa — materialning joriy narxi, `null` — noma'lum) → 201, yangilangan daftar (har kirimda `price_usd`) |
| `/api/sites/{id}/movements/{id}/` | DELETE | ob'ekt egasi | Xato yozuvni o'chirish (qoldiq hech bir kunda manfiy bo'lmasa) → yangilangan daftar |
| `/api/sites/{id}/overview/` | GET | ob'ekt egasi, faqat `approved` | Kechikish narxi (holat, kunlar, qismlar 1 kunga va jami, `missing`), kunlik o'rtacha ish soati, narxlar, bugungi tavsiyalar (muhimi birinchi) |
| `/api/sites/{id}/cost-rates/` | GET, PUT | ob'ekt egasi | Narxlar: ishchi soati, texnika / kun, jarima / kun (USD, `null` = kiritilmagan); PUT — to'liq almashtirish → yangilangan overview |
| `/api/sites/{id}/bim/` | GET | ob'ekt egasi, faqat `approved` | `{"model": null}` yoki model: sxema, bino nomi, yuklangan vaqt, qavatlar (raqam, nomi, balandlik, elementlar soni turlari bo'yicha); fayl yo'li berilmaydi; `floors_match` — model qavatlari soni ob'ektnikiga tengmi (tahrirdan keyin farq qilishi mumkin) |
| `/api/sites/{id}/bim/` | PUT (multipart) | ob'ekt egasi | `file` (.ifc, IFC2X3/IFC4, ≤ 50 MB), ixtiyoriy `building`; yuklash yoki almashtirish → `{"model"}`; faylda bir nechta bino va tanlanmagan → 400 `building` + `buildings` [{key, name, storeys}]; qavatlar soni ob'ektdagidan farq qilsa → 400 `file` |
| `/api/sites/{id}/bim/file/` | GET | ob'ekt egasi | Saqlangan IFC: `bim-{id}.ifc`, `nosniff`, `no-store`; model yo'q → 404 |
| `/api/sites/{id}/bim/elements/` | GET | hamma rol | `{"elements": [{global_id, ifc_type, name, floor, status, in_model}], "summary": {holat: soni}}`; model yo'q → 404 |
| `/api/sites/{id}/bim/elements/{global_id}/` | GET | hamma rol | Element + `history` (eskisi birinchi; muallif nomi va roli; dalillar id / nom / hajm) + `actions` `{statuses, note}` — chaqiruvchi uchun |
| `/api/sites/{id}/bim/inspections/` | POST | egasi, prorab | `global_ids` (1–500), `status`, `note`, `files` (faqat bitta elementga, ≤ 5) → 201 `{"elements": [...]}`; 400 maydon xatosi; 409 o'tish mumkin emas / faqat egasi |
| `/api/sites/{id}/bim/evidence/{id}/` | GET | hamma rol | Dalil fayli: `attachment`, `nosniff`, `no-store`; boshqa ob'ektniki → 404 |
| `/api/sites/{id}/bim/versions/` | GET | hamma rol | `{"versions": [{number, current, building_name, elements, storeys, note, restored_from, uploaded_by: {name, role} | null, uploaded_at}]}` yangisi birinchi; fayl yo'li yo'q; model yo'q → 404 |
| `/api/sites/{id}/bim/versions/{n}/file/` | GET | hamma rol | O'sha versiya fayli `bim-{id}-v{n}.ifc`: `attachment`, `nosniff`, `no-store` |
| `/api/sites/{id}/bim/versions/{n}/restore/` | POST | ob'ekt egasi | ixtiyoriy `note` → `{"model"}` (yangi versiya); joriy versiya → 409; qavatlar mos emas / fayl yo'q → 400 |
| `/api/sites/{id}/bim/compare/?from=&to=` | GET | hamma rol | `{from, to, added, removed, changed, unchanged}`; qator: global_id, ifc_type, name, floor, status, changes (`shape`/`type`/`floor`/`name`), attention; `to` berilmasa — joriy; noto'g'ri raqam 400, yo'q versiya 404 |
| `/api/workers/{id}/salary/` | GET, PUT | kompaniya | Oylik tarixi (yangisi birinchi); `{"month": "YYYY-MM", "monthly_uzs"}` — o'sha oydan boshlab; yopilgan oyga yoki undan oldingisiga → 409 |
| `/api/payroll/{YYYY-MM}/` | GET, PUT | kompaniya | Oy jadvali: ochiq oyda davomatdan jonli hisob, yopiqda saqlangan qatorlar + to'langan / qoldiq; jami; PUT `{"work_days", "overtime_coefficient"}` → 409 yopilgan oyda |
| `/api/payroll/{YYYY-MM}/close/` | POST | kompaniya | Oyni yopish: oy tugagan, sozlamalar saqlangan, kelgan har kimning oyligi bor bo'lsa; qatorlar saqlanadi; ikkinchi marta → 409 |
| `/api/payroll/lines/{id}/payments/` | GET, POST | kompaniya | Qator, qoldiq va to'lovlar; `{"amount_uzs", "paid_on"}` → 201; qoldiqdan ko'p → 400 |
| `/api/sites/{id}/budget/` | GET | ob'ekt egasi, faqat `approved` | Budjet (USD): sarflangan, qoldiq, foiz, qurilish foizi; 6 tur bo'yicha; oylar (kurs, `rate_locked`, katakchalar — kurssiz `null`, ochiq oy taxmini); kurssiz oylar, narxsiz kirimlar, ogohlantirishlar |
| `/api/sites/{id}/expenses/` | GET, POST | ob'ekt egasi | Boshqa xarajatlar daftari (yangisi birinchi, turlar ro'yxati, jami so'm); `{"kind", "amount_uzs", "date", "note"}` → 201 |
| `/api/sites/{id}/expenses/{eid}/` | DELETE | ob'ekt egasi | Xato yozuvni o'chirish → yangilangan daftar; boshqa ob'ekt / kompaniya yozuvi → 404 |
| `/api/rates/{YYYY-MM}/` | GET, PUT | kompaniya | Oy kursi `{"month", "uzs_per_usd" (null — kiritilmagan), "locked"}`; PUT `{"uzs_per_usd"}` (1 — 1 000 000) → ish haqi yopilgan oyda 409 |

Kompaniya API'sida begona ob'ekt **404** (borligi ham bilinmaydi), o'z tasdiqlanmagan ob'ekti **403**, admin **403**.
Ish haqida begona ishchi yoki qator ham **404**; yopilgan oyni o'zgartirish **409** (`detail` — sababi).
`/floors/` javobida `bim` (bino nomi, vaqt yoki `null`) va har qavatda `bim` (modeldagi qavat nomi, elementlar yoki `null`) bor.
Har o'zgarishdan keyin javob `GET` bilan bir xil — sahifa doim yangi ma'lumotdan qayta chiziladi.

Ilova (Django "app") — bitta mavzuga oid model, serializer, view va testlar to'plami.

### Ilovalar vazifasi

| Ilova | Model | Vazifasi |
|---|---|---|
| `accounts` | `User` (Django `AbstractUser` asosida + `role`) | Kirish uchun foydalanuvchi nomi va parol, rol |
| `companies` | `Company` | Nomi, tashkiliy shakli, STIR, manzil, rahbar, telefon, email, guvohnoma fayli; ixtiyoriy litsenziya (raqam — takrorlanmas, hujjat, amal qilish muddati; raqam va hujjat faqat birga). Har bir kompaniyaga bitta `User` |
| `sites` | `ConstructionSite` | Ob'ekt: turi, viloyat/tuman/manzil, kadastr, ruxsatnoma, koordinatalar, qavatlar, maydon, muddatlar, budjet, ixtiyoriy loyiha chizmalari (bitta PDF ≤ 50 MB), **holat** (`pending` / `approved` / `rejected`), rad etish sababi (faqat oxirgi qaror) |
| `sites` | `SiteReview` | Admin qarorlari tarixi (D25): ob'ekt, qaror (`approved` / `rejected`), sabab (faqat rad etishda), admin (PROTECT), vaqt; bitta ob'ektda bitta tasdiq. Faqat `ConstructionSite.review()` yozadi |
| `sites` | `SiteChange` | Tasdiqlangan ob'ekt tahrirlari tarixi (D26): ob'ekt (CASCADE), `changes` `{maydon: [eski, yangi]}` (bo'sh emas — bazada ham), sabab (bo'sh emas — bazada ham), muallif (PROTECT), vaqt. Faqat `edit_site()` yozadi; admin panelida faqat ko'rish |
| `management` | `Floor` | Qavat: raqam, holat (`plan` / `active` / `stopped` / `done`), foiz, to'xtatish sababi, boshlangan va qabul qilingan vaqt |
| `management` | `Worker` | Kompaniya ishchisi: F.I.Sh., kasb, ixtiyoriy telefon, faol/arxiv (o'chirilmaydi) |
| `management` | `Attendance` | Ishchi + ob'ekt + kun: holat (keldi/kelmadi/kasal/ta'tilda) va soat; bir ishchi bir kunda bitta yozuv |
| `management` | `Material` | Ob'ekt materiali: nomi (ob'ektda takrorlanmaydi, harfga qaramay), birligi, ixtiyoriy narx USD; qoldiq maydoni yo'q |
| `management` | `MaterialMovement` | Material daftari: "keldi" / "ishlatildi", miqdor > 0, sana, izoh; kirimda o'sha paytdagi narx (`price_usd`, ixtiyoriy, bazada ham faqat kirimda) |
| `management` | `BimModel` | Ob'ektning IFC modeli (bitta, almashtiriladi): fayl (`documents/bim/`), sxema (IFC2X3 / IFC4), tanlangan bino (GlobalId + nom), qavatlar xulosasi (JSON: nomi, balandligi, elementlar soni) |
| `management` | `SiteCostRates` | Ob'ekt narxlari (bitta yozuv): ishchi soati, texnika / kun, jarima / kun — har biri ixtiyoriy, ≥ 0 |
| `management` | `WorkerSalary` | Ishchining oyligi (so'm) va qaysi oydan kuchga kirishi; ishchi + oy takrorlanmas — tarix saqlanadi |
| `management` | `PayrollMonth` | Kompaniyaning oyi: ish kunlari (1–31), ortiqcha ish koeffitsienti (1–5), yopilgan vaqt |
| `management` | `PayrollLine` | Yopilgan oydagi ishchi summasi: oylik, kelgan kunlar, ortiqcha soat, asosiy, ortiqcha, jami (= asosiy + ortiqcha, bazada) |
| `management` | `PayrollPayment` | Qatorga to'lov: summa > 0, sana; qoldiq saqlanmaydi, hisoblanadi |
| `management` | `ExchangeRate` | Kompaniyaning oy kursi: 1 $ = N so'm (1 — 1 000 000); kompaniya + oy takrorlanmas; ish haqi yopilgan oyda o'zgarmaydi |
| `activity` | `ActivityEntry` | Faoliyat jurnali (D35): kompaniya (CASCADE), ob'ekt (SET_NULL) va nomi, muallif (RESTRICT), ismi va roli (yozilgan paytdagisi), `action` (`material.added` kabi), `summary` (≤ 500), `details` (JSON); saqlangandan keyin o'zgarmaydi va o'chirilmaydi |
| `management` | `SiteExpense` | Ob'ektning boshqa xarajati: sana (kelajakda emas), turi (texnika / subpudrat / transport / boshqa), summa so'm (> 0, ≤ 100 mlrd), izoh |

### Bog'liqliklar

```
management ──► sites ──► companies ──► accounts ──► PostgreSQL
     └──────┬─────┘
            ▼
        activity (record / logged; sites.permissions ga tayanadi)
```

`activity` hech qaysi ilovaning modelini import qilmaydi — jurnal matnini chaqiruvchi ilova o'zi tuzadi
(`management/journal.py`, `sites/journal.py`).

Har bir ilova faqat o'ng tomondagilarga tayanadi — aylanma bog'liqlik yo'q. `sites` tasdiqlash paytida
qavatlar yaratilishi kerakligini `management` ni import qilmasdan, **signal** (`site_approved`) orqali bildiradi.
Tahrirda ham shunday: `site_edited` signali tranzaksiya ichida yuboriladi, `Floor.follow_site_edit` qavatlarni
qo'shadi / o'chiradi yoki `ValidationError` bilan butun tahrirni bekor qiladi.

### Qavat holatlari (4D ranglar)

```
reja (kulrang) ──boshlash──> jarayonda (sariq) ──qabul qilish──> qabul qilingan (yashil, yakuniy)
                               │        ^
                         to'xtatish   davom ettirish
                               v        │
                             to'xtatilgan (qizil)
```

- N-qavat (N−1)-qavat qabul qilinmaguncha boshlanmaydi; to'xtatilgan qavat yuqorisini ham to'xtatadi.
- Foiz faqat jarayondagi qavatda (0–100); qavat faqat 100% da qabul qilinadi (14.1), shungacha "Jarayonda" qoladi.
- Har o'zgarish qavat qatorini qulflaydi (`select_for_update`); har holatning shakli PostgreSQL CHECK bilan himoyalangan.

### Jadval va prognoz (`management/schedule.py`)

Sof funksiyalar: bazaga ham, soatga ham murojaat qilmaydi — "bugun" va qavat sanalari tayyor holda beriladi
(UTC vaqt Toshkent kuniga `serializers.local_day()` da aylantiriladi).

```
reja:      start_date..deadline qavatlarga teng bo'linadi (butun sonli bo'lish, oxirgisi muddatda tugaydi)
reja bo'yicha qurilgan = o'tgan kunlar ulushi × qavatlar soni
haqiqatda qurilgan     = qavat foizlari yig'indisi / 100
orqada qolish (kun)    = (reja − haqiqat) × bir qavatga rejadagi kunlar
tezlik                 = birinchi qavat boshlangandan beri kunlar / haqiqatda qurilgan
prognoz                = bugun + qolgan qavatlar × tezlik;   farq = prognoz − muddat
```

Holatlar: `not_started` → `no_forecast` (qabul qilingan qavat yo'q — prognoz ko'rsatilmaydi) → `forecast` → `finished`.

### Kechikish narxi va tavsiyalar (`management/costs.py`, `management/recommendations.py`)

`costs.py` — sof hisoblash (baza va soatsiz). `recommendations.py` bazadan ma'lumot yig'adi va qoidalarni qo'llaydi.

```
kechikish kunlari = 7B prognozi − muddat (faqat holat "forecast" bo'lsa; ≤ 0 → zarar yo'q)
ish soati / kun   = so'nggi 7 to'liq kun davomat soatlari ÷ kalendar kunlari (bugun kirmaydi)
1 kunga           = soat/kun × soat narxi  +  texnika/kun  +  jarima/kun
zarar             = kechikish kunlari × har bir qism (sentgacha yaxlitlangan kunlik narxdan)
```

Kiritilmagan narx yoki davomat yo'q → qism `null` va `missing` ro'yxatida, jami faqat ma'lum qismlardan
(sahifada "kamida $X"). Tavsiyalar qoidalari: kechikish, reja bo'yicha orqada, to'xtatilgan qavat, kam material,
haftalik > 40 soat, bugungi davomat yo'q, narxlar kiritilmagan. Tartib: `danger` → `warn` → `info` → `ok`.

```
Brauzer ("Qavatlar" sahifasi) → GET /overview/ → OverviewView → overview_payload()
   → site_overview(): site_schedule() + labor_hours_per_day() + delay_cost() + qoidalar → JSON
Narxlar formasi → PUT /cost-rates/ → save_cost_rates() → yangi overview → sahifa qayta chiziladi
```

### BIM model (`management/ifc.py`, `save_bim`)

IFC — qurilish modellarining ochiq formati (matnli STEP fayl: `#12=IFCWALL(...);` kabi qatorlar). Kutubxonasiz o'qiladi:
faqat bino, qavat (`IfcBuildingStorey`) va qavatdagi elementlar soni kerak, geometriya kerak emas.

```
"BIM" sahifasi → PUT /bim/ (fayl [+ bino]) → BimView → save_bim()
   → validate_ifc(): kengaytma, ISO-10303-21 sarlavhasi, sxema IFC2X3/IFC4, ≤ 50 MB
   → read_ifc(): STEP yozuvlari → binolar → qavatlar (balandlik bo'yicha) → elementlar soni (turlar bo'yicha)
   → bino tanlash: bitta bo'lsa o'zi; bir nechta va tanlanmagan → BimBuildingChoice → 400 + binolar ro'yxati
   → qavatlar soni = site.floors? aks holda 400
   → tranzaksiya: ob'ekt qatori qulflanadi → BimModel yangilanadi; eski fayl commit'dan keyin o'chadi
"Qavatlar" va "BIM" sahifalari → GET /floors/ → har qavatda bim (nomi, elementlar)
3D ko'rinish (js/pages/site-bim-3d.js) → /floors/ ma'lumotidan izometrik SVG, ranglar — 4D holat
Haqiqiy 3D (js/pages/site-bim-viewer.js, Faza 17) → "3D modelni ochish" bosilganda:
   → /static/vendor/ dan three.js + web-ifc (WebAssembly) dinamik import, bir marta
   → GET /bim/file/ (IFC baytlari) → web-ifc: qavatlar daraxti + mesh'lar (expressID = STEP #id)
   → element → qavat (BimModel.storeys[].step_id) → ob'ekt qavati (N-qavat) → rang = qavat holati
   → WebGL canvas, OrbitControls; sahifadan chiqqanda dispose()
BIM inspeksiya (Faza 19, js/bim/) — hammasi brauzerda, ochiq modeldan, backend'siz:
   site-bim-viewer.js (karta, asboblar paneli)
     → bim/engine.js  sahna, tanlash, ko'rinish holati (qavat filtri, yashirilgan, izolyatsiya, shaffof, tashqi yashirin)
     → bim/tree.js    daraxt: viewer.elements (chizilganlar) → IFC qavati → tur → element (nomi web-ifc dan)
     → bim/inspector.js → bim/ifc-data.js  web-ifc: GetLine, getPropertySets, getTypeProperties, getMaterialsProperties, IfcSIUnit
     → bim/tools.js   ajratish (mesh.userData.base dan siljish), kesim (renderer.clippingPlanes), o'lchash (overlay + yorliqlar)
   bitta kalit — IFC express id (STEP #n): daraxt, 3D va inspektor bir elementni shu bilan tanishadi
BIM elementlari (Faza 20):
   PUT /bim/ → save_bim → read_ifc (storey.items: GlobalId, tur, nom) → sync_elements: BimElement qatorlari GlobalId bo'yicha
   3D ochilganda → GET /bim/elements/ → GlobalId → holat (rang "element holati", daraxt nuqtasi)
   element tanlanganda → GET /bim/elements/{GlobalId}/ → tarix + actions (server ruxsat bergan holatlar)
   tugma → POST /bim/inspections/ → record_inspection: qatorlar qulflanadi → TRANSITIONS tekshiruvi → BimInspection (+ BimEvidence)
   dalil → GET /bim/evidence/{id}/ (attachment, nosniff, no-store)
BIM versiyalari (Faza 21):
   PUT /bim/ (file, note) → save_bim → read_ifc (har elementga barmoq izi) → element_snapshot → sync_elements + BimVersion(n + 1)
   GET /bim/versions/ → ro'yxat; GET /bim/versions/{n}/file/ → eski fayl (3D da faqat ko'rish)
   GET /bim/compare/?from=&to= → compare_versions: ikki nusxa GlobalId bo'yicha + hozirgi holatlar → attention
   POST /bim/versions/{n}/restore/ → restore_bim_version → eski fayl nusxasi bilan save_bim (n + 1)
```

Modelning N-qavati ob'ektning N-qavatiga mos keladi (pastdan yuqoriga, balandlik tartibida).

### Ish haqi (`management/payroll.py`, `set_salary`, `close_month`, `add_payment`)

Oylik ishchiga bir marta yoziladi va keyingi oylarga o'tadi (yangi yozuv faqat o'zgarganda). Hisob davomatdan:

- **asosiy** = oylik × "keldi" kunlari ÷ oyning ish kunlari (kasal, ta'til, kelmadi — to'lanmaydi; normadan ortiq kun ham kunlik narxda);
- **ortiqcha ish** = har kunning 8 soatdan oshgan soatlari × soat narxi (oylik ÷ (ish kunlari × 8)) × koeffitsient;
- natija tiyingacha bir marta yaxlitlanadi (ROUND_HALF_UP); soliq va ushlanmalar hisoblanmaydi.

```
Ochiq oy:   davomat ─┐
            oylik  ──┼─► month_pay() → payroll.worker_pay() → jonli summa (saqlanmaydi)
            sozlama ─┘
Yopish:     close_month() — bitta tranzaksiya, varaq qatori qulflanadi → PayrollLine (har ishchiga)
Yopiq oy:   davomat / oylik / sozlama → 409;  PayrollPayment → qoldiq = jami − to'langan
```

Bir vaqtdagi so'rovlar: davomat saqlash, oylik, sozlama, yopish — hammasi o'sha oyning `PayrollMonth` qatorini
`select_for_update` bilan qulflaydi; to'lov esa `PayrollLine` qatorini. Shuning uchun yopish paytida saqlanayotgan
davomat yo yopishdan oldin kiradi, yo 409 oladi; ikki to'lov birga qoldiqdan oshib ketolmaydi (D22).

### Budjet nazorati (`management/budget.py`, `budget_of`, `site_payroll`)

Budjet USD da; xarajatlar uch manbadan yig'iladi va oy × tur jadvaliga tushadi (D24):

```
Material kirimlari ── miqdor × kirim narxi (USD) ───────────────────────┐
Ish haqi ── site_payroll(): yopilgan oy — PayrollLine ob'ektlarga         │
            bo'linadi (asosiy — kunlar, ortiqcha — soatlar, split);       ├─► budget.site_budget() ─► Budget
            ochiq oy — jonli taxmin (jamiga kirmaydi)          so'm ─┐    │     (sof funksiya)
Boshqa xarajatlar (SiteExpense) ─────────────────────────────── so'm ─┼─► ÷ o'sha oy kursi (ExchangeRate)
                                                                      └─ kurs yo'q → katakcha null, oy ro'yxatda
```

- Har katakcha (oy × tur) bir marta tiyinga yaxlitlanadi; oy, tur va umumiy jamilar — katakchalar yig'indisi, shuning
  uchun jadval doim mos keladi.
- Narxsiz kirim va kurssiz oyning so'm summasi **0 deb sanalmaydi**: jamidan tashqarida qoladi va alohida ko'rsatiladi.
- Ogohlantirishlar ko'rsatiladigan (1 xonali) foiz bo'yicha: ≥ 80 `budget_80`, ≥ 100 `over_budget`,
  sarf − qurilish > 10 punkt `ahead_of_progress`. Ular "Bugun nima qilish kerak" (`recommendations._budget_tips`) va
  "Budjet" sahifasida chiqadi.
- Qurilish foizi — qavatlar foizlarining o'rtachasi (qavatlar sahifasi bilan bir xil formula, `built_percent`).

### Ro'yxatdan o'tish oqimi

```
Brauzer: 3 qadamli forma (kompaniya + ob'ekt + login)
  ↓  POST /api/auth/register/   (multipart: matn + fayllar)
Middleware: Content-Length > 100 MB → 413 (tana o'qilmaydi, diskka hech narsa yozilmaydi)
  ↓
URL (config/urls.py → accounts/urls.py)
  ↓
View
  ↓
Serializer: STIR 9 raqam, parol qoidalari, fayl turi va hajmi (hujjat ≤ 10 MB, chizma — PDF ≤ 50 MB), sanalar, litsenziya muddati o'tmagan
  ↓
Bitta tranzaksiyada: User + Company + ConstructionSite (holat = pending)
  ↓
PostgreSQL  (fayllar — diskdagi media/ papkasida, bazada faqat yo'li)
  ↓
Javob: 201 + ariza holati
```

**Tranzaksiya** — uchta yozuv yoki hammasi saqlanadi, yoki hech biri. Masalan, fayl xato bo'lsa,
"yarim ro'yxatdan o'tgan" kompaniya qolib ketmaydi.

### Admin tekshiruvi oqimi

```
Admin → GET  /api/admin/sites/?status=pending     kutayotgan arizalar
      → GET  /api/admin/sites/{id}/               hujjatlar + koordinata
      → POST /api/admin/sites/{id}/approve/       holat = approved
      → POST /api/admin/sites/{id}/reject/        holat = rejected + sabab
```

Kompaniya bu manzillarga murojaat qilsa — **403**.

### Kompaniyaning keyingi arizalari (`sites/application.py`, Faza 12)

```
Ob'ekt maydonlari va qoidalari — bitta joyda: SiteApplicationSerializer + check_site() (modelning full_clean)
  ├── ro'yxatdan o'tish (RegistrationSerializer)        birinchi ob'ekt, kompaniya bilan birga
  ├── POST /api/sites/  (NewSiteSerializer)              keyingi ob'ekt → pending
  └── PUT  /api/sites/{id}/application/ (resubmit_site)  rad etilgan → tuzatilgan → pending

resubmit_site:
  tranzaksiya ichida qator qulfi (select_for_update) → faqat o'z arizasi (404) → faqat rejected (409)
  → tekshiruv → status = pending, sabab / admin / vaqt tozalanadi → saqlash
  → almashtirilgan eski hujjatlar on_commit'da o'chadi; xatoda faqat yangi yuklanganlar o'chadi
Admin qarori (review) → ConstructionSite (oxirgi qaror) + SiteReview (tarix)
```

### Tasdiqlangan ob'ektni tahrirlash (`sites/editing.py`, Faza 13)

```
PATCH /api/sites/{id}/details/ → SiteEditSerializer (faqat E2 maydonlari + sabab)
  → edit_site: tranzaksiya, qator qulfi → o'z ob'ekti (404) → approved (403)
  → faqat farq qilgan maydonlar (yo'q bo'lsa 400) → full_clean → save(update_fields)
  → site_edited signali → Floor.follow_site_edit (qavatlar qulfi; qo'shish / o'chirish yoki rad etish)
  → SiteChange (eski → yangi, sabab, muallif)
Budjet, jadval / prognoz, kechikish narxi va tavsiyalar saqlanmaydi — har so'rovda joriy qiymatlardan hisoblanadi,
shuning uchun tahrirdan keyin o'zi yangilanadi.
```

### Kompaniya jamoasi va rollar (`sites/permissions.py`, Faza 18)

Egasi — `Company.user`; xodimlar — `sites.CompanyMember` (rol, prorab uchun ob'ektlar). Har so'rovda:

```
JWT → foydalanuvchi (faol emas → 401)
  → CompanyRole: role_of(user) — owner / foreman / accountant (boshqa → 403 "faqat kompaniya")
      → xodimda must_change_password → 403 {code: password_change_required}
      → view.roles[metod] (e'lon qilinmagan → faqat egasi) — rol yo'q → 403 "rolingiz uchun ruxsat etilmagan"
  → get_site: sites_of(user) ichidan (prorabga faqat biriktirilganlari) — yo'q → 404 (borligi oshkor bo'lmaydi)
  → HasApprovedSite: tasdiqlanmagan → 403
```

| Bo'lim | Egasi | Prorab | Hisobchi |
|---|---|---|---|
| Qavatlar, davomat, materiallar (kirim narx bilan) | ✓ | ✓ (o'z ob'ektlari) | 👁 |
| Ishchilar | ✓ | 👁 | ✓ |
| Buyurtmalar | ✓ | 👁 + "Keldi" | ✓ |
| Tavsiyalar / kechikish narxi, soat narxlari, budjet, xarajatlar, ish haqi, kurs, yetkazib beruvchilar, "Ma'lumotlar" | ✓ | ✗ | ✓ (tahrir — faqat egasi) |
| BIM | ✓ | 👁 | 👁 |
| Ariza, yangi ob'ekt, ob'ektni tahrirlash, jamoa | ✓ | ✗ | ✗ |

Frontend xuddi shu jadvalni `session.js` (`can()`, `EVERYONE` / `SITE_STAFF` / `OFFICE` / `OWNER`) da takrorlaydi —
faqat menyu va tugmalar uchun; himoya serverda.

### Faoliyat jurnali (`activity`, Faza 22)

```
POST / PATCH / DELETE (management.views, sites.views)
  → logged(request, action, change, describe, site)
      transaction.atomic:
        change()                 o'zgarish (oldingi holat ham shu yerda yoki undan oldin o'qiladi)
        describe(result)         journal.py: (o'zbekcha qator, details) yoki None — hech narsa o'zgarmagan
        record(...)              ActivityEntry (kim, rol, ob'ekt nomi bilan)
  → yozuv saqlanmasa — o'zgarish ham bekor (500), o'zgarish rad etilsa — yozuv yo'q
GET /api/activity/?site=&actor=&kind=&from=&to=&page=
  → kompaniya yozuvlari; prorab — faqat sites_of(user) dagi ob'ektlar → 50 tadan + filtr tanlovlari
frontend #/activity?… → pages/activity.js (filtrlar manzilda)
```

Qo'riqchi test (`test_activity_office.py`) `management.views` va `sites.views` dagi har yozuvchi metod `logged(`
chaqirishini tekshiradi — yangi API jurnalsiz qolib ketmaydi.

---

## 3. Muhim qarorlar

| № | Qaror | Sabab |
|---|---|---|
| D1 | FastAPI'dan Django + DRF'ga o'tish | `CLAUDE.md` talabi; rollar, admin paneli, fayl yuklash, ORM va migratsiyalar tayyor |
| D2 | SQLite o'rniga PostgreSQL | Ko'p foydalanuvchili tizim; `CLAUDE.md` talabi. Kompyuterda PostgreSQL 18 o'rnatilgan |
| D3 | Parollar Django'ning standart xeshlashi bilan (PBKDF2) | O'zimiz yozgan shifrlashdan ishonchliroq |
| D4 | JWT (simplejwt) | Brauzer va keyinchalik mobil ilova uchun bir xil kirish |
| D5 | Hujjatlar admin tomonidan qo'lda tekshiriladi | Kadastr va ruxsatnoma reyestrining ochiq API'si yo'q |
| D6 | Sun'iy yo'ldosh tasviri — Esri World Imagery; backend faqat URL tuzadi (`sites/satellite.py`), rasmni admin brauzeri yuklaydi | Yangi kutubxona yo'q, internetsiz test qilinadi. **Cheklov:** prototip uchun manba ko'rsatilgan holda mumkin; production uchun ArcGIS akkaunt/kalit kerak. Tasvir sanasi noma'lum |
| D8 | Hujjatlar faqat ruxsat tekshiriladigan API orqali (`MEDIA_URL` yo'q), tasodifiy UUID nomlar | Begona fayllarni taxmin qilib ochib bo'lmaydi |
| D9 | Qoidalar ham Django'da, ham PostgreSQL CHECK cheklovlarida | Django chetlab o'tilsa ham noto'g'ri ma'lumot yozilmaydi |
| D10 | Ariza qarori `select_for_update` bilan | Ikki admin bir vaqtda qaror qilsa, faqat birinchisi qo'llanadi |
| D11 | Ko'rib chiqqan admin `PROTECT` (o'chirib bo'lmaydi) | Kim tasdiqlagani har doim ma'lum |
| D12 | Loyihani boshqarish alohida `management` ilovasida | `sites` — ariza va tekshiruv; `management` — qurilish jarayoni (keyin ishchilar, materiallar) |
| D13 | Qavatlar ariza tasdiqlanganda signal orqali, o'sha tranzaksiyada yaratiladi | Bog'liqlik bir tomonlama; qavat yaratish yiqilsa tasdiqlash ham bekor |
| D14 | Ruxsat etilgan amallar (`actions`) serverda hisoblanadi, frontend qoidalarni takrorlamaydi | Qoidalar bitta joyda; test har holat × har amal bo'yicha moslikni tekshiradi |
| D15 | `TIME_ZONE = 'Asia/Tashkent'`, "bugun" — `timezone.localdate()` (`date.today()` emas) | Server UTC'da ishlasa ham sana O'zbekiston bo'yicha; bazada vaqt UTC'da qoladi |
| D16 | Reja muddat bo'yicha teng bo'linadi; prognoz kamida 1 qavat qabul qilingandan keyin | Qo'shimcha ma'lumot kiritmasdan ishlaydi; ishonchsiz raqam ko'rsatilmaydi. **Cheklov:** bitta tez qabul qilingan qavatdan prognoz haddan tashqari optimistik chiqishi mumkin |
| D17 | Kunlik davomat — butun varaq (`save_day`): yuborilgan ro'yxat shu ob'ekt va kunning to'liq holati, hammasi yoki hech narsa; ishchi qatorlari id tartibida qulflanadi | Xato belgini olib tashlab, ishchini boshqa ob'ektga o'tkazish mumkin; bir ishchini ikki ob'ektda bir vaqtda belgilash 500 emas, tushunarli rad bilan tugaydi. 40 soatlik hafta chegarasi shaxsga tegishli, shuning uchun barcha ob'ektlar soati qo'shiladi |
| D18 | Material qoldig'i saqlanmaydi — har safar daftardan (keldi − ishlatildi) hisoblanadi; sarf va o'chirish qoldiqni hech bir kunda manfiy qilmasligi kerak (orqa sana bilan ham), material qatori qulflanadi; yozuv tahrirlanmaydi, o'chirib qayta yoziladi; "necha kunga yetadi" = qoldiq ÷ so'nggi 7 kun o'rtacha sarfi (yangi material — o'z kunlariga), < 3 kun ogohlantirish; harakat → material `CASCADE` | Raqam tarixdan hech qachon ajralmaydi, har o'zgarishning sanasi bor; ikki kishi bir qoldiqni ikki marta ishlata olmaydi. `RESTRICT` ob'ekt va akkaunt o'chirilishini ham to'sar edi, shuning uchun "yozuvi bor material o'chirilmaydi" kodda. Buyurtma / yetkazib beruvchi keyinga qoldirildi |
| D19 | Kechikish narxi faqat foydalanuvchi kiritgan narxlardan; kiritilmagan narx `null` ("noma'lum"), hech qachon 0 emas; ish soati — kalendar kuniga (davomat yozilgan kunga emas); tavsiyalar belgilangan qoidalar ("AI" deb atalmaydi) va serverda hisoblanadi | Taxminiy raqam aniq ko'rinmasligi kerak: $0 "zarar yo'q" deb o'qiladi. Kechikish kalendar kunlarida, shuning uchun soat ham kalendar kuniga (aks holda ~7/6 ortiqcha). Qoidalar bitta joyda, frontend ularni takrorlamaydi |
| D20 | Litsenziya va loyiha chizmalari **ixtiyoriy**; eski arizalardan hech narsa so'ralmaydi, admin "yuborilmagan" ko'radi; chizma — bitta PDF ≤ 50 MB, boshqa hujjatlar ≤ 10 MB; butun so'rov ≤ 100 MB (`RequestSizeLimitMiddleware`, `Content-Length` bo'yicha); litsenziya raqami takrorlanmas (PostgreSQL shartli UNIQUE + `Company.clean()` xatoni maydon ostiga qo'yadi) | Litsenziyaning majburiyligi yuristdan aniqlanmagan — majburiy qilish keyin oson, aksincha qiyin. Fayl Django'da diskka yozilib, keyin tekshiriladi — shuning uchun hajm tana o'qilishidan oldin to'xtatiladi (productionda nginx `client_max_body_size` ham). Shartli UNIQUE xatosi Django'da formaga umumiy bo'ladi; oldindan tekshiruv foydalanuvchiga aniq maydonni ko'rsatadi, cheklov esa bir vaqtdagi ikki so'rovdan himoya qiladi |
| D21 | BIM: IFC fayl serverda **kutubxonasiz** o'qiladi (faqat bino → qavat → elementlar soni); ob'ektga bitta model, almashtiriladi; fayl `documents/bim/` da, xulosa JSON maydonda; model qavatlari soni ob'ektnikiga teng bo'lishi shart; faylda bir nechta bino bo'lsa foydalanuvchi tanlaydi (server ro'yxat beradi); 3D — kutubxonasiz izometrik SVG, qavat rangi 4D holatdan | `ifcopenshell` kabi kutubxona katta va geometriya uchun — bizga faqat sanash kerak; yangi bog'liqlik yo'q. Teng qavatlar soni 4D (qavat holati) va modelni bir-biriga bog'lash uchun; noto'g'ri bino tanlansa xato emas, aniq rad. Three.js o'rniga SVG: CSP (inline style yo'q) saqlanadi, telefonda yengil. **Cheklov:** 3D — sxematik qutilar, haqiqiy geometriya emas; "kim yukladi" saqlanmaydi (kompaniyada bitta foydalanuvchi) |
| D22 | Ish haqi: ishchiga **oylik** (tarix bilan, oy boshidan kuchga kiradi); hisob davomatdan, kunlarga mutanosib; ortiqcha ish — faqat kuniga 8 soatdan oshgani, koeffitsient kompaniyada (1–5); hisob — sof funksiya (`payroll.py`); oy **yopilganda** summalar `PayrollLine` ga yoziladi va oy qulflanadi (davomat, oylik, sozlama → 409); to'lov faqat yopilgan oyga, jami ≤ hisoblangan; qoldiq saqlanmaydi | Foydalanuvchi tanlovi (P1–P6, `PROGRESS.md`). Yopilgan summalar saqlanmasa, keyingi tahrir to'langan pulni o'zgartirib yuborar edi. Qoldiqni hisoblash — eskirib qolmaydi. Qulf `PayrollMonth` qatorida, chunki tekshiruv ("oy yopilganmi") va yozuv bitta tranzaksiyada bo'lishi kerak. **Cheklov:** soliq va ushlanmalar yo'q; xato to'lovni o'chirish yo'q; ob'ektlar bo'yicha taqsimot saqlanmaydi (yopilgan oy o'zgarmagani uchun qayta hisoblanadi — Faza 11) |
| D23 | Kompaniya bo'limlari **chap menyuda** (telefonda tepada, bitta qator); "Ariza holati" va "Ish haqi" (butun kompaniya) — ob'ekt bo'limlaridan oldin; menyu `/api/auth/me/` dagi tasdiqlangan ob'ektlardan chiziladi | Foydalanuvchi so'rovi: barcha bo'limlar doim ko'rinsin. Ish haqi bitta ob'ektga tegishli emas, shuning uchun ob'ekt tablari ichiga sig'maydi |
| D24 | Budjet nazorati: budjet **USD** da qoladi, so'mdagi xarajatlar **kompaniya kiritgan oy kursi** bilan o'tadi (tashqi servis yo'q); material xarajati — **kirim paytidagi narx** (mavjud kirimlarga migratsiyada joriy narx yozildi); boshqa xarajatlar — oddiy daftar (so'm); ish haqi — faqat **yopilgan** oylar jamiga kiradi, ochiq oy — taxmin; ish haqi yopilgan oyning kursi qulflanadi (409); ob'ektlar ulushi saqlanmaydi, yopilgan qatordan qayta bo'linadi | Foydalanuvchi tanlovi (B1–B5, `PROGRESS.md`). Kirim narxi saqlanmasa, material narxi o'zgarganda o'tgan xarajat ham o'zgarardi. Yopilgan oyning davomati va summasi o'zgarmagani uchun bo'linish har safar bir xil — alohida jadval keraksiz. **Cheklov:** ob'ekt butunlay o'chirilsa, uning davomati ham o'chadi va yopilgan ulushi qolgan ob'ektlarga o'tadi; boshqa xarajatlar yopilgan oy bilan qulflanmaydi; foiz chegaralari (80 / 100 / 10) o'zgarmas |
| D25 | Kompaniya keyingi ob'ektlarni o'zi qo'shadi (`POST /api/sites/`); rad etilgan ariza **o'chirilmaydi va yangisi ochilmaydi** — o'sha qator tuzatilib `pending` ga qaytadi; qarorlar `SiteReview` da saqlanadi, `ConstructionSite` faqat oxirgisini ko'rsatadi; hujjatni almashtirish ixtiyoriy, eskisi commit'dan keyin o'chadi; ob'ekt maydonlari va qoidalari uchala oqimda bitta (`sites/application.py`) | Foydalanuvchi tanlovi (R1–R4, `PROGRESS.md`). Bitta qator — bitta ruxsatnoma raqami (takrorlanmas) va admin ro'yxatida bitta ariza. Eski faylni commit'dan oldin o'chirsak, saqlash muvaffaqiyatsiz bo'lganda ariza hujjatsiz qolardi. **Cheklov:** arizani o'chirish, kompaniya ma'lumotlarini yangilash va bildirishnomalar — yo'q; yangi ariza va qayta yuborish — bitta foydalanuvchiga soatiga 20 ta (har biri fayl yuklashi mumkin), arizani ko'rish cheklanmaydi |
| D26 | Tasdiqlangan ob'ektni kompaniya **o'zi** tahrirlaydi, o'zgarish **darhol** kuchga kiradi (admin tasdig'isiz), har saqlash `SiteChange` ga yoziladi (eski → yangi, majburiy sabab, muallif); faqat ish maydonlari (nomi, budjet, boshlanish, muddat, qavatlar, maydon); qavatlar kamaytirilsa — faqat boshlanmagan yuqori qavatlar olib tashlanadi; ish boshlangach boshlanish sanasi o'zgarmaydi; BIM modeli o'chmaydi, faqat ogohlantirish | Foydalanuvchi tanlovi (E1–E3, `PROGRESS.md`). Budjet va muddat ish davomida o'zgaradi; hisoblar saqlanmagani uchun yangi qiymatlar darhol hamma joyga yetadi. Ruxsatnoma, kadastr, manzil, turi — admin tekshirgan, o'zgarsa qayta tekshiruv kerak bo'ladi. **Cheklov:** shu maydonlarni o'zgartirish, o'zgarishni bekor qilish (undo), admin'ga bildirishnoma — yo'q; tahrir cheklanmagan (throttle yo'q); "nima qulflangan" oldindan ko'rsatilmaydi — rad etish sababi saqlashda maydon ostida chiqadi |
| D27 | Brauzer testidan keyingi qoidalar (Faza 14): qavat **faqat 100% da** qabul qilinadi (foiz 0–100, server 400, tugma ungacha o'chiq), boshlash va qabul orasida minimal muddat yo'q; davomat ob'ekt boshlanishidan oldin yozilmaydi; ishchi ismida `<` `>` yo'q; Django admin manzili `DJANGO_ADMIN_URL` dan; brauzerning o'z validatsiya xabarlari bitta helper (`frontend/js/validation.js`) orqali o'zbekcha | Foydalanuvchi tanlovi (Q1–Q3, `PROGRESS.md`). 0% da qabul prognozni buzardi ("1 qavatga 1 kun"). Qoidalar serverda — frontend faqat qulaylik. **Cheklov:** qabul qilishda dalolatnoma / foto yo'q (keyinga qoldirildi); bir zumda 0 → 100% → qabul qilish hali ham mumkin; `DEBUG` production `.env` da `False` bo'lishi kerak (kod standarti — False) |
| D28 | Dizayn (Faza 15) — **faqat ko'rinish**: hamma rang / oraliq / soya `css/app.css` boshidagi CSS o'zgaruvchilarida (yorug' va tungi mavzu, `prefers-color-scheme`); Inter shrifti va Lucide ikonkalari loyiha ichida (`frontend/fonts/`, `js/icons.js`, litsenziyalar `frontend/licenses/`); umumiy ko'rinish bloklari `js/ui.js` da (API chaqirmaydi, qoida saqlamaydi); telefonda (< 768px) menyu chapdan chiqadigan panel; yon menyudagi ob'ekt kartasi holat va foizni `floors` javobidan oladi (bir marta, keyin "Qavatlar" sahifasi yangilaydi); "Sarflangan budjet" ko'rsatkichi mavjud `GET …/budget/` dan; qisqa muvaffaqiyat xabarlari (`.view > .notice-success[role=status]`) CSS orqali burchakda 4 soniyalik toast bo'lib chiqadi — element DOM'da qoladi | Foydalanuvchi tanlovi (V1–V3, `PROGRESS.md`). API, ID / `name` atributlari, matnlar va validatsiya o'zgarmasligi sharti: mavjud brauzer skriptlari regressiya bo'lib qoladi. CSP `default-src 'self'` — tashqi CDN yo'q, inline `style` yo'q (kengliklar CSSOM / SVG atributlari bilan). **Cheklov:** haftalik davomatda faqat "keldi" (yashil) va ortiqcha ish (sariq) bo'yaladi — kelmadi / kasal / ta'til holatlari haftalik API javobida yo'q (kunlik varaqda 4 rang bor); tungi mavzuni qo'lda almashtirib bo'lmaydi; mehmon sahifasidagi rasm va raqamlar — namuna |
| D35 | Faoliyat jurnali (Faza 22): alohida `activity` ilovasi, bitta `ActivityEntry` jadvali; yozuv o'zgarish bilan bitta tranzaksiyada (`logged()`), saqlangandan keyin o'zgarmaydi va o'chirilmaydi; muallif `RESTRICT`, ob'ekt `SET_NULL` + nom nusxasi, muallif ismi va roli nusxada; matn yozish paytida tuziladi (`journal.py`); prorab faqat o'z ob'ektlari yozuvlarini ko'radi; BIM va ob'ekt tahrirlari o'z tarixida qoladi; `BimInspection.author` ham `RESTRICT` | Signal yoki middleware emas — o'zgarish va yozuv bir tranzaksiyada bo'lishi kerak, aks holda "yozilgan, lekin bajarilmagan" holat chiqadi. Matn yozish paytida tuziladi: keyin material yoki ishchi nomi o'zgarsa ham tarix o'sha paytdagidek qoladi. Ism / rol nusxada — xodim arxivlansa yoki nomi o'zgarsa ham kim qilgani o'qiladi. Qo'riqchi test yangi API jurnalsiz qolishiga yo'l qo'ymaydi. **Cheklov:** arxivlash yo'q, jadval o'sadi |
| D34 | BIM versiyalari (Faza 21): har qabul qilingan yuklash `BimVersion` (raqam, fayl, o'qilgan qavatlar, elementlar nusxasi `GlobalId → [tur, nom, qavat, barmoq izi]`, izoh, yuklovchi `RESTRICT`); joriy — eng katta raqam, `BimModel` ham o'sha faylga ishora qiladi (diskda bitta nusxa); eski fayl o'chirilmaydi; tiklash — eski fayl yangi versiya bo'lib qayta yuklanadi; element barmoq izi — Merkle xesh (`#n` raqamlarisiz), solishtirish serverda, holat avtomatik o'zgarmaydi (`attention` belgisi) | STEP raqamlari har eksportda o'zgaradi, shuning uchun havolalar o'rniga ularning xeshi olinadi. Nusxa JSON da — solishtirish baribir Python'da, bitta versiya = bitta qator (KISS). Tarix faqat oldinga yuradi — hech narsa qayta yozilmaydi. `RESTRICT` (PROTECT emas): yuklovchini alohida o'chirib bo'lmaydi, lekin butun kompaniya o'chirilsa versiyalar ham ketadi. **Cheklov:** disk o'sadi; Pset o'zgarishlari solishtirilmaydi |
| D33 | BIM elementlari (Faza 20): har element `BimElement` qatori, kalit — IFC GlobalId (`bim` + `global_id` noyob); model qayta yuklanganda qatorlar saqlanadi, yo'qolgani `in_model = False`; holat o'tishlari `TRANSITIONS` da (serverda yagona joy), Tugagan / Rad etilgan / qayta ochish — faqat egasi, rad va qayta ochish sababsiz bo'lmaydi; har o'zgarish `BimInspection` (muallif `PROTECT`); dalil `BimEvidence` — `validate_document`, tasodifiy nom, faqat API; frontend tugmalarni serverning `actions` javobidan oladi | GlobalId — IFC dagi barqaror kalit, STEP #id esa har eksportda o'zgaradi. Tarixni o'chirmaslik — tekshiruv yozuvi dalil sifatida qoladi. Qaror faqat odamda (topshiriq talabi: avtomatik jazo yo'q). Qoidalar frontendda takrorlanmaydi — bir joyda o'zgaradi. Qavat foizi avtomatik o'zgarmaydi — moliyaviy ko'rsatkichlarga yashirin ta'sir yo'q. **Cheklov:** versiyalar yo'q (Faza 21) |
| D32 | BIM inspeksiya (Faza 19): React / React Three Fiber / `@thatopen/components`, `@thatopen/fragments` qo'shilmadi; daraxt, inspektor, izolyatsiya, shaffoflik, ajratish, kesim va o'lchash mavjud `three` r187 + `web-ifc` 0.0.81 bilan `frontend/js/bim/` modullarida; element ma'lumoti so'ralganda faqat IFC fayldan o'qiladi, yo'q qiymat "Mavjud emas"; hisoblangan o'lcham alohida belgilanadi; tashqi element faqat `IsExternal` bo'yicha | Frontend yig'ish bosqichisiz (npm / bundler yo'q) — `@thatopen` va React buni talab qiladi, ya'ni arxitektura o'zgarishi va yangi qaramliklar; kerakli asboblarning hammasi three.js va web-ifc da bor. Holat bitta joyda (`engine.js` `update()`): qavat filtri, yashirish, izolyatsiya va tashqi elementlar bir-biriga xalaqit bermaydi. Ajratish asl matritsadan hisoblanadi — tiklash aniq. Ray kesim tekisligini hisobga olmagani uchun kesilgan qismdagi urilish tashlanadi. **Cheklov:** katta modelda alohida mesh'lar (Fragments kerak bo'lsa — alohida qaror) |
| D31 | Jamoa (Faza 18): egasi `Company.user` bo'lib qoladi, xodimlar `sites.CompanyMember` (prorab — ob'ektlar bilan, hisobchi — hammasi); ruxsat serverda `CompanyRole` bilan — har view `roles` ni metod bo'yicha e'lon qiladi, e'lon qilinmagani faqat egasiga; ob'ekt `sites_of` orqali qidiriladi; vaqtinchalik parolni server yaratadi, almashtirilguncha boshqa API yopiq; arxiv — `is_active=False` + refresh'lar qora ro'yxatga | Egasini a'zolarga ko'chirmaslik — bitta egasi OneToOne bilan kafolatlangan, ma'lumot takrorlanmaydi, ko'chirish migratsiyasi yo'q. Sukut — "faqat egasi": yangi API unutilsa xodimlarga yopiq qoladi (va test barcha API'lar `CompanyRole` bilan ekanini tekshiradi). Biriktirilmagan ob'ekt 404 — raqib ob'ekti bilan bir xil. Parolni egasi o'ylamaydi — kuchsiz parol bo'lmaydi; almashtirilgach egasi bilgan parol bilan ochilgan sessiyalar ham yopiladi. Prorab narxni ko'radi — kirimni nakladnoy narxi bilan o'zi yozadi. **Cheklov:** "kim kiritdi" jurnali yo'q; egasining akkaunti o'chsa xodim `User` qatorlari qoladi (hech narsaga kira olmaydi) |
| D30 | Haqiqiy 3D (Faza 17): IFC geometriyasi **brauzerda** `web-ifc` (WebAssembly) bilan o'qiladi va `three.js` bilan chiziladi; ikkalasi `frontend/vendor/` da (CDN yo'q); faqat tugma bosilganda yuklanadi; CSP ga faqat `'wasm-unsafe-eval'` qo'shildi; element qavatga STEP id orqali bog'lanadi (`BimModel.storeys[].step_id`, migratsiya bilan bor modellar to'ldirildi); sxematik SVG (D21) zaxira sifatida qoladi | Serverda geometriya hisoblash `ifcopenshell` kabi og'ir kutubxona talab qilardi; brauzerda — server yuki yo'q va fayl allaqachon `/bim/file/` da. CDN o'rniga loyiha ichida — tashqi manbaga bog'liqlik va CSP istisnosi yo'q. `'unsafe-eval'` emas, `'wasm-unsafe-eval'` — JS `eval` taqiqlangan qoladi. Import map inline skript talab qilgani uchun `OrbitControls` importi nisbiy yo'lga o'zgartirildi (bitta qator, izohli). Qavatni nom bilan emas, STEP id bilan bog'lash — nomlar takrorlanishi mumkin. **Cheklov:** har geometriya alohida mesh; ~10 MB, gzip'siz; WebGL yo'q bo'lsa faqat sxema |
| D29 | Buyurtmalar (Faza 16): `Supplier` kompaniyaga tegishli (o'chirilmaydi, arxivlanadi); `PurchaseOrder` — bitta material, bitta yetkazib beruvchi, to'liq keladi yoki bekor qilinadi; `site` maydoni yo'q (ob'ekt = `material.site`); holat ↔ `movement` / `cancelled_at` CHECK bilan; "Keldi" bitta tranzaksiyada buyurtma narxi bilan `MaterialMovement` (kirim) yaratadi va unga `OneToOne` (RESTRICT) bog'lanadi; buyurtma qatori `select_for_update(of=self)` bilan qulflanadi; yopilgan buyurtmaga amal — `OrderStateError` → 409; budjetda ochiq buyurtmalar "kutilayotgan" (`ordered_usd`), sarflanganga kirmaydi | Foydalanuvchi qarorlari (Q1–Q4, `PROGRESS.md`). Kelgan buyurtma oddiy kirim bo'lgani uchun qoldiq, "necha kunga yetadi" va budjet hech qanday o'zgarishsiz uni hisobga oladi va ikki marta sanalmaydi. RESTRICT: buyurtma kirimini alohida o'chirib bo'lmaydi, lekin material yoki akkaunt o'chirilganda hammasi birga o'chadi. Begona va arxivdagi yetkazib beruvchiga bir xil javob — boshqa kompaniya id'si borligi oshkor bo'lmaydi. **Cheklov:** qisman yetkazish yo'q; xato "Keldi"ni qaytarib bo'lmaydi (tuzatish — "ishlatildi" yozuvi); buyurtmani tahrirlash yo'q (bekor qilib qaytadan beriladi) |
| D7 | MVP (`main.py`) o'chirilmaydi | Formula, prognoz va tavsiyalar mantiqi Django'ga ko'chirish uchun namuna |
