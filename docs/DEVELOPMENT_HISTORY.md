# Rivojlanish tarixi (DEVELOPMENT_HISTORY)

Fayllar va o'zgarishlar xronologiyasi. Hujjat hozirgi daraxtga moslab qayta tartiblanmaydi. Hozirgi tuzilma
`docs/PROJECT_TREE.md` da.

## Manbalar va ishonchlilik

| Manba | Nima beradi | Ishonchliligi |
|---|---|---|
| Ish sessiyasi yozuvi (Claude Code, 2026-11-10 dan) | Har fayl qachon yaratilgan (Write) yoki qaysi buyruq yaratgan (`startproject`, `startapp`, `makemigrations`, `curl`, `mv`); keyingi o'zgarishlar | Asosiy manba, aniq vaqt bilan |
| Git tarixi | Faqat "Initial commit" (2026-11-10 21:36) va 2026-12-02 dagi 4 ta commit | Fayllarning paydo bo'lish tartibini bermaydi: hamma narsa bir kunda commit qilingan |
| Fayl tizimi sanasi | Faqat `claude.md` uchun (boshqa manba yo'q) | Past: `git switch` va qayta yozishlar sanani o'zgartiradi. Jadvalda `*` bilan belgilangan |

- Vaqtlar **Toshkent vaqtida** (UTC+5).
- **"Yaratilgan"** — fayl birinchi marta yozilgan payt. Faza shu paytdan keyin ham davom etgan bo'lishi mumkin.
- **Holat:**
  - `ACTIVE` — yaratilgandan keyin o'zgartirilgani yozuvda topilmadi.
  - `MODIFIED` — keyin o'zgartirilgan: Edit vositasi, yoki terminal skriptida faylga yozish (`p = "…"`, `rep/sub("…")`, `>>`, `sed -i`).
  - Terminal orqali o'zgarishlar avtomatik qidirildi, shuning uchun bitta-ikkita `ACTIVE` fayl aslida o'zgargan bo'lishi mumkin.
- **EXISTING AT INITIAL AUDIT** — sessiya yozuvi boshlanishidan oldin bor bo'lgan fayl (faqat `database.sql`).

## Fazalar xronologiyasi

| Davr (Toshkent) | Bosqich | Nima bo'ldi |
|---|---|---|
| 2026-11-10 21:36 | Repozitoriy | GitHub'da "Initial commit": `LICENSE`, `README.md`, `.gitignore` |
| 2026-11-10 22:51 — 11-11 09:03 | MVP (FastAPI) | `main.py` (SQLite), `static/` (boshqaruv paneli, 3D BIM, kamera), simulyator, IFC namunalar, `start.bat` |
| 2026-11-11 20:22 | — | Eski `docs/` papkasidagi `.docx` hujjat Ish stoliga ko'chirildi, papka o'chirildi |
| 2026-11-23 23:37 — 11-24 00:36 | MVP | MVP testlari (`tests/test_arin.py`), `requirements-dev.txt`; `LOYIHA_XARITASI.md` |
| 2026-11-24 10:05 | FastAPI qayta tuzish | `backend/app/...` skeleti (keyin 0.1 da o'chirildi) |
| 2026-11-27 * | Rejalashtirish | `claude.md` — ish qoidalari (foydalanuvchi qo'shgan) |
| 2026-11-30 10:22 | Faza 0 (0.1) | FastAPI uchun yaratilgan `backend/`, `frontend/` o'chirildi; Django'ga o'tish qarori |
| 2026-12-01 09:38 — 09:44 | Faza 0 | `docs/PROJECT_OVERVIEW.md`, `ARCHITECTURE.md`, `PROGRESS.md` |
| 2026-12-01 09:48 — 10:22 | Faza 1 | Django loyihasi, `.env`, PostgreSQL, pytest |
| 2026-12-01 11:01 — 11:02 | Faza 2 | `accounts`, `User` + rol |
| 2026-12-02 00:18 — 01:00 | Faza 3 | Fayl tekshiruvi, `companies`, `sites`, ro'yxatdan o'tish API |
| 2026-12-02 01:04 — 01:31 | Faza 4 | JWT, ruxsatlar, rate limit |
| 2026-12-02 01:40 — 01:48 | Faza 5 | Admin tekshiruvi API |
| 2026-12-02 01:59 — 02:00 | Faza 6 | Sun'iy yo'ldosh tasviri |
| 2026-12-02 02:08 — 08:20 | Faza F | Frontend (F1–F10), o'zbekcha xabarlar (F6.1) |
| 2026-12-02 08:53 — 16:34 | Faza 7 | 7A qavatlar → 7B prognoz → 7C ishchilar va davomat → 7D materiallar → 7E kechikish narxi va tavsiyalar |
| 2026-12-02 19:04 — 19:39 | Git | 4 ta commit, `feat/django-backend` va `main` GitHub'ga yuborildi |
| 2026-12-02 19:41 | Faza 0 (0.5–0.7) | `docs/PROJECT_TREE.md`, shu fayl, `docs/CHANGELOG.md` |
| 2026-12-02 20:42 | Faza 0 (0.8) | `LOYIHA_XARITASI.md` o'chirildi |
| 2026-12-02 (8.1–8.2 vaqti noma'lum); 21:03 — 22:15 | Faza 8 | Ixtiyoriy litsenziya va loyiha chizmalari: validator, modellar va migratsiyalar, ro'yxatdan o'tish, so'rov hajmi chegarasi, admin API, frontend |
| 2026-12-02 23:28 — 12-03 00:33 | Faza 9 | BIM: IFC o'quvchi, `BimModel`, API, "BIM" bo'limi va izometrik 3D ko'rinish; keyin "Mening arizalarim" poyga xatosi tuzatildi |
| 2026-12-03 01:35 — 12-04 | Faza 10 | Ish haqi: oylik, oy sozlamalari va qatorlar, hisob funksiyasi, qoidalar va qulf, to'lovlar, API, "Ish haqi" sahifasi; kompaniya bo'limlari chap menyuga ko'chdi |
| 2026-12-07 22:19 — 12-08 | Faza 11 | Budjet nazorati: oy kursi, kirim narxi, boshqa xarajatlar daftari, ish haqining ob'ektlar ulushi, budjet hisobi, API, "Budjet" sahifasi, budjet tavsiyalari |
| 2026-12-08 00:58 — 15:20 | Faza 12 | Kompaniyaning keyingi arizalari: qarorlar tarixi (`SiteReview`), umumiy ob'ekt formasi va qoidalari, yangi ob'ekt arizasi, rad etilganini tuzatib qayta yuborish, API, "Yangi ob'ekt arizasi" va ariza sahifalari, admin sahifasida tarix |
| 2026-12-08 20:56 — 2026-12-09 14:20 | Faza 13 | Tasdiqlangan ob'ektni tahrirlash: tahrirlar tarixi (`SiteChange`), `edit_site` (qulf, faqat ish maydonlari), qavatlar soni va boshlanish sanasi qoidalari (`site_edited` signali), API, "Ma'lumotlar" sahifasi, BIM ogohlantirishi, admin sahifasida tahrirlar tarixi; shuningdek 12.10 — ariza yuborishga throttle |
| 2026-12-09 15:00 — 19:30 | Faza 14 | Brauzer testidan keyingi tuzatishlar: qavat faqat 100% da qabul, admin manzili `.env` dan, davomat boshlanishdan oldin emas, ishchi ismida `<` `>` yo'q, ro'yxatdan o'tish formasi, o'zbekcha 404 va validatsiya xabarlari |
| 2026-12-09 20:30 — 22:17 | Faza 15 | Dizaynni yangilash (faqat ko'rinish): dizayn tizimi, Inter va Lucide loyiha ichida, yangi qobiq, sahifalar |
| 2026-12-09 22:55 — 2026-12-10 | Faza 16 | Material buyurtmalari: `Supplier`, `PurchaseOrder`, qoidalar (qulf bilan "Keldi"), API, budjetda kutilayotgan xarajat, tavsiyalar, "Buyurtmalar" bo'limi |
| 2026-12-10 08:51 — 2026-12-10 | Faza 17 | Haqiqiy IFC geometriyasi: `three.js` + `web-ifc` loyiha ichida, CSP `wasm-unsafe-eval`, qavat `step_id`, brauzerdagi 3D ko'ruvchi |
| 2026-12-10 — 2026-12-10 | Faza 18 | Kompaniya jamoasi: `CompanyMember`, `company_of` / `sites_of` / `CompanyRole`, jamoa API, majburiy parol almashtirish, rolga qarab frontend |
| 2026-12-10 — 2026-12-10 | Faza 19 | BIM inspeksiya ko'ruvchisi (faqat frontend): `js/bim/` — daraxt, inspektor, yashirish / izolyatsiya, shaffoflik, ajratish, kesim, o'lchash; namuna IFC ga xossalar |
| 2026-12-10 — 2026-12-10 | Faza 20 | BIM elementlari: GlobalId bo'yicha element qatorlari, holat o'tishlari (qaror — faqat egasi), tekshiruv tarixi va dalil fayllari; 3D da element holati rangi |
| 2026-12-10 — 2026-12-10 | Faza 21 | BIM model versiyalari: element barmoq izi, har yuklash — versiya, solishtirish, eski versiyani ko'rish va tiklash |
| 2026-12-10 21:49 — 22:10 | Faza 22 | Faoliyat jurnali: `activity` ilovasi (`ActivityEntry`, `logged()`), har o'zgartiruvchi API jurnalga, `GET /api/activity/`, "Jurnal" sahifasi; `BimInspection.author` → `RESTRICT` |

## Fayllar tarixi

Tartib — yaratilish vaqti bo'yicha. 0.6 paytida Git'dagi 141 ta fayl va `docs/PROJECT_TREE.md`; shu fayl (F143); `docs/CHANGELOG.md` (F144, 0.6 da jadvalga tushmay qolgan edi); keyin Faza 8 da yaratilganlar (F145–F147). Keyin o'chirilganlar jadvalda qoladi, holati DELETED.

| ID | Fayl | Yaratilgan (Toshkent) | Faza | Manba | Holat |
|---|---|---|---|---|---|
| F001 | `database.sql` | EXISTING AT INITIAL AUDIT | MVP (FastAPI) | birinchi kuzatuvdan (2026-11-10) oldin bor edi | ACTIVE |
| F002 | `.gitignore` | 2026-11-10 21:36 | Repozitoriy | Git: "Initial commit"; 22:57 da qayta yozilgan | MODIFIED |
| F003 | `LICENSE` | 2026-11-10 21:36 | Repozitoriy | Git: "Initial commit" (GitHub) | ACTIVE |
| F004 | `README.md` | 2026-11-10 21:36 | Repozitoriy | Git: "Initial commit"; 22:57 da qayta yozilgan | MODIFIED |
| F005 | `static/vendor/OrbitControls.js` | 2026-11-10 22:51 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F006 | `static/vendor/three.min.js` | 2026-11-10 22:51 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F007 | `main.py` | 2026-11-10 22:52 | MVP (FastAPI) | Write | MODIFIED |
| F008 | `requirements.txt` | 2026-11-10 22:52 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F009 | `simulator.py` | 2026-11-10 22:55 | MVP (FastAPI) | Write | ACTIVE |
| F010 | `static/bim.html` | 2026-11-10 22:55 | MVP (FastAPI) | buyruq (yozuvda) | RENAMED (static/index.html dan) |
| F011 | `static/app.html` | 2026-11-10 23:11 | MVP (FastAPI) | Write | MODIFIED |
| F012 | `samples/namuna_bino.ifc` | 2026-11-11 00:10 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F013 | `static/vendor/BufferGeometryUtils.js` | 2026-11-11 08:24 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F014 | `static/camera.html` | 2026-11-11 08:35 | MVP (FastAPI) | Write | MODIFIED |
| F015 | `static/vendor/qrcode.js` | 2026-11-11 08:35 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F016 | `start.bat` | 2026-11-11 08:39 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F017 | `samples/generate_majmua_ifc.py` | 2026-11-11 09:03 | MVP (FastAPI) | Write | MODIFIED |
| F018 | `samples/navroz_majmuasi.ifc` | 2026-11-11 09:03 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F019 | `tests/test_arin.py` | 2026-11-23 23:37 | MVP (FastAPI) | Write | ACTIVE |
| F020 | `requirements-dev.txt` | 2026-11-23 23:38 | MVP (FastAPI) | buyruq (yozuvda) | ACTIVE |
| F021 | `LOYIHA_XARITASI.md` | 2026-11-24 00:36 | Rejalashtirish | Write | DELETED (2026-12-02, 0.8) |
| F022 | `claude.md` | 2026-11-27 22:01 * | Rejalashtirish | foydalanuvchi qo'shgan; sana faqat fayl tizimidan | ACTIVE |
| F023 | `docs/PROJECT_OVERVIEW.md` | 2026-12-01 09:38 | Faza 0 | Write | ACTIVE |
| F024 | `docs/ARCHITECTURE.md` | 2026-12-01 09:42 | Faza 0 | Write | MODIFIED |
| F025 | `docs/PROGRESS.md` | 2026-12-01 09:44 | Faza 0 | Write | MODIFIED |
| F026 | `backend/requirements.txt` | 2026-12-01 09:48 | Faza 1 | Write | ACTIVE |
| F027 | `backend/config/__init__.py` | 2026-12-01 09:49 | Faza 1 | buyruq (yozuvda) | ACTIVE |
| F028 | `backend/config/asgi.py` | 2026-12-01 09:49 | Faza 1 | buyruq (yozuvda) | ACTIVE |
| F029 | `backend/config/settings.py` | 2026-12-01 09:49 | Faza 1 | buyruq (yozuvda) | MODIFIED |
| F030 | `backend/config/urls.py` | 2026-12-01 09:49 | Faza 1 | buyruq (yozuvda) | MODIFIED |
| F031 | `backend/config/wsgi.py` | 2026-12-01 09:49 | Faza 1 | buyruq (yozuvda) | ACTIVE |
| F032 | `backend/manage.py` | 2026-12-01 09:49 | Faza 1 | buyruq (yozuvda) | ACTIVE |
| F033 | `backend/.env.example` | 2026-12-01 09:53 | Faza 1 | Write | MODIFIED |
| F034 | `backend/pytest.ini` | 2026-12-01 10:22 | Faza 1 | Write | ACTIVE |
| F035 | `backend/tests/test_setup.py` | 2026-12-01 10:22 | Faza 1 | Write | ACTIVE |
| F036 | `backend/accounts/__init__.py` | 2026-12-01 11:01 | Faza 2 | buyruq (yozuvda) | ACTIVE |
| F037 | `backend/accounts/apps.py` | 2026-12-01 11:01 | Faza 2 | buyruq (yozuvda) | ACTIVE |
| F038 | `backend/accounts/migrations/0001_initial.py` | 2026-12-01 11:01 | Faza 2 | buyruq (yozuvda) | ACTIVE |
| F039 | `backend/accounts/migrations/__init__.py` | 2026-12-01 11:01 | Faza 2 | buyruq (yozuvda) | ACTIVE |
| F040 | `backend/accounts/models.py` | 2026-12-01 11:01 | Faza 2 | Write | ACTIVE |
| F041 | `backend/accounts/admin.py` | 2026-12-01 11:02 | Faza 2 | Write | ACTIVE |
| F042 | `backend/tests/test_accounts.py` | 2026-12-01 11:02 | Faza 2 | Write | ACTIVE |
| F043 | `backend/core/__init__.py` | 2026-12-02 00:18 | Faza 3 | Write | ACTIVE |
| F044 | `backend/core/validators.py` | 2026-12-02 00:18 | Faza 3 | Write | MODIFIED |
| F045 | `backend/tests/test_validators.py` | 2026-12-02 00:18 | Faza 3 | Write | MODIFIED |
| F046 | `backend/core/storage.py` | 2026-12-02 00:21 | Faza 3 | Write | ACTIVE |
| F047 | `backend/tests/test_storage.py` | 2026-12-02 00:21 | Faza 3 | Write | ACTIVE |
| F048 | `backend/companies/__init__.py` | 2026-12-02 00:23 | Faza 3 | buyruq (yozuvda) | ACTIVE |
| F049 | `backend/companies/apps.py` | 2026-12-02 00:23 | Faza 3 | buyruq (yozuvda) | ACTIVE |
| F050 | `backend/companies/migrations/0001_initial.py` | 2026-12-02 00:23 | Faza 3 | buyruq (yozuvda) | ACTIVE |
| F051 | `backend/companies/migrations/__init__.py` | 2026-12-02 00:23 | Faza 3 | buyruq (yozuvda) | ACTIVE |
| F052 | `backend/companies/models.py` | 2026-12-02 00:23 | Faza 3 | Write | MODIFIED |
| F053 | `backend/tests/test_companies.py` | 2026-12-02 00:24 | Faza 3 | Write | MODIFIED |
| F054 | `backend/sites/__init__.py` | 2026-12-02 00:26 | Faza 3 | buyruq (yozuvda) | ACTIVE |
| F055 | `backend/sites/apps.py` | 2026-12-02 00:26 | Faza 3 | buyruq (yozuvda) | ACTIVE |
| F056 | `backend/sites/migrations/__init__.py` | 2026-12-02 00:26 | Faza 3 | buyruq (yozuvda) | ACTIVE |
| F057 | `backend/sites/models.py` | 2026-12-02 00:26 | Faza 3 | Write | MODIFIED |
| F058 | `backend/sites/migrations/0001_initial.py` | 2026-12-02 00:27 | Faza 3 | buyruq (yozuvda) | ACTIVE |
| F059 | `backend/tests/test_sites.py` | 2026-12-02 00:30 | Faza 3 | Write | MODIFIED |
| F060 | `backend/accounts/serializers.py` | 2026-12-02 00:35 | Faza 3 | Write | MODIFIED |
| F061 | `backend/tests/test_registration_serializer.py` | 2026-12-02 00:40 | Faza 3 | Write | MODIFIED |
| F062 | `backend/accounts/urls.py` | 2026-12-02 00:44 | Faza 3 | Write | MODIFIED |
| F063 | `backend/accounts/views.py` | 2026-12-02 00:44 | Faza 3 | Write | MODIFIED |
| F064 | `backend/tests/registration_payload.py` | 2026-12-02 00:49 | Faza 3 | Write | MODIFIED |
| F065 | `backend/tests/test_register_api.py` | 2026-12-02 00:49 | Faza 3 | Write | MODIFIED |
| F066 | `backend/companies/admin.py` | 2026-12-02 01:00 | Faza 3 | Write | MODIFIED |
| F067 | `backend/sites/admin.py` | 2026-12-02 01:00 | Faza 3 | Write | MODIFIED |
| F068 | `backend/tests/test_admin_panel.py` | 2026-12-02 01:00 | Faza 3 | Write | MODIFIED |
| F069 | `backend/tests/test_auth.py` | 2026-12-02 01:04 | Faza 4 | Write | MODIFIED |
| F070 | `backend/accounts/permissions.py` | 2026-12-02 01:30 | Faza 4 | Write | ACTIVE |
| F071 | `backend/tests/conftest.py` | 2026-12-02 01:31 | Faza 4 | Write | ACTIVE |
| F072 | `backend/sites/migrations/0002_constructionsite_reviewed_at_and_more.py` | 2026-12-02 01:40 | Faza 5 | buyruq (yozuvda) | ACTIVE |
| F073 | `backend/sites/permissions.py` | 2026-12-02 01:42 | Faza 5 | Write | ACTIVE |
| F074 | `backend/sites/serializers.py` | 2026-12-02 01:42 | Faza 5 | Write | MODIFIED |
| F075 | `backend/sites/urls.py` | 2026-12-02 01:42 | Faza 5 | Write | ACTIVE |
| F076 | `backend/sites/views.py` | 2026-12-02 01:42 | Faza 5 | Write | MODIFIED |
| F077 | `backend/tests/test_admin_review.py` | 2026-12-02 01:48 | Faza 5 | Write | MODIFIED |
| F078 | `backend/sites/satellite.py` | 2026-12-02 01:59 | Faza 6 | Write | ACTIVE |
| F079 | `backend/tests/test_satellite.py` | 2026-12-02 02:00 | Faza 6 | Write | ACTIVE |
| F080 | `backend/config/views.py` | 2026-12-02 02:08 | Faza F | Write | ACTIVE |
| F081 | `backend/tests/test_frontend.py` | 2026-12-02 02:08 | Faza F | Write | ACTIVE |
| F082 | `frontend/css/app.css` | 2026-12-02 02:08 | Faza F | Write | MODIFIED |
| F083 | `frontend/index.html` | 2026-12-02 02:08 | Faza F | Write | MODIFIED |
| F084 | `frontend/js/dom.js` | 2026-12-02 02:09 | Faza F | Write | ACTIVE |
| F085 | `frontend/favicon.svg` | 2026-12-02 02:10 | Faza F | Write | ACTIVE |
| F086 | `frontend/js/app.js` | 2026-12-02 02:10 | Faza F | Write | MODIFIED |
| F087 | `frontend/js/api.js` | 2026-12-02 02:12 | Faza F | Write | MODIFIED |
| F088 | `frontend/js/pages/home.js` | 2026-12-02 02:16 | Faza F | Write | ACTIVE |
| F089 | `frontend/js/router.js` | 2026-12-02 02:16 | Faza F | Write | MODIFIED |
| F090 | `frontend/js/session.js` | 2026-12-02 02:16 | Faza F | Write | ACTIVE |
| F091 | `frontend/js/pages/login.js` | 2026-12-02 02:19 | Faza F | Write | ACTIVE |
| F092 | `frontend/js/choices.js` | 2026-12-02 02:23 | Faza F | Write | MODIFIED |
| F093 | `frontend/js/pages/register.js` | 2026-12-02 02:24 | Faza F | Write | MODIFIED |
| F094 | `backend/companies/migrations/0002_alter_company_options.py` | 2026-12-02 02:35 | Faza F | buyruq (yozuvda) | ACTIVE |
| F095 | `backend/locale/uz/LC_MESSAGES/django.mo` | 2026-12-02 02:35 | Faza F | buyruq (yozuvda) | ACTIVE |
| F096 | `backend/locale/uz/LC_MESSAGES/django.po` | 2026-12-02 02:35 | Faza F | Write | MODIFIED |
| F097 | `backend/sites/migrations/0003_alter_constructionsite_options_and_more.py` | 2026-12-02 02:35 | Faza F | buyruq (yozuvda) | ACTIVE |
| F098 | `frontend/js/pages/my-applications.js` | 2026-12-02 02:38 | Faza F | Write | MODIFIED |
| F099 | `frontend/js/pages/admin-list.js` | 2026-12-02 08:12 | Faza F | Write | ACTIVE |
| F100 | `frontend/js/pages/admin-detail.js` | 2026-12-02 08:20 | Faza F | Write | MODIFIED |
| F101 | `backend/management/__init__.py` | 2026-12-02 08:53 | Faza 7 (7A) | buyruq (yozuvda) | ACTIVE |
| F102 | `backend/management/migrations/0001_initial.py` | 2026-12-02 08:53 | Faza 7 (7A) | buyruq (yozuvda) | ACTIVE |
| F103 | `backend/management/migrations/__init__.py` | 2026-12-02 08:53 | Faza 7 (7A) | buyruq (yozuvda) | ACTIVE |
| F104 | `backend/management/models.py` | 2026-12-02 08:53 | Faza 7 (7A) | Write | MODIFIED |
| F105 | `backend/management/admin.py` | 2026-12-02 08:54 | Faza 7 (7A) | Write | MODIFIED |
| F106 | `backend/tests/test_floors.py` | 2026-12-02 08:54 | Faza 7 (7A) | Write | MODIFIED |
| F107 | `backend/management/apps.py` | 2026-12-02 08:58 | Faza 7 (7A) | Write | ACTIVE |
| F108 | `backend/management/signals.py` | 2026-12-02 08:58 | Faza 7 (7A) | Write | ACTIVE |
| F109 | `backend/sites/signals.py` | 2026-12-02 08:58 | Faza 7 (7A) | Write | ACTIVE |
| F110 | `backend/management/migrations/0002_floors_for_approved_sites.py` | 2026-12-02 08:59 | Faza 7 (7A) | Write | ACTIVE |
| F111 | `backend/tests/test_floor_rules.py` | 2026-12-02 09:06 | Faza 7 (7A) | Write | MODIFIED |
| F112 | `backend/management/serializers.py` | 2026-12-02 09:10 | Faza 7 (7A) | Write | MODIFIED |
| F113 | `backend/management/urls.py` | 2026-12-02 09:10 | Faza 7 (7A) | Write | MODIFIED |
| F114 | `backend/management/views.py` | 2026-12-02 09:10 | Faza 7 (7A) | Write | MODIFIED |
| F115 | `backend/tests/test_floors_api.py` | 2026-12-02 09:13 | Faza 7 (7A) | Write | MODIFIED |
| F116 | `frontend/js/format.js` | 2026-12-02 09:30 | Faza 7 (7A) | Write | MODIFIED |
| F117 | `frontend/js/pages/site.js` | 2026-12-02 09:30 | Faza 7 (7A) | Write | MODIFIED |
| F118 | `backend/management/schedule.py` | 2026-12-02 10:04 | Faza 7 (7B) | Write | MODIFIED |
| F119 | `backend/tests/test_schedule.py` | 2026-12-02 10:04 | Faza 7 (7B) | Write | MODIFIED |
| F120 | `backend/management/migrations/0003_workers_and_attendance.py` | 2026-12-02 10:50 | Faza 7 (7C) | buyruq (yozuvda) | ACTIVE |
| F121 | `backend/tests/test_workers.py` | 2026-12-02 10:51 | Faza 7 (7C) | Write | MODIFIED |
| F122 | `backend/tests/test_workforce.py` | 2026-12-02 11:25 | Faza 7 (7C) | Write | MODIFIED |
| F123 | `backend/tests/test_workforce_api.py` | 2026-12-02 11:43 | Faza 7 (7C) | Write | ACTIVE |
| F124 | `frontend/js/pages/site-nav.js` | 2026-12-02 11:57 | Faza 7 (7C) | Write | MODIFIED |
| F125 | `frontend/js/pages/workers.js` | 2026-12-02 11:58 | Faza 7 (7C) | Write | MODIFIED |
| F126 | `frontend/js/pages/attendance.js` | 2026-12-02 12:04 | Faza 7 (7C) | Write | ACTIVE |
| F127 | `frontend/js/pages/attendance-week.js` | 2026-12-02 12:06 | Faza 7 (7C) | Write | MODIFIED |
| F128 | `backend/management/migrations/0004_materials.py` | 2026-12-02 12:31 | Faza 7 (7D) | buyruq (yozuvda) | MODIFIED |
| F129 | `backend/tests/test_materials.py` | 2026-12-02 12:31 | Faza 7 (7D) | Write | ACTIVE |
| F130 | `backend/tests/test_material_rules.py` | 2026-12-02 12:40 | Faza 7 (7D) | Write | MODIFIED |
| F131 | `backend/tests/test_materials_api.py` | 2026-12-02 12:55 | Faza 7 (7D) | Write | MODIFIED |
| F132 | `frontend/js/pages/materials.js` | 2026-12-02 13:08 | Faza 7 (7D) | Write | ACTIVE |
| F133 | `frontend/js/pages/material.js` | 2026-12-02 13:09 | Faza 7 (7D) | Write | MODIFIED |
| F134 | `backend/management/migrations/0005_cost_rates.py` | 2026-12-02 13:48 | Faza 7 (7E) | buyruq (yozuvda) | MODIFIED |
| F135 | `backend/tests/test_cost_rates.py` | 2026-12-02 13:54 | Faza 7 (7E) | Write | ACTIVE |
| F136 | `backend/management/costs.py` | 2026-12-02 16:11 | Faza 7 (7E) | Write | MODIFIED |
| F137 | `backend/tests/test_costs.py` | 2026-12-02 16:12 | Faza 7 (7E) | Write | MODIFIED |
| F138 | `backend/management/recommendations.py` | 2026-12-02 16:20 | Faza 7 (7E) | Write | MODIFIED |
| F139 | `backend/tests/test_recommendations.py` | 2026-12-02 16:21 | Faza 7 (7E) | Write | MODIFIED |
| F140 | `backend/tests/test_overview_api.py` | 2026-12-02 16:30 | Faza 7 (7E) | Write | MODIFIED |
| F141 | `frontend/js/pages/site-overview.js` | 2026-12-02 16:34 | Faza 7 (7E) | Write | ACTIVE |
| F142 | `docs/PROJECT_TREE.md` | 2026-12-02 19:41 | Faza 0 (0.5) | Write | MODIFIED |
| F143 | `docs/DEVELOPMENT_HISTORY.md` | 2026-12-02 | Faza 0 (0.6) | Write | MODIFIED |
| F144 | `docs/CHANGELOG.md` | 2026-12-02 20:38 | Faza 0 (0.7) | Write; vaqt — fayl tizimidan (commit `6194e37` 20:43) | MODIFIED |
| F145 | `backend/companies/migrations/0003_company_license.py` | 2026-12-02 21:03 | Faza 8 (8.3) | buyruq (`makemigrations`); vaqt — fayl tizimidan | ACTIVE |
| F146 | `backend/sites/migrations/0004_site_project_document.py` | 2026-12-02 21:18 | Faza 8 (8.4) | buyruq (`makemigrations`); vaqt — fayl tizimidan | ACTIVE |
| F147 | `backend/config/middleware.py` | 2026-12-02 21:35 | Faza 8 (8.5) | Write; vaqt — fayl tizimidan | ACTIVE |
| F148 | `backend/management/ifc.py` | 2026-12-02 23:28 | Faza 9 (9.3) | Write; vaqt — sessiya yozuvidan (fayl tizimi sanasi mutatsiya skriptlari tufayli ishonchsiz) | MODIFIED |
| F149 | `backend/tests/test_ifc.py` | 2026-12-02 23:30 | Faza 9 (9.3) | Write | MODIFIED |
| F150 | `backend/management/migrations/0006_bim_model.py` | 2026-12-02 23:52 | Faza 9 (9.4) | buyruq (`makemigrations`); mutatsiya tekshiruvida vaqtincha o'zgartirilib, asliga qaytarilgan | ACTIVE |
| F151 | `backend/tests/test_bim_model.py` | 2026-12-02 23:52 | Faza 9 (9.4) | Write | MODIFIED |
| F152 | `backend/tests/test_bim_rules.py` | 2026-12-02 23:57 | Faza 9 (9.5) | Write | MODIFIED |
| F153 | `backend/tests/test_bim_api.py` | 2026-12-03 00:02 | Faza 9 (9.6) | Write | MODIFIED |
| F154 | `frontend/js/pages/site-bim.js` | 2026-12-03 00:29 | Faza 9 (9.7) | Write | MODIFIED |
| F155 | `frontend/js/pages/site-bim-3d.js` | 2026-12-03 00:33 | Faza 9 (9.8) | Write | MODIFIED |
| F156 | `backend/management/migrations/0007_worker_salary.py` | 2026-12-03 01:35 | Faza 10 (10.2) | buyruq (`makemigrations`); vaqt — fayl tizimining yaratilgan vaqti (qayta yozishda o'zgarmaydi) | ACTIVE |
| F157 | `backend/tests/test_worker_salary.py` | 2026-12-03 01:35 | Faza 10 (10.2) | Write | ACTIVE |
| F158 | `backend/tests/test_payroll_month.py` | 2026-12-03 01:49 | Faza 10 (10.3) | Write | MODIFIED |
| F159 | `backend/management/migrations/0008_payroll_month.py` | 2026-12-03 09:56 | Faza 10 (10.3) | buyruq (`makemigrations`); yaratilgan vaqti testdan keyin — sessiya uzilgandan so'ng qayta yaratilgan, aniq sabab yozilmagan | ACTIVE |
| F160 | `backend/management/payroll.py` | 2026-12-03 10:24 | Faza 10 (10.4) | Write | MODIFIED |
| F161 | `backend/tests/test_payroll.py` | 2026-12-03 10:24 | Faza 10 (10.4) | Write | MODIFIED |
| F162 | `backend/tests/test_payroll_rules.py` | 2026-12-03 10:29 | Faza 10 (10.5) | Write | MODIFIED |
| F163 | `backend/management/migrations/0009_payroll_payment.py` | 2026-12-03 12:53 | Faza 10 (10.6) | buyruq (`makemigrations`) | ACTIVE |
| F164 | `backend/tests/test_payroll_payment.py` | 2026-12-03 13:09 | Faza 10 (10.6) | Write | MODIFIED |
| F165 | `backend/tests/test_payroll_api.py` | 2026-12-03 13:35 | Faza 10 (10.7) | Write | MODIFIED |
| F166 | `frontend/js/pages/payroll.js` | 2026-12-04 10:30 | Faza 10 (10.8) | Write | MODIFIED |
| F167 | `backend/management/migrations/0010_exchange_rate.py` | 2026-12-07 22:19 | Faza 11 (11.2) | buyruq (`makemigrations`); mutatsiya tekshiruvida vaqtincha o'zgartirilib, asliga qaytarilgan | ACTIVE |
| F168 | `backend/tests/test_exchange_rate.py` | 2026-12-07 22:19 | Faza 11 (11.2) | Write | MODIFIED |
| F169 | `backend/management/migrations/0011_movement_price.py` | 2026-12-07 22:37 | Faza 11 (11.3) | buyruq (`makemigrations`), keyin qo'lda `RunPython` (mavjud kirimlarga narx) qo'shildi | MODIFIED |
| F170 | `backend/tests/test_movement_price.py` | 2026-12-07 22:40 | Faza 11 (11.3) | Write | MODIFIED |
| F171 | `backend/management/migrations/0012_site_expense.py` | 2026-12-07 22:53 | Faza 11 (11.4) | buyruq (`makemigrations`); mutatsiya tekshiruvida vaqtincha o'zgartirilib, asliga qaytarilgan | ACTIVE |
| F172 | `backend/tests/test_site_expense.py` | 2026-12-07 22:54 | Faza 11 (11.4) | Write | MODIFIED |
| F173 | `backend/tests/test_site_payroll.py` | 2026-12-07 23:14 | Faza 11 (11.5) | Write | MODIFIED |
| F174 | `backend/management/budget.py` | 2026-12-07 23:26 | Faza 11 (11.6) | Write | MODIFIED |
| F175 | `backend/tests/test_budget.py` | 2026-12-07 23:27 | Faza 11 (11.6) | Write | MODIFIED |
| F176 | `backend/tests/test_budget_api.py` | 2026-12-07 23:47 | Faza 11 (11.7) | Write | MODIFIED |
| F177 | `frontend/js/pages/budget.js` | 2026-12-08 00:23 | Faza 11 (11.8) | Write | MODIFIED |
| F178 | `backend/tests/test_budget_tips.py` | 2026-12-08 00:31 | Faza 11 (11.9) | Write | MODIFIED |
| F179 | `backend/sites/migrations/0005_site_review.py` | 2026-12-08 00:58 | Faza 12 (12.2) | tarkibi: `CreateModel` + `RunPython` (mavjud qarorlar tarixga ko'chiriladi); yaratilish usuli qayd etilmagan | MODIFIED |
| F180 | `backend/tests/test_site_review.py` | 2026-12-08 00:59 | Faza 12 (12.2) | Write | MODIFIED |
| F181 | `backend/sites/application.py` | 2026-12-08 01:06 | Faza 12 (12.3) | Write; 12.4–12.6 da kengaytirildi | MODIFIED |
| F182 | `backend/tests/test_site_application.py` | 2026-12-08 01:08 | Faza 12 (12.3) | Write | ACTIVE |
| F183 | `backend/tests/test_new_site.py` | 2026-12-08 01:17 | Faza 12 (12.4) | Write | MODIFIED |
| F184 | `backend/tests/test_resubmit_site.py` | 2026-12-08 01:27 | Faza 12 (12.5) | Write | MODIFIED |
| F185 | `backend/sites/company_urls.py` | 2026-12-08 01:39 | Faza 12 (12.6) | Write | ACTIVE |
| F186 | `backend/tests/test_site_application_api.py` | 2026-12-08 01:40 | Faza 12 (12.6) | Write | MODIFIED |
| F187 | `frontend/js/site-form.js` | 2026-12-08 15:11 | Faza 12 (12.7) | Write (kod `register.js` dan ko'chirildi) | ACTIVE |
| F188 | `frontend/js/pages/site-application.js` | 2026-12-08 15:12 | Faza 12 (12.7–12.8) | Write | ACTIVE |
| F189 | `backend/sites/migrations/0006_site_change.py` | 2026-12-08 20:56 | Faza 13 (13.2) | makemigrations | ACTIVE |
| F190 | `backend/tests/test_site_change.py` | 2026-12-08 20:56 | Faza 13 (13.2) | Write | ACTIVE |
| F191 | `backend/sites/editing.py` | 2026-12-09 08:20 | Faza 13 (13.3) | Write; 13.6 da `details_payload` / `changes_payload` qo'shildi | MODIFIED |
| F192 | `backend/tests/test_edit_site.py` | 2026-12-09 08:21 | Faza 13 (13.3) | Write; 13.4 da qavatlar / sana holatlari olib tashlandi (F193 ga) | MODIFIED |
| F193 | `backend/tests/test_edit_site_floors.py` | 2026-12-09 09:09 | Faza 13 (13.4) | Write | ACTIVE |
| F194 | `backend/tests/test_edit_site_effects.py` | 2026-12-09 14:05 | Faza 13 (13.5) | Write | ACTIVE |
| F195 | `backend/tests/test_edit_site_api.py` | 2026-12-09 14:07 | Faza 13 (13.6) | Write | ACTIVE |
| F196 | `frontend/js/pages/site-details.js` | 2026-12-09 14:10 | Faza 13 (13.7) | Write | ACTIVE |
| F197 | `backend/tests/test_admin_url.py` | 2026-12-09 15:53 | Faza 14 (14.3) | Write | ACTIVE |
| F198 | `frontend/js/validation.js` | 2026-12-09 19:16 | Faza 14 (14.7) | Write | ACTIVE |
| F199 | `frontend/licenses/LUCIDE.txt` | 2026-12-09 21:01 | Faza 15 (15.2) | Write | ACTIVE |
| F200 | `frontend/fonts/InterVariable.woff2` | 2026-12-09 21:02 | Faza 15 (15.1) | Yuklab olindi (rsms/inter v4.1) | ACTIVE |
| F201 | `frontend/licenses/INTER-OFL.txt` | 2026-12-09 21:02 | Faza 15 (15.1) | Yuklab olindi (rsms/inter v4.1) | ACTIVE |
| F202 | `frontend/js/icons.js` | 2026-12-09 21:05 | Faza 15 (15.2) | Write | ACTIVE |
| F203 | `frontend/js/ui.js` | 2026-12-09 21:07 | Faza 15 (15.4) | Write | ACTIVE |
| F204 | `backend/management/migrations/0013_supplier.py` | 2026-12-09 22:55 | Faza 16 (16.1) | makemigrations | ACTIVE |
| F205 | `backend/tests/test_suppliers.py` | 2026-12-09 22:56 | Faza 16 (16.1) | Write | ACTIVE |
| F206 | `backend/management/migrations/0014_purchase_order.py` | 2026-12-09 23:23 | Faza 16 (16.2) | makemigrations | ACTIVE |
| F207 | `backend/tests/test_purchase_orders.py` | 2026-12-09 23:24 | Faza 16 (16.2) | Write | ACTIVE |
| F208 | `backend/tests/test_order_rules.py` | 2026-12-09 23:42 | Faza 16 (16.3) | Write | ACTIVE |
| F209 | `backend/tests/test_orders_api.py` | 2026-12-10 08:24 | Faza 16 (16.4) | Write | ACTIVE |
| F210 | `backend/tests/test_order_budget.py` | 2026-12-10 08:26 | Faza 16 (16.5) | Write | ACTIVE |
| F211 | `frontend/js/pages/orders.js` | 2026-12-10 08:28 | Faza 16 (16.6) | Write | ACTIVE |
| F212 | `frontend/vendor/three/three.module.js` | 2026-12-10 08:51 | Faza 17 (17.1) | Yuklab olindi (npm three 0.187.0) | ACTIVE |
| F213 | `frontend/vendor/three/three.core.js` | 2026-12-10 08:51 | Faza 17 (17.1) | Yuklab olindi (npm three 0.187.0) | ACTIVE |
| F214 | `frontend/vendor/three/OrbitControls.js` | 2026-12-10 08:51 | Faza 17 (17.1) | Yuklab olindi (npm three 0.187.0), import qatori o'zgartirildi | ACTIVE |
| F215 | `frontend/vendor/web-ifc/web-ifc-api.js` | 2026-12-10 08:51 | Faza 17 (17.1) | Yuklab olindi (npm web-ifc 0.0.81) | ACTIVE |
| F216 | `frontend/vendor/web-ifc/web-ifc.wasm` | 2026-12-10 08:51 | Faza 17 (17.1) | Yuklab olindi (npm web-ifc 0.0.81) | ACTIVE |
| F217 | `frontend/licenses/THREE-MIT.txt` | 2026-12-10 08:51 | Faza 17 (17.1) | npm paketidan | ACTIVE |
| F218 | `frontend/licenses/WEB-IFC-MPL-2.0.md` | 2026-12-10 08:51 | Faza 17 (17.1) | npm paketidan | ACTIVE |
| F219 | `backend/management/migrations/0015_bim_storey_step_ids.py` | 2026-12-10 09:06 | Faza 17 (17.4) | Write (RunPython) | ACTIVE |
| F220 | `backend/tests/test_bim_step_ids.py` | 2026-12-10 09:07 | Faza 17 (17.4) | Write | ACTIVE |
| F221 | `samples/generate_geometry_ifc.py` | 2026-12-10 09:08 | Faza 17 (17.3) | Write | ACTIVE |
| F222 | `samples/geometriya_bino.ifc` | 2026-12-10 09:08 | Faza 17 (17.3) | generate_geometry_ifc.py | ACTIVE |
| F223 | `frontend/js/pages/site-bim-viewer.js` | 2026-12-10 09:17 | Faza 17 (17.5) | Write | ACTIVE |
| F224 | `backend/sites/migrations/0007_company_member.py` | 2026-12-10 10:14 | Faza 18 (18.1, 18.4 da qayta yaratildi: F.I.Sh.) | makemigrations | ACTIVE |
| F225 | `backend/tests/test_company_member.py` | 2026-12-10 10:15 | Faza 18 (18.1) | Write | ACTIVE |
| F226 | `backend/tests/test_team_permissions.py` | 2026-12-10 10:15 | Faza 18 (18.3) | Write | ACTIVE |
| F227 | `backend/sites/team_urls.py` | 2026-12-10 10:14 | Faza 18 (18.4) | Write | ACTIVE |
| F228 | `backend/tests/test_team_api.py` | 2026-12-10 10:15 | Faza 18 (18.4) | Write | ACTIVE |
| F229 | `backend/tests/test_password_change.py` | 2026-12-10 10:21 | Faza 18 (18.5) | Write | ACTIVE |
| F230 | `frontend/js/pages/password.js` | 2026-12-10 10:26 | Faza 18 (18.6) | Write | ACTIVE |
| F231 | `frontend/js/pages/team.js` | 2026-12-10 10:27 | Faza 18 (18.6) | Write | ACTIVE |
| F232 | `frontend/js/bim/engine.js` | 2026-12-10 11:06 | Faza 19 (19.1; `site-bim-viewer.js` dagi sahna kodi shu yerga ko'chdi) | Write | ACTIVE |
| F233 | `frontend/js/bim/tree.js` | 2026-12-10 11:07 | Faza 19 (19.2) | Write | ACTIVE |
| F234 | `frontend/js/bim/inspector.js` | 2026-12-10 11:08 | Faza 19 (19.3) | Write | ACTIVE |
| F235 | `frontend/js/bim/tools.js` | 2026-12-10 11:11 | Faza 19 (19.5–19.7) | Write | ACTIVE |
| F236 | `frontend/js/bim/ifc-data.js` | 2026-12-10 11:15 | Faza 19 (19.3–19.4) | Write | ACTIVE |
| F237 | `backend/management/migrations/0016_bim_elements.py` | 2026-12-10 20:38 | Faza 20 (20.1–20.2) | makemigrations | ACTIVE |
| F238 | `backend/management/migrations/0017_fill_bim_elements.py` | 2026-12-10 20:38 | Faza 20 (20.1) | Write | ACTIVE |
| F239 | `backend/tests/test_bim_elements_api.py` | 2026-12-10 20:42 | Faza 20 (20.3) | Write | ACTIVE |
| F240 | `frontend/js/bim/status.js` | 2026-12-10 20:48 | Faza 20 (20.5) | Write | ACTIVE |
| F241 | `backend/tests/test_bim_elements.py` | 2026-12-10 20:53 (oxirgi o'zgarish; 20.1 da yaratilgan) | Faza 20 (20.1–20.2) | Write | ACTIVE |
| F242 | `backend/tests/test_bim_versions.py` | 2026-12-10 21:05 (oxirgi o'zgarish 21:24) | Faza 21 (21.1–21.3) | Write | ACTIVE |
| F243 | `backend/management/migrations/0019_fill_bim_versions.py` | 2026-12-10 21:07 | Faza 21 (21.2) | Write | ACTIVE |
| F244 | `backend/management/migrations/0018_bim_versions.py` | 2026-12-10 21:07; 21:23 da qayta yaratildi (`uploaded_by` → `RESTRICT`, commit qilinmagan edi) | Faza 21 (21.2) | makemigrations | ACTIVE |
| F245 | `backend/tests/test_bim_versions_api.py` | 2026-12-10 21:10 | Faza 21 (21.4) | Write | ACTIVE |
| F246 | `frontend/js/bim/compare.js` | 2026-12-10 21:15 | Faza 21 (21.5) | Write | ACTIVE |
| F247 | `frontend/js/pages/site-bim-versions.js` | 2026-12-10 21:15 | Faza 21 (21.5) | Write | ACTIVE |
| F248 | `backend/management/migrations/0020_bim_inspection_author_restrict.py` | 2026-12-10 21:49 | Faza 22 (22.0) | makemigrations | ACTIVE |
| F249 | `backend/activity/__init__.py`, `apps.py`, `admin.py` | 2026-12-10 21:49 | Faza 22 (22.1) | Write | ACTIVE |
| F250 | `backend/activity/migrations/0001_initial.py` | 2026-12-10 21:49 | Faza 22 (22.1) | makemigrations | ACTIVE |
| F251 | `backend/tests/test_activity.py` | 2026-12-10 21:50 | Faza 22 (22.1) | Write | ACTIVE |
| F252 | `backend/activity/models.py` | 2026-12-10 (22.1; oxirgi o'zgarish 21:55 — `logged()` ko'chirildi) | Faza 22 (22.1–22.2) | Write | ACTIVE |
| F253 | `backend/management/journal.py` | 2026-12-10 (22.2; oxirgi o'zgarish 21:55) | Faza 22 (22.2–22.4) | Write | ACTIVE |
| F254 | `backend/tests/test_activity_materials.py` | 2026-12-10 21:55 (oxirgi o'zgarish) | Faza 22 (22.2) | Write | ACTIVE |
| F255 | `backend/tests/test_activity_site_work.py` | 2026-12-10 21:54 | Faza 22 (22.3) | Write | ACTIVE |
| F256 | `backend/sites/journal.py` | 2026-12-10 21:55 | Faza 22 (22.4) | Write | ACTIVE |
| F257 | `backend/tests/test_activity_office.py` | 2026-12-10 21:58 | Faza 22 (22.4) | Write | ACTIVE |
| F258 | `backend/activity/views.py`, `urls.py` | 2026-12-10 21:58–21:59 | Faza 22 (22.5) | Write | ACTIVE |
| F259 | `backend/tests/test_activity_api.py` | 2026-12-10 22:00 | Faza 22 (22.5) | Write | ACTIVE |
| F260 | `frontend/js/pages/activity.js` | 2026-12-10 22:02 | Faza 22 (22.6) | Write | ACTIVE |

## O'chirilgan va nomi o'zgargan fayllar

| Vaqt (Toshkent) | Fayl / papka | O'zgarish | Sabab |
|---|---|---|---|
| 2026-11-10 23:06 | `static/index.html` → `static/bim.html` | RENAMED | Bosh sahifa `app.html` bo'ldi, 3D ko'rinish alohida sahifaga o'tdi |
| 2026-11-11 20:22 | `docs/ARIN_Construction_loyiha_hujjati.docx` | MOVED (Ish stoliga), `docs/` o'chirildi | Loyiha papkasidan tashqarida saqlash |
| 2026-11-30 10:22 | `backend/`, `frontend/` (FastAPI tuzilmasi: `backend/app/core/config.py`, `reference_data.py`, README'lar) | DELETED | Vazifa 0.1: backend Django'da qayta quriladi |
| 2026-12-02 20:42 | `LOYIHA_XARITASI.md` | DELETED (`git rm`; nusxasi commit `3cb0b67` da) | Vazifa 0.8: FastAPI'ni bo'lish rejasi eskirgan; tuzilma, qoidalar va tarix `docs/` va `claude.md` da |

## Muhim o'zgarishlar

| ID | Vaqt (Toshkent) | Vazifa | Fayl | O'zgarish | Sabab |
|---|---|---|---|---|---|
| C001 | 2026-11-10 22:57 | MVP | `README.md`, `.gitignore` | GitHub shablonidan MVP tavsifiga qayta yozildi | Loyiha haqida ma'lumot |
| C002 | 2026-12-01 | 1.3–1.4 | `backend/config/settings.py` | Maxfiy qiymatlar `.env` dan; PostgreSQL ulanishi | Parol va kalit kodda bo'lmasligi kerak |
| C003 | 2026-12-01 | 2.4 | `settings.py`, `accounts/migrations/0001_initial.py` | `AUTH_USER_MODEL = accounts.User` | O'z User modeli birinchi migratsiyadan oldin |
| C004 | 2026-12-02 00:22 | 3.2 | `.gitignore` | `media/` qo'shildi | Yuklangan hujjatlar Git'ga tushmasin |
| C005 | 2026-12-02 | 4.1 | `settings.py` | DRF + JWT, sukut bo'yicha kirish talab qilinadi | API himoyasi |
| C006 | 2026-12-02 01:40 | 5.1 | `sites/models.py`, `sites/migrations/0002_…` | `reviewed_by` (PROTECT), `reviewed_at` | Kim va qachon tasdiqlagani saqlanadi |
| C007 | 2026-12-02 02:35 | F6.1 | `settings.py`, `locale/uz/…`, `companies 0002`, `sites 0003` | `LANGUAGE_CODE = 'uz'`, o'zbekcha xabarlar va model nomlari | Xatolar foydalanuvchi tilida |
| C008 | 2026-12-02 08:59 | 7A.2 | `sites/signals.py`, `management/signals.py`, `management/migrations/0002_…` | Ariza tasdiqlanganda qavatlar yaratiladi; mavjud tasdiqlangan ob'ektlar uchun ma'lumot migratsiyasi | `sites` → `management` bog'liqligi bir tomonlama qoladi (D13) |
| C009 | 2026-12-02 10:57 | 7C | `frontend/js/pages/site-nav.js`, `site.js` | Ob'ekt sahifasiga bo'limlar menyusi | Ishchilar, davomat sahifalari qo'shildi |
| C010 | 2026-12-02 12:37 | 7D.2 | `management/models.py` | `_to_hours` → `_to_decimal` | Bir xil son tekshiruvi materiallar va narxlarda ham ishlatiladi |
| C011 | 2026-12-02 | 7D.1 | `management/migrations/0004_materials.py` | Harakat → material `CASCADE` (`RESTRICT` emas) | `RESTRICT` ob'ekt va akkaunt o'chirilishini ham to'sar edi (D18) |
| C012 | 2026-12-02 | 7E.5 | `frontend/js/pages/site.js`, `css/app.css` | "Qavatlar" sahifasiga tavsiyalar va kechikish narxi | 7E |
| C013 | 2026-12-02 19:04 | Git | butun loyiha | 4 ta mantiqiy commit, `main` ga fast-forward, push | Ishni saqlash |
| C014 | 2026-12-02 | 8.2 | `backend/core/validators.py` | Umumiy `_check`; yangi `validate_project_document` (PDF ≤ 50 MB); eski `validate_document` o'zgarmadi | Chizmalar oddiy hujjatlardan katta |
| C015 | 2026-12-02 21:03 — 21:18 | 8.3–8.4 | `companies/models.py`, `sites/models.py` + 2 migratsiya | `Company`: litsenziya (3 maydon, 3 ta PostgreSQL cheklovi); `ConstructionSite.project_document` | D20 |
| C016 | 2026-12-02 21:35 | 8.5 | `config/settings.py`, `config/middleware.py`, `accounts/serializers.py` | Ro'yxatdan o'tishda yangi ixtiyoriy maydonlar; `RequestSizeLimitMiddleware` birinchi, 100 MB | Fayl diskka yozilishidan oldin hajm to'xtatiladi |
| C017 | 2026-12-02 | 8.6–8.8 | `sites/serializers.py`, `companies/models.py`, `frontend/js/pages/register.js`, `admin-detail.js`, `css/app.css` | Admin API va sahifada litsenziya va chizmalar, "yuborilmagan"; takroriy litsenziya xatosi maydon ostida | Admin tasdiqlashdan oldin hamma hujjatni ko'radi |
| C018 | 2026-12-02 | 8.9 | `sites/models.py`, `tests/test_admin_review.py` | `review()` da `full_clean` chizmani ham chetlab o'tadi; regressiya testi | 8.4 da qo'shilgan chizma tasdiqlashda qayta tekshirilib, fayl ochiq qolardi (Windows'da o'chirilmasdi); uchidan-uchigacha tekshiruvda topildi |
| C019 | 2026-12-02 | 9.2 | `backend/core/validators.py`, `core/storage.py` | `validate_ifc` (kengaytma, ISO-10303-21 sarlavhasi, sxema IFC2X3/IFC4, ≤ 50 MB); umumiy `_check_size`; `.ifc` kengaytmasi saqlanadi | IFC fayl hujjatlardan alohida qoidalar bilan |
| C020 | 2026-12-02 23:52 | 9.4–9.5 | `management/models.py`, `management/admin.py` | `BimModel` (ob'ektga bitta, 2 ta PostgreSQL cheklovi), `save_bim()` ish qoidasi, `BimBuildingChoice`; admin panelida faqat ko'rish | D21 |
| C021 | 2026-12-03 | 9.6 | `management/serializers.py`, `views.py`, `urls.py`, `tests/test_floors_api.py` | `/bim/`, `/bim/file/`; `/floors/` javobiga `bim` qo'shildi (shakl testi yangilandi) | 4D va model bitta javobda |
| C022 | 2026-12-03 | 9.7 | `frontend/js/api.js`, `router.js`, `app.js`, `site-nav.js`, `admin-detail.js`, `site.js`, `css/app.css` | "BIM" bo'limi; `ApiError.body` (binolar ro'yxati uchun); `download()` eksport qilindi; "Qavatlar" panelida "Modelda" | Yangi sahifa mavjud qismlarni qayta ishlatadi |
| C023 | 2026-12-03 | 9.8 | `frontend/js/dom.js`, `choices.js`, `pages/site.js`, `css/app.css` | `svg()` yordamchisi (`h()` bilan umumiy `build()`); `FLOOR_STATUSES` va `elementsText` `choices.js` ga ko'chdi | SVG uchun namespace kerak; ikki sahifa bir ro'yxatni ishlatadi, sahifalar orasida aylanma import bo'lmasin |
| C024 | 2026-12-03 | Xato tuzatish | `frontend/js/pages/my-applications.js` | Kech kelgan `/api/auth/me/` javobi foydalanuvchi boshqa sahifaga o'tgan bo'lsa chizilmaydi | 9.8 brauzer tekshiruvida topilgan poyga (race) xatosi |
| C025 | 2026-12-03 | 10.2–10.6 | `management/models.py`, `admin.py`, migratsiyalar `0007`–`0009` | `WorkerSalary`, `PayrollMonth`, `PayrollLine`, `PayrollPayment` (PostgreSQL cheklovlari bilan); ish haqi qoidalari; admin panelida faqat ko'rish | D22 |
| C026 | 2026-12-03 | 10.5 | `management/models.py` (`save_day`), `views.py` | Davomat saqlash oy varag'ini qulflaydi; yopilgan oy davomati → 409 | Yopilgan summa o'zgarmasligi uchun |
| C027 | 2026-12-03 | 10.7 | `management/views.py`, `serializers.py`, `urls.py` | Ish haqi API; `workers/{id}/salary/` yo'li `workers/{id}/{action}/` dan oldin | Aks holda "salary" arxivlash amali deb tushunilib 404 berardi |
| C028 | 2026-12-03 | Menyu | `frontend/js/session.js`, `app.js`, `router.js`, `pages/site-nav.js`, `my-applications.js`, `css/app.css` | Ob'ekt tablari o'rniga chap menyu ("Ariza holati" bilan); `setUser()` — yangi `/me` bilan menyu yangilanadi | Foydalanuvchi so'rovi (D23) |
| C029 | 2026-12-04 | 10.8 | `frontend/js/pages/payroll.js`, `materials.js` (`apiForm`), `router.js`, `app.js`, `session.js`, `css/app.css` | "Ish haqi" sahifasi va menyu bandi; `apiForm` maydonsiz xatoda server xabarini ko'rsatadi | 10.8 brauzer tekshiruvida bo'sh xabar topildi |
| C030 | 2026-12-07 | 11.2–11.4 | `management/models.py`, `admin.py`, migratsiyalar `0010`–`0012` | `ExchangeRate` (yopilgan oyda 409), `MaterialMovement.price_usd` (kirimda; mavjud kirimlarga joriy narx), `SiteExpense`; `record_movement` narx qabul qiladi; narx tekshiruvi `_price_or_error` ga ajratildi; admin panelida faqat ko'rish | D24 |
| C031 | 2026-12-07 | 11.5 | `management/payroll.py`, `models.py` | Ob'ektlarga bo'lish `site_shares` ga ajratildi (`worker_pay` ham ishlatadi); `_month_days` (`month_pay` ham ishlatadi); `site_payroll` | Yopilgan oy summasini qayta hisoblamasdan ob'ektlarga bo'lish uchun |
| C032 | 2026-12-07 | 11.6–11.7 | `management/budget.py`, `models.py`, `serializers.py`, `views.py`, `urls.py` | Budjet sof hisobi, `budget_of`, `built_percent`; budjet, kurs, xarajatlar API; material tarixida kirim narxi | D24 |
| C033 | 2026-12-08 | 11.8 | `frontend/js/pages/budget.js`, `material.js`, `router.js`, `app.js`, `session.js`, `css/app.css` | "Budjet" sahifasi va menyu bandi; kirim formasida narx; `.field[hidden]` tuzatildi; chiziq kengligi `style.width` orqali | `display: flex` `hidden`ni bosib ketardi; `style=""` atributini CSP bloklaydi — brauzer tekshiruvida topildi |
| C034 | 2026-12-08 | 11.9 | `management/recommendations.py`, `tests/test_recommendations.py` | Budjet tavsiyalari (`budget_over`, `budget_80`, `spend_ahead`, `budget_rate_missing`, `receipt_price_missing`); tartib testi yangi info tavsiyasini kutadi | Testdagi narxsiz kirim yangi qoidani to'g'ri ishga tushirdi |
| C035 | 2026-12-08 | 12.2 | `sites/models.py`, `admin.py`, migratsiya `0005` | `SiteReview` (qaror, sabab, admin PROTECT, vaqt; bitta tasdiq); `review()` har qarorni tarixga yozadi; mavjud qarorlar migratsiyada ko'chirildi; admin panelida faqat ko'rish | D25 |
| C036 | 2026-12-08 | 12.3 | `sites/application.py`, `accounts/serializers.py`, `core/storage.py` | Ob'ekt maydonlari va tekshiruvi `SiteApplicationSerializer` / `check_site` ga ajratildi; `RegistrationSerializer` undan meros oladi; `delete_stored_files` | Uch oqim (ro'yxatdan o'tish, yangi ob'ekt, qayta yuborish) bitta qoidadan foydalanadi |
| C037 | 2026-12-08 | 12.4–12.5 | `sites/application.py`, `sites/models.py` | `NewSiteSerializer`, `resubmit_site` (qator qulfi, `SiteNotRejected`, eski hujjat commit'dan keyin o'chadi); `check_site` yuborilmagan fayllarni tekshirmaydi | Saqlangan faylni tekshirish uni ochib qo'yadi — Windows'da keyin o'chirib bo'lmaydi |
| C038 | 2026-12-08 | 12.6 | `sites/views.py`, `company_urls.py`, `serializers.py`, `config/urls.py` | `POST /api/sites/`, `GET/PUT /api/sites/{id}/application/`; admin javobida `reviews` | D25 |
| C039 | 2026-12-08 | 12.7–12.8 | `frontend/js/site-form.js`, `pages/register.js`, `site-application.js`, `my-applications.js`, `admin-detail.js`, `router.js`, `app.js`, `session.js`, `css/app.css` | Ob'ekt formasi umumiy modulga ko'chirildi; "Yangi ob'ekt arizasi" va ariza sahifalari; "Ariza holati"da tugmalar; admin sahifasida "Qarorlar tarixi"; menyuda "Ariza holati" ichki sahifalarda ham belgilanadi | D25 |
| C040 | 2026-12-08 | 12.10 | `config/settings.py`, `sites/views.py`, `frontend/js/api.js` | `POST /api/sites/` va `PUT .../application/` — umumiy `site_application` throttle (20/soat); 429 xabari | D25 cheklovi |
| C041 | 2026-12-08 | 13.2 | `sites/models.py`, `sites/admin.py` | `SiteChange` modeli (bazada bo'sh o'zgarish / sababsiz yozuv taqiqlangan), `EDITABLE_FIELDS`, `SiteNotApproved` | D26 |
| C042 | 2026-12-09 | 13.4 | `sites/signals.py`, `management/models.py`, `management/signals.py`, `management/serializers.py` | `site_edited` signali; `Floor.follow_site_edit` (qavat qo'shish / o'chirish / rad etish); BIM javobida `floors_match` | D26 |
| C043 | 2026-12-09 | 13.6 | `sites/views.py`, `company_urls.py`, `serializers.py` | `GET/PATCH /api/sites/{id}/details/`, `GET /api/sites/{id}/changes/`; admin javobida `changes` | D26 |
| C044 | 2026-12-09 | 13.7 | `pages/site-details.js`, `site-bim.js`, `admin-detail.js`, `router.js`, `app.js`, `session.js`, `css/app.css` | "Ma'lumotlar" sahifasi va menyu bandi; BIM ogohlantirishi; admin sahifasida tahrirlar tarixi | D26 |
| C045 | 2026-12-09 | 14.1 | `management/models.py`, `pages/site.js` | Qabul faqat 100% da (`ACCEPT_NEEDS_FULL_PROGRESS`), foiz 0–100, `actions()`; tugma o'chiq + izoh | D27 |
| C046 | 2026-12-09 | 14.3 | `config/settings.py`, `config/urls.py`, `.env.example` | `DJANGO_ADMIN_URL` (`admin_url()`) | D27 |
| C047 | 2026-12-09 | 14.4–14.5 | `management/models.py`, `management/serializers.py`, `pages/attendance.js` | Davomat boshlanishdan oldin emas; varaqda `start_date`; ishchi ismida `<` `>` yo'q | D27 |
| C048 | 2026-12-09 | 14.6–14.7 | `site-form.js`, `pages/register.js`, `site-application.js`, `workers.js`, `site.js`, `api.js`, `app.js`, `validation.js`, `css/app.css` | Forma tekshiruvlari, qadam belgilari, o'zbekcha 404 va validatsiya xabarlari, eski xabar / xatolarni tozalash | D27 |
| C049 | 2026-12-09 | 14.9 | `tests/conftest.py`, `pytest.ini`, `tests/test_accounts.py` | Testlarda `MD5PasswordHasher` (`real_password_hasher` belgisi bilan istisno); to'liq to'plam 53 → 3 daq | Tezlik |
| C050 | 2026-12-09 | 15.1–15.10 | `css/app.css` (to'liq qayta yozildi), `app.js`, `session.js`, `site-form.js`, `pages/*.js` | Yangi dizayn: tokenlar va tungi mavzu, Inter, ikonkali menyu va telefon paneli, ko'rsatkich kartalari, diagrammalar, skeleton, bo'sh holatlar, toast, kirish sahifasi, mehmon sahifasi. API va mantiq o'zgarmadi | D28 |
| C051 | 2026-12-09 | 16.1–16.3 | `management/models.py`, `management/admin.py` | `Supplier`, `PurchaseOrder`, `OrderStateError`; `add_supplier` / `edit_supplier` / `set_supplier_active`, `place_order` / `receive_order` / `cancel_order`; `_save_material` → umumiy `_save_named`; `delete_movement` / `delete_material` buyurtmani hisobga oladi | D29 |
| C052 | 2026-12-10 | 16.4–16.5 | `management/views.py`, `urls.py`, `serializers.py`, `budget.py`, `models.py` (`budget_of`), `recommendations.py` | Yetkazib beruvchi va buyurtma API; `from_order`; budjetda `ordered_usd`, `over_with_orders`; tavsiyalar `orders_overdue`, `budget_orders_over`, "buyurtma kutilmoqda" | D29 |
| C053 | 2026-12-10 | 16.6 | `pages/orders.js`, `pages/material.js`, `pages/budget.js`, `router.js`, `app.js`, `session.js`, `icons.js`, `css/app.css` | "Buyurtmalar" bo'limi, buyurtma berish formasi, "Buyurtmadan" belgisi, kutilayotgan xarajat, `truck` ikonkasi | D29 |
| C054 | 2026-12-10 | 17.2 | `config/views.py`, `tests/test_frontend.py` | CSP `script-src` ga `'wasm-unsafe-eval'`; kutubxonalar, import va wasm MIME testlari | D30 |
| C055 | 2026-12-10 | 17.4 | `management/ifc.py`, `management/models.py` (`save_bim`), `tests/test_bim_rules.py`, `tests/test_bim_api.py` | `Storey.step_id`; saqlangan qavatlarda `step_id` (kutilgan lug'atlarga qo'shildi) | D30 |
| C056 | 2026-12-10 | 17.5–17.6 | `pages/site-bim.js`, `css/app.css` | "Haqiqiy 3D model" kartasi sxemadan oldin; ko'ruvchi asboblari, canvas, telefon; `select` umumiy input stilida | D30 |
| C057 | 2026-12-10 | 18.1–18.2 | `sites/models.py`, `sites/admin.py`, `sites/permissions.py`, `management/views.py`, `sites/views.py` | `CompanyMember`; `company_of(user)` — `request.user.company` ning 27 joyi | D31 |
| C058 | 2026-12-10 | 18.3 | `sites/permissions.py` (to'liq qayta yozildi), `management/views.py`, `sites/views.py`, `accounts/serializers.py`, `tests/test_auth.py` | `role_of`, `sites_of`, `CompanyRole`; har view'da `roles`; `IsCompany` o'rniga `CompanyRole`; `/me/` da `team_role` | D31 |
| C059 | 2026-12-10 | 18.4–18.5 | `sites/models.py`, `sites/serializers.py`, `sites/views.py`, `config/urls.py`, `accounts/models.py`, `accounts/serializers.py`, `accounts/views.py`, `accounts/urls.py`, `config/settings.py` | Jamoa qoidalari va API; `User.end_sessions()`; `PasswordChangeSerializer`, `/api/auth/password/`, throttle `password_change` | D31 |
| C060 | 2026-12-10 | 18.6 | `session.js`, `router.js`, `api.js`, `app.js`, `icons.js`, `css/app.css`, `pages/site.js`, `attendance.js`, `workers.js`, `materials.js`, `material.js`, `orders.js`, `site-bim.js`, `site-details.js` | Rolga qarab menyu, sahifalar, tugmalar; majburiy parol sahifasi; `keyRound` ikonkasi | D31 |
| C061 | 2026-12-10 | 19.0 | `samples/generate_geometry_ifc.py`, `samples/geometriya_bino.ifc` | m² / m³ birliklari, materiallar, property set'lar, `Qto_*BaseQuantities` fayl oxiriga (avvalgi `#id` lar o'zgarmadi) | Inspektorni haqiqiy IFC ma'lumoti bilan tekshirish |
| C062 | 2026-12-10 | 19.1–19.8 | `frontend/js/pages/site-bim-viewer.js` (qayta yozildi), `css/app.css` | Sahna `bim/engine.js` ga ko'chdi; karta — asboblar paneli, daraxt / 3D / inspektor; Faza 17 boshqaruvlari (`#viewer-mode`, `#viewer-floor`, "Ko'rinishni tiklash") saqlandi | D32 |
| C063 | 2026-12-10 | 20.1 | `management/ifc.py` | `Storey.items` (GlobalId, tur, nom); yig'ma elementlar qismlari; o'quvchi faqat boshlanish o'rnini eslaydi |
| C064 | 2026-12-10 | 20.1–20.2 | `management/models.py`, `admin.py` | `BimElement`, `BimInspection`, `BimEvidence`, `TRANSITIONS`, `sync_elements` (`save_bim` ichida), `record_inspection`, `allowed_targets` |
| C065 | 2026-12-10 | 20.3 | `management/serializers.py`, `views.py`, `urls.py`, `tests/test_team_permissions.py` | 4 ta yangi API yo'li va ularning rollar jadvali |
| C066 | 2026-12-10 | 20.4–20.5 | `js/bim/engine.js`, `tree.js`, `inspector.js`, `js/choices.js`, `pages/site-bim-viewer.js`, `css/app.css` | Element holati rangi, daraxtdagi holat nuqtasi va guruh "Holat", inspektorda holat bo'limi |
| C067 | 2026-12-10 | 21.1 | `management/ifc.py` | `Element.fingerprint`, `_Fingerprints` (Merkle xesh, o'z steki bilan) |
| C068 | 2026-12-10 | 21.2–21.3 | `management/models.py`, `admin.py`, `tests/test_bim_rules.py` | `BimVersion`, `element_snapshot`, `save_bim` (muallif, izoh; eski fayl endi o'chirilmaydi), `restore_bim_version`, `compare_versions`; almashtirish testi yangi qoidaga moslandi |
| C069 | 2026-12-10 | 21.4 | `management/serializers.py`, `views.py`, `urls.py`, `tests/test_team_permissions.py` | 4 ta versiya yo'li, `bim_payload` ga `version`, `_ifc_response` umumiy fayl javobi |
| C070 | 2026-12-10 | 21.5 | `pages/site-bim.js`, `pages/site-bim-viewer.js`, `bim/engine.js`, `bim/tree.js`, `css/app.css` | Izoh maydoni, versiyalar kartasi, "Rang: o'zgarishlar", eski versiya faqat ko'rish rejimida |
| C071 | 2026-12-10 | 22.0 | `management/models.py`, `tests/test_bim_elements.py` | `BimInspection.author` → `RESTRICT`; PROTECT testi ikki testga almashdi (alohida o'chirish taqiqlangan, butun kompaniya — mumkin) | D35 |
| C072 | 2026-12-10 | 22.1 | `config/settings.py` | `INSTALLED_APPS` ga `activity` | D35 |
| C073 | 2026-12-10 | 22.2–22.4 | `management/views.py`, `sites/views.py` | Har ma'lumot o'zgartiruvchi metod `logged()` orqali; tahrir / o'chirishda "oldingi holat" oldindan o'qiladi; jamoa amallari (`TeamActionView`) ham | D35 |
| C074 | 2026-12-10 | 22.5 | `config/urls.py`, `tests/test_team_permissions.py` | `/api/activity/` ulandi, rollar jadvaliga qo'shildi | D35 |
| C075 | 2026-12-10 | 22.6 | `js/app.js`, `js/router.js`, `js/session.js`, `css/app.css` | `#/activity` yo'li, menyuda umumiy va har ob'ekt "Jurnal" havolasi, jurnal uslublari | D35 |
