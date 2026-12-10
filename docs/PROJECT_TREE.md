# Loyiha daraxti (PROJECT_TREE)

Faqat Git'dagi fayllar. Git'ga kirmaydiganlar bu yerda yo'q: `venv/`, `backend/.env`, `backend/media/` (yuklangan
hujjatlar), `__pycache__/`. Har bir Django ilovasidagi `__init__.py`, `apps.py` va `migrations/` — Django'ning standart
qismlari, alohida izohlanmaydi.

## A. Haqiqiy fayl daraxti

```
arin-project/
├── claude.md                     Ish qoidalari (CLAUDE.md): rejalashtirish, test, hujjatlar, o'zbek tilida tushuntirish
├── README.md                     Loyiha haqida qisqacha va ishga tushirish
├── LICENSE                       Litsenziya
├── .gitignore                    Git'ga kirmaydiganlar: venv, .env, media, kesh
│
├── docs/                         Loyiha hujjatlari
│   ├── PROJECT_OVERVIEW.md       Maqsad, muammo, foydalanuvchilar, texnologiyalar
│   ├── ARCHITECTURE.md           Arxitektura, API ro'yxati, modellar, oqimlar, qarorlar (D1–D19)
│   ├── PROGRESS.md               Yo'l xaritasi, fazalar, vazifalar va ularning holati
│   └── PROJECT_TREE.md           Shu fayl
│
├── backend/                      Django + DRF + PostgreSQL (asosiy backend)
│   ├── manage.py                 Django buyruqlari: runserver, migrate, test ...
│   ├── requirements.txt          Backend kutubxonalari (Django, DRF, simplejwt, psycopg, pytest ...)
│   ├── pytest.ini                pytest sozlamasi (DJANGO_SETTINGS_MODULE)
│   ├── .env.example              .env namunasi: maxfiy kalit, DEBUG, PostgreSQL ulanishi (qiymatlarsiz)
│   │
│   ├── config/                   Loyiha sozlamalari
│   │   ├── settings.py           Sozlamalar; maxfiy qiymatlar faqat muhit o'zgaruvchilaridan; JWT, til, vaqt zonasi
│   │   ├── urls.py               Bosh URL'lar: /api/..., /admin/, / (frontend)
│   │   ├── views.py              Frontend'ni / da berish va CSP sarlavhasi
│   │   ├── middleware.py         So'rov hajmi chegarasi: Content-Length > 100 MB → 413, tana o'qilmasdan
│   │   └── asgi.py, wsgi.py      Serverga ulanish nuqtalari (standart)
│   │
│   ├── core/                     Bir nechta ilovaga umumiy yordamchilar
│   │   ├── storage.py            Yuklangan hujjatlar diskda qayerga va qanday (tasodifiy) nom bilan saqlanadi (.ifc ham)
│   │   └── validators.py         Hujjat tekshiruvi: turi mazmunidan aniqlanadi; hujjat ≤ 10 MB, loyiha chizmasi — PDF ≤ 50 MB, IFC (IFC2X3/IFC4) ≤ 50 MB
│   │
│   ├── accounts/                 Foydalanuvchi va kirish
│   │   ├── models.py             User (rol: admin / company)
│   │   ├── serializers.py        Ro'yxatdan o'tish: akkaunt + kompaniya + ob'ekt (+ ixtiyoriy litsenziya, chizmalar) bitta tranzaksiyada
│   │   ├── views.py              register, login, refresh, logout, me
│   │   ├── urls.py               /api/auth/...
│   │   ├── permissions.py        Rolga qarab ruxsat (IsPlatformAdmin, IsCompany — faqat egasi; xodimlar uchun sites/permissions.py)
│   │   └── admin.py              Django admin panelidagi ko'rinish
│   │
│   ├── companies/                Kompaniya
│   │   ├── models.py             Company: nomi, STIR, rahbar, aloqa, guvohnoma fayli, ixtiyoriy litsenziya
│   │   └── admin.py
│   │
│   ├── sites/                    Qurilish ob'ekti arizasi, admin tekshiruvi, kompaniyaning keyingi arizalari
│   │   ├── models.py             ConstructionSite: manzil, koordinata, qavatlar, muddat, ixtiyoriy loyiha chizmalari, holat; tasdiqlash / rad etish; SiteReview — qarorlar tarixi; SiteChange — tasdiqdan keyingi tahrirlar tarixi; CompanyMember — kompaniya xodimi (prorab / hisobchi) va jamoa qoidalari (add_member, edit_member, set_member_active, reset_member_password)
│   │   ├── application.py        Ob'ekt maydonlari va qoidalari (ro'yxatdan o'tish, yangi ob'ekt, qayta yuborish uchun bitta); NewSiteSerializer, resubmit_site
│   │   ├── editing.py            Tasdiqlangan ob'ektni tahrirlash: SiteEditSerializer, edit_site (qulf, tarix, site_edited), details / changes javoblari
│   │   ├── serializers.py        Admin uchun ro'yxat, to'liq ariza, hujjat turlari (5 ta), rad etish sababi
│   │   ├── views.py              /api/admin/sites/... (faqat admin), /api/sites/, /api/sites/{id}/application/, /details/, /changes/ (kompaniya)
│   │   ├── urls.py               /api/admin/... marshrutlari
│   │   ├── company_urls.py       /api/sites/ (yangi ariza), /api/sites/{id}/application/, /details/, /changes/ — management.urls'dan oldin
│   │   ├── journal.py            Faza 22: jamoa amallari jurnal matnlari (parolsiz)
│   │   ├── team_urls.py          /api/team/... — egasining jamoa API'si (Faza 18)
│   │   ├── satellite.py          Admin uchun sun'iy yo'ldosh tasviri havolasi (Esri)
│   │   ├── signals.py            site_approved va site_edited signallari — boshqa ilovalar import qilmasdan javob beradi
│   │   ├── permissions.py        Faza 18: role_of, company_of, sites_of, CompanyRole (rollar jadvali), HasApprovedSite
│   │   └── admin.py
│   │
│   ├── management/               Tasdiqlangan ob'ektni boshqarish (Faza 7, BIM — Faza 9, ish haqi — Faza 10, budjet — Faza 11, buyurtmalar — Faza 16)
│   │   ├── models.py             Floor, Worker, Attendance, Material, MaterialMovement, SiteCostRates, BimModel, WorkerSalary, PayrollMonth, PayrollLine, PayrollPayment, ExchangeRate, SiteExpense, Supplier, PurchaseOrder va biznes qoidalari (save_bim, set_salary, close_month, add_payment, set_rate, add_expense, site_payroll, budget_of, place_order, receive_order, cancel_order)
│   │   ├── payroll.py            Ish haqi hisobi — sof funksiya (bazasiz): asosiy, ortiqcha ish, ob'ektlar ulushi
│   │   ├── ifc.py                IFC (STEP) o'quvchi, kutubxonasiz: binolar → qavatlar → elementlar soni
│   │   ├── schedule.py           Reja va prognoz — sof funksiyalar (bazasiz, soatsiz)
│   │   ├── costs.py              Kechikish narxi — sof funksiya
│   │   ├── budget.py             Budjet hisobi — sof funksiya: oy × tur xarajatlari USD da, kurssiz oylar, narxsiz kirimlar, ochiq buyurtmalar (kutilayotgan), ogohlantirishlar
│   │   ├── journal.py            Faza 22: jurnal matnlari (materiallar, daftar, buyurtmalar, davomat, qavatlar, ishchilar, oylik, ish haqi, kurs, xarajatlar, narxlar, ta'minotchilar)
│   │   ├── recommendations.py    Tavsiyalar qoidalari (budjet tavsiyalari ham) va /overview/ javobi
│   │   ├── serializers.py        Kompaniya ko'radigan JSON shakllari
│   │   ├── views.py              /api/sites/{id}/..., /api/workers/..., /api/suppliers/..., /api/payroll/..., /api/rates/... (yupqa: qoidalar models.py da)
│   │   ├── urls.py
│   │   ├── signals.py            Ariza tasdiqlanganda qavatlarni yaratadi
│   │   └── admin.py              Admin panelida faqat ko'rish
│   │
│   ├── activity/                 Faoliyat jurnali (Faza 22)
│   │   ├── models.py             ActivityEntry (o'zgarmas), record(), changes(), logged() — o'zgarish + yozuv bitta tranzaksiyada
│   │   ├── views.py, urls.py     GET /api/activity/: filtrlar, 50 tadan sahifa, prorabga faqat o'z ob'ektlari
│   │   ├── admin.py              Admin panelida faqat ko'rish
│   │   └── migrations/0001_initial.py
│   │
│   ├── locale/uz/LC_MESSAGES/    O'zbekcha xabarlar (django.po — matn, django.mo — kompilyatsiya qilingani)
│   │
│   └── tests/                    pytest testlari (1711 ta; testlarda tez parol hasheri — conftest.py)
│       ├── conftest.py, registration_payload.py   Umumiy sozlama va namunaviy ro'yxatdan o'tish ma'lumoti
│       ├── test_setup.py, test_frontend.py        Loyiha sozlamasi, PostgreSQL, frontend berilishi
│       ├── test_accounts.py, test_auth.py         User, JWT, rollar, throttling
│       ├── test_companies.py, test_sites.py, test_storage.py, test_validators.py   Modellar va fayllar
│       ├── test_registration_serializer.py, test_register_api.py                   Ro'yxatdan o'tish
│       ├── test_admin_review.py, test_admin_panel.py, test_admin_url.py, test_satellite.py   Admin tekshiruvi, admin manzili
│       ├── test_floors.py, test_floor_rules.py, test_floors_api.py, test_schedule.py   7A–7B
│       ├── test_workers.py, test_workforce.py, test_workforce_api.py                7C
│       ├── test_materials.py, test_material_rules.py, test_materials_api.py         7D
│       ├── test_cost_rates.py, test_costs.py, test_recommendations.py, test_overview_api.py   7E
│       ├── test_ifc.py, test_bim_model.py, test_bim_rules.py, test_bim_api.py      Faza 9 (BIM)
│       ├── test_bim_step_ids.py                   Faza 17: qavat STEP id'lari va migratsiya 0015
│       ├── test_bim_elements.py, test_bim_elements_api.py   Faza 20: elementlar (GlobalId), holat qoidalari, dalillar, API
│       ├── test_bim_versions.py, test_bim_versions_api.py   Faza 21: barmoq izi, versiyalar, solishtirish, tiklash, API
│       ├── test_activity.py, test_activity_materials.py, test_activity_site_work.py, test_activity_office.py, test_activity_api.py   Faza 22: jurnal modeli, har bo'lim yozuvlari, qo'riqchi test, API
│       ├── test_company_member.py, test_team_permissions.py, test_team_api.py, test_password_change.py   Faza 18 (jamoa)
│       ├── test_worker_salary.py, test_payroll_month.py, test_payroll.py, test_payroll_rules.py,
│           test_payroll_payment.py, test_payroll_api.py                             Faza 10 (ish haqi)
│       ├── test_exchange_rate.py, test_movement_price.py, test_site_expense.py, test_site_payroll.py,
│           test_budget.py, test_budget_api.py, test_budget_tips.py                  Faza 11 (budjet)
│       └── test_suppliers.py, test_purchase_orders.py, test_order_rules.py, test_orders_api.py,
│           test_order_budget.py                                                     Faza 16 (buyurtmalar)
│
├── frontend/                     Oddiy HTML/CSS/JS (build yo'q), Django / da beradi
│   ├── index.html                Yagona sahifa qobig'i
│   ├── favicon.svg
│   ├── css/app.css               Butun ko'rinish (Faza 15): ranglar / oraliqlar tokenlari, tungi mavzu, komponentlar, sahifalar, telefon (inline style yo'q — CSP)
│   ├── fonts/InterVariable.woff2 Inter shrifti (loyiha ichida, CDN yo'q)
│   ├── licenses/                 INTER-OFL.txt (shrift), LUCIDE.txt (ikonkalar), THREE-MIT.txt, WEB-IFC-MPL-2.0.md (3D kutubxonalar)
│   ├── vendor/                   Faza 17: loyiha ichidagi 3D kutubxonalar (CDN yo'q, faqat tugma bosilganda yuklanadi)
│   │   ├── three/                three.module.js, three.core.js (r187), OrbitControls.js (import nisbiy yo'lga — CSP)
│   │   └── web-ifc/              web-ifc-api.js, web-ifc.wasm (0.0.81) — IFC geometriyasini brauzerda o'qiydi
│   └── js/
│       ├── app.js                Kirish nuqtasi: qobiq, sessiya, router
│       ├── router.js             #/manzil → sahifa; rol va jamoa roli tekshiruvi, majburiy parol sahifasi (qulaylik uchun, himoya serverda)
│       ├── api.js                Backend bilan barcha aloqa: token, avtomatik refresh, xatolar
│       ├── session.js            Kim kirgani, yuqori paneldagi foydalanuvchi qismi va kompaniyaning chap menyusi; can() va rollar jadvali (Faza 18)
│       ├── dom.js                h() — elementlar, svg() — SVG elementlar (matn har doim matn bo'lib qoladi: XSS himoyasi)
│       ├── icons.js              Lucide ikonkalari (inline SVG), ARIN logosi, avatar uchun bosh harflar
│       ├── ui.js                 Faqat ko'rinish bloklari: skeleton, bo'sh holat, ko'rsatkich kartasi, aylana, bar / ustun diagramma, fayl zonasi, kirish sahifasi paneli
│       ├── format.js             Sana va son formatlari
│       ├── site-form.js          Ob'ekt formasi maydonlari va yordamchilari (ro'yxatdan o'tish, yangi ob'ekt, tuzatish); muddat > boshlanish tekshiruvi
│       ├── validation.js         Brauzerning o'z validatsiya xabarlari o'zbekcha (butun ilova uchun bitta, app.js o'rnatadi)
│       ├── bim/                  BIM inspeksiya ko'ruvchisi (Faza 19; faqat site-bim-viewer.js ishlatadi)
│       │   ├── compare.js        Faza 21: versiyalar solishtiruvi — 3D o'zgarish ranglari va o'zgarishlar ro'yxati (karta va 3D uchun umumiy)
│       │   ├── engine.js         three.js + web-ifc yuklash, IFC → mesh'lar, kamera, tanlash, ko'rinish holati (yashirish, izolyatsiya, shaffof)
│       │   ├── ifc-data.js       Element ma'lumoti IFC dan: GlobalId, property set'lar, o'lchamlar (birlik bilan), materiallar, IsExternal
│       │   ├── status.js         Faza 20: inspektordagi "Holat va tekshiruvlar" va guruh holati (tugmalar — server actions)
│       │   ├── tree.js           Model daraxti: qavat → tur → element, ko'rsatish belgisi, "Faqat shu", holat nuqtasi, guruh "Holat"
│       │   ├── inspector.js      Inspektor paneli: IFC qiymatlari, "Mavjud emas", hisoblangan o'lcham alohida
│       │   └── tools.js          Ajratish, kesim tekisligi, o'lchash
│       ├── choices.js            Formalardagi tanlovlar, qavat holatlari, BIM element turlari (backend qiymatlari bilan bir xil)
│       └── pages/
│           ├── home.js, login.js, register.js, my-applications.js   Umumiy (mehmon sahifasi: hero + imkoniyatlar, namuna rasm) va kompaniya sahifalari
│           ├── site-application.js   Kompaniya: yangi ob'ekt arizasi (#/my/new), bitta ariza va tarix, rad etilganini tuzatish (#/my/sites/{id})
│           ├── admin-list.js, admin-detail.js                       Admin: arizalar ro'yxati va bitta ariza (qarorlar va tahrirlar tarixi bilan)
│           ├── payroll.js            "Ish haqi": oy, sozlamalar, ishchilar summasi, oyni yopish, to'lovlar, oylik belgilash
│           ├── site-nav.js           Ob'ekt sahifalarining umumiy tepasi (bo'limlar chap menyuda — session.js)
│           ├── site.js               "Qavatlar": bino, qavat amallari, prognoz
│           ├── site-overview.js      "Qavatlar" tepasi: tavsiyalar, kechikish narxi, narxlar formasi
│           ├── workers.js            "Ishchilar"
│           ├── attendance.js, attendance-week.js   "Davomat": kunlik varaq va haftalik ko'rinish
│           ├── materials.js, material.js           "Materiallar": ro'yxat va bitta material daftari (kirim narxi bilan, buyurtma berish)
│           ├── orders.js             "Buyurtmalar": ob'ekt buyurtmalari (Keldi / Bekor qilish) va kompaniyaning yetkazib beruvchilari
│           ├── activity.js           "Jurnal": kim / qachon / nima, filtrlar manzilda (#/activity?site=…), "Yana yuklash"
│           ├── team.js               "Jamoa" (faqat egasi): xodim qo'shish, rol / ob'ektlar, arxiv, parolni tiklash
│           ├── password.js           "Parolni o'zgartirish"; vaqtinchalik parol bilan kirgan xodim uchun majburiy
│           ├── site-details.js       "Ma'lumotlar": tasdiqlangan ob'ektni tahrirlash (sabab bilan), o'zgarishlar tarixi, o'zgarmaydigan ma'lumotlar
│           ├── budget.js             "Budjet": umumiy holat, turlar, oylar (kurs kiritish), boshqa xarajatlar daftari
│           ├── site-bim.js           "BIM": IFC yuklash (yangi versiya, izoh bilan), bino tanlash, qavatlar va model jadvali
│           ├── site-bim-versions.js  "BIM" ichida: "Versiyalar" kartasi — ro'yxat, yuklab olish, 3D da ko'rish, tiklash, solishtirish
│           ├── site-bim-3d.js        "BIM" ichida: izometrik SVG bino, qavat rangi — 4D holat, qavat tafsiloti (zaxira)
│           └── site-bim-viewer.js    "BIM" ichida: haqiqiy 3D karta — asboblar paneli, daraxt / 3D / inspektor joylashuvi (js/bim/ ni ulaydi)
│
└── MVP (FastAPI) — EXISTING AT INITIAL AUDIT, faqat namuna, o'zgartirilmaydi
    ├── main.py                   FastAPI ilova (SQLite)
    ├── static/                   app.html, bim.html (3D, three.js), camera.html; vendor/ — tashqi JS kutubxonalar
    ├── simulator.py              Qurilish maydoni simulyatori
    ├── samples/                  Namuna IFC (BIM) fayllar va ularning generatori (Django testlari ham namuna_bino / navroz_majmuasi / geometriya_bino dan foydalanadi; geometriya_bino — Faza 17, haqiqiy shakllar bilan; Faza 19 dan materiallar, property set'lar, o'lchamlar)
    ├── database.sql              Dastlabki jadval eskizi (ma'lumotsiz)
    ├── tests/test_arin.py        MVP testlari
    ├── requirements.txt, requirements-dev.txt   MVP kutubxonalari (backend/requirements.txt dan alohida)
    └── start.bat                 MVP'ni ishga tushirish
```

## B. Bog'liqlik daraxti

```
frontend (brauzer)
└── HTTP /api/...
    ├── accounts ──► User
    ├── sites ──────► companies ──► accounts
    └── management ─► sites ──► companies ──► accounts
                         └──────────────────────────────► PostgreSQL
```

- Har bir ilova faqat o'ngdagilarga tayanadi, aylanma import yo'q.
- `sites` qavatlar yaratilishini `management` ni import qilmasdan `site_approved` signali orqali bildiradi; tahrirda qavatlar soni / boshlanish sanasi `site_edited` signali orqali `Floor.follow_site_edit` ga yetadi.
- `core` (fayl saqlash va tekshiruv) — `companies`, `sites` va `management` (IFC: `validate_ifc`, `management/ifc.py` sxema regex'i) ishlatadi.
- Frontend: `site-bim.js` → `site-bim-3d.js` → `choices.js`, `dom.js` (`svg()`); `site-bim.js` → `site-bim-versions.js` → `bim/compare.js` (→ `bim/status.js`, `bim/ifc-data.js`); `site-bim.js` → `site-bim-viewer.js` → `bim/compare.js`, `bim/engine.js` (→ `vendor/` dinamik import), `bim/tree.js`, `bim/inspector.js` → `bim/ifc-data.js` (→ `choices.js`), `bim/tools.js`; `api.js` (`apiBlob`); `site.js` ham `choices.js` dagi `elementsText` ni ishlatadi — sahifalar bir-birini aylanma import qilmaydi.

## C. Funksiya oqimi: kechikish narxi

```
Brauzer: "Qavatlar" sahifasi (site.js → site-overview.js)
  ↓ GET /api/sites/{id}/overview/  (api.js, JWT bilan)
management/urls.py → OverviewView (views.py)
  ↓ get_site(): faqat o'z kompaniyasi (begona → 404), faqat tasdiqlangan (aks holda 403)
recommendations.overview_payload() → site_overview()
  ├── site_schedule()            → schedule.py: prognoz, kechikish kunlari
  ├── labor_hours_per_day()      → models.py: davomatdan kuniga o'rtacha soat
  ├── delay_cost()               → costs.py: qismlar va jami (noma'lum → null)
  └── qoidalar                   → tavsiyalar ro'yxati
  ↓ Django ORM
PostgreSQL
  ↓ JSON
Brauzer: tavsiyalar va "Kechikish narxi" kartasi chiziladi
```
