# Rivojlanish holati (PROGRESS)

**Holatlar:** PLANNED · IN PROGRESS · IMPLEMENTED · TESTING · TESTED AND PASSED · FAILED · BLOCKED · DEFERRED

**Ish tartibi:** har bir fayl yaratilishidan oldin kelishiladi → yoziladi → tekshiriladi → hisobot.

**Hozirgi vazifa:** Faza 22 tugadi (commit kutilmoqda)



---

## Yo'l xaritasi

```
Faza 0 — Audit va hujjatlar                 TESTED AND PASSED (0.2–0.3 ko'rib chiqish kutilmoqda)
Faza 1 — Django loyihasini sozlash          TESTED AND PASSED
Faza 2 — Foydalanuvchilar (accounts)        TESTED AND PASSED
Faza 3 — Ro'yxatdan o'tish (kompaniya + ob'ekt + hujjatlar)   TESTED AND PASSED
Faza 4 — Kirish (JWT)                       TESTED AND PASSED
Faza 5 — Admin tekshiruvi                   TESTED AND PASSED
Faza 6 — Sun'iy yo'ldosh tasviri            TESTED AND PASSED
Faza F — Frontend (HTML/CSS/JS)             TESTED AND PASSED
Faza 7 — Loyihani boshqarish                TESTED AND PASSED (7A–7E)
Faza 8 — Qo'shimcha hujjatlar (litsenziya, loyiha chizmalari)   TESTED AND PASSED
Faza 9 — BIM (IFC) va 3D ko'rinish          TESTED AND PASSED
Faza 10 — Ish haqi                          TESTED AND PASSED
Faza 11 — Budjet nazorati                   TESTED AND PASSED
Faza 12 — Ob'ektlarni boshqarish            TESTED AND PASSED
Faza 13 — Tasdiqlangan ob'ektni tahrirlash  TESTED AND PASSED
Faza 14 — Brauzer testidan keyingi tuzatishlar  TESTED AND PASSED
Faza 15 — Dizaynni yangilash (faqat ko'rinish)  TESTED AND PASSED
Faza 16 — Material buyurtmalari va yetkazib beruvchilar  TESTED AND PASSED
Faza 17 — Haqiqiy IFC geometriyasi (3D)      TESTED AND PASSED
Faza 18 — Kompaniya jamoasi (rollar)         TESTED AND PASSED
Faza 19 — BIM inspeksiya ko'ruvchisi (frontend)  TESTED AND PASSED
Faza 20 — BIM elementlari: holat, tekshiruv, dalil  TESTED AND PASSED
Faza 21 — BIM model versiyalari va solishtirish  TESTED AND PASSED
Faza 22 — Faoliyat jurnali ("kim kiritdi")    TESTED AND PASSED
Keyinga qoldirilgan — ob-havo API, SOS, AI kamera, BLE (asosiy ustuvorliklarga kirmaydi)
```

---

## Faza 0 — Audit va hujjatlar

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 0.1 | FastAPI uchun yaratilgan `backend/`, `frontend/` papkalarini o'chirish | Papkalar yo'q; `main.py`, `static/`, `arin.db` tegilmagan | TESTED AND PASSED |
| 0.2 | `docs/PROJECT_OVERVIEW.md` | Maqsad, muammo, rollar, funksiyalar, texnologiyalar yozilgan | IMPLEMENTED (ko'rib chiqish kutilmoqda) |
| 0.3 | `docs/ARCHITECTURE.md` | MVP holati va Django rejasi, bog'liqliklar, oqimlar, qarorlar | IMPLEMENTED (ko'rib chiqish kutilmoqda) |
| 0.4 | `docs/PROGRESS.md` | Fazalar, vazifalar, holatlar | IMPLEMENTED |
| 0.5 | `docs/PROJECT_TREE.md` | Haqiqiy fayl daraxti, har bir muhim fayl vazifasi bilan; bog'liqlik daraxti; "kechikish narxi" oqimi. Skript bilan solishtirildi: hujjatdagi har fayl Git'da bor, Git'dagi har muhim fayl hujjatda bor | TESTED AND PASSED |
| 0.6 | `docs/DEVELOPMENT_HISTORY.md` | 143 fayl yaratilish vaqti bilan (manba: sessiya yozuvi; Git va fayl tizimi faqat yordamchi), fazalar xronologiyasi, o'chirilgan / nomi o'zgargan fayllar, 13 ta muhim o'zgarish. Skript bilan tekshirildi: Git'dagi har fayl jadvalda, ID'lar uzluksiz, tartib xronologik. MVP fayllari audit paytida bor edi, lekin ularning tarixi yozuvdan ma'lum (2026-11-10 dan), shuning uchun haqiqiy sana berildi; tarixi noma'lum ("EXISTING AT INITIAL AUDIT") faqat `database.sql` | TESTED AND PASSED |
| 0.7 | `docs/CHANGELOG.md` | Keep a Changelog formatida, sanalar bo'yicha (Toshkent): MVP (11-10 — 11-24), Django'ga o'tish (11-30, Breaking), Faza 0–2 (12-01), Faza 3–7 va F (12-02); Added / Changed / Removed / Security. Har yozuv PROGRESS, README yoki koddan tekshirildi (son va qoidalar: 500 m, 5/daqiqa, 10/soat, 25 ta MVP testi, 7 qoida, CSP) | TESTED AND PASSED |
| 0.8 | `LOYIHA_XARITASI.md` ni o'chirish (o'rniga shu fayl) | Ruxsat bilan o'chirildi (`git rm`, nusxasi `3cb0b67` da). Oldin solishtirildi: reja eskirgan, tuzilma `PROJECT_TREE.md` da, qoidalar `claude.md` da, tarix `DEVELOPMENT_HISTORY.md` / `CHANGELOG.md` da. Havolalar yangilandi | TESTED AND PASSED |

## Faza 1 — Django loyihasini sozlash

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 1.1 | Paketlarni o'rnatish: `django`, `djangorestframework`, `psycopg`, `djangorestframework-simplejwt`, `pytest-django`, `python-dotenv` | `pip` xatosiz; versiyalar `backend/requirements.txt` da qayd etilgan | TESTED AND PASSED |
| 1.2 | `backend/` ichida Django loyihasi (`config/`, `manage.py`) | `python manage.py check` → xato yo'q | TESTED AND PASSED |
| 1.3 | `.env` va `.env.example`; `settings.py` maxfiy qiymatlarni `.env` dan o'qiydi | `SECRET_KEY`, baza paroli kodda yo'q; `.env` `.gitignore` da | TESTED AND PASSED |
| 1.4 | PostgreSQL'da `arin` bazasi va foydalanuvchisi; Django'ni ulash | `python manage.py migrate` PostgreSQL'da muvaffaqiyatli | TESTED AND PASSED |
| 1.5 | pytest-django sozlash va birinchi test | Test PostgreSQL test-bazasida ishlaydi va o'tadi | TESTED AND PASSED |

**Bog'liqlik:** 1.1 → 1.2 → 1.3 → 1.4 → 1.5 (har biri oldingisiga tayanadi).

**1.4 uchun sizdan kerak:** PostgreSQL o'rnatishda o'rnatilgan `postgres` paroli. Uni chatga emas, `.env` fayliga o'zingiz yozasiz.

## Faza 2 — Foydalanuvchilar (accounts)

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 2.1 | Bo'sh `arin` bazasini qayta yaratish (ruxsat bilan) | 0 ta jadval; ma'lumot yo'qolmagan (oldin 0 qator edi) | TESTED AND PASSED |
| 2.2 | `accounts` ilovasi, `INSTALLED_APPS` | `manage.py check` xatosiz | TESTED AND PASSED |
| 2.3 | `User(AbstractUser)` + `role` (admin / company) | Sukut `company`; superuser `admin`; PostgreSQL CHECK cheklovi | TESTED AND PASSED |
| 2.4 | `AUTH_USER_MODEL`, migratsiya | `accounts_user` bor, `auth_user` yo'q | TESTED AND PASSED |
| 2.5 | Django admin paneli | `/admin/accounts/user/` ro'yxat va rolni ko'rsatadi | TESTED AND PASSED |
| 2.6 | Model testlari (`tests/test_accounts.py`) | 7 ta test o'tadi | TESTED AND PASSED |
| 2.7 | Haqiqiy admin (`createsuperuser`) | Admin `/admin/` ga kira oladi | TESTED AND PASSED |

## Faza 3 — Ro'yxatdan o'tish (kompaniya + ob'ekt + hujjatlar)

Eski "5 — ob'ekt va hujjatlar" fazasi shu yerga qo'shildi: ob'ekt va hujjatlar ro'yxatdan o'tishning bir qismi.

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 3.1 | Fayl validatori `core/validators.py` (PDF/JPG/PNG, ≤ 10 MB, turi baytlardan) | `.exe` → `.pdf` rad etiladi; 10 MB + 1 bayt rad etiladi | TESTED AND PASSED |
| 3.2 | Media: `backend/media/`, tasodifiy fayl nomlari, Git va ochiq internetdan yopiq | Nomni taxmin qilib bo'lmaydi; `media/` `.gitignore` da | TESTED AND PASSED |
| 3.3 | `companies` ilovasi, `Company` modeli | STIR 9 raqam va takrorlanmas; telefon `+998XXXXXXXXX` | TESTED AND PASSED |
| 3.4 | `Company` testlari (`tests/test_companies.py`) | 18 ta test o'tadi | TESTED AND PASSED |
| 3.5 | `sites` ilovasi, `ConstructionSite` modeli | Holat `pending`; muddat > boshlanish; koordinata O'zbekistonda; qavat 1–200; maydon, budjet > 0; ruxsatnoma takrorlanmas | TESTED AND PASSED |
| 3.6 | `ConstructionSite` testlari (`tests/test_sites.py`) | 42 ta test, chegaraviy qiymatlar bilan | TESTED AND PASSED |
| 3.7 | `RegistrationSerializer` (`accounts/serializers.py`) | Xatolar maydon nomi bilan qaytadi | TESTED AND PASSED |
| 3.8 | Serializer testlari (`tests/test_registration_serializer.py`) | 16 ta test o'tadi | TESTED AND PASSED |
| 3.9 | `POST /api/auth/register/` (multipart, bitta tranzaksiya) | 201, holat `pending`, javobda parol yo'q; xatoda yetim fayl qolmaydi | TESTED AND PASSED |
| 3.10 | API testlari (`tests/test_register_api.py`) | Xatoda 400 va bazada ham, diskda ham hech narsa qolmaydi | TESTED AND PASSED |
| 3.11 | `Company` va `Site` admin panelda (`tests/test_admin_panel.py`) | Admin ko'radi; holat faqat o'qish uchun; kompaniya kira olmaydi | TESTED AND PASSED |

**Keyinga qoldirilgan:** SMS orqali telefonni tasdiqlash (tashqi xizmat kerak); ro'yxatdan o'tish rate limit (4-fazada).

## Faza 4 — Kirish (JWT)

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 4.1 | DRF + JWT sozlamalari; sukut bo'yicha API kirishni talab qiladi | Tokensiz → 401; sessiya cookie API uchun hisoblanmaydi; `/register/` ochiq | TESTED AND PASSED |
| 4.2 | `POST /api/auth/login/` → access, refresh, role; rol tokenda | To'g'ri → 200; xato parol / bloklangan → 401 | TESTED AND PASSED |
| 4.3 | `POST /api/auth/token/refresh/` (rotatsiya) | Eski refresh qayta ishlamaydi | TESTED AND PASSED |
| 4.4 | `POST /api/auth/logout/` (blacklist) | Chiqishdan keyin refresh ishlamaydi; access 15 daqiqagacha ishlaydi (JWT cheklovi) | TESTED AND PASSED |
| 4.5 | `GET /api/auth/me/` | Kompaniya o'z arizasi holatini ko'radi; begona ma'lumot yo'q | TESTED AND PASSED |
| 4.6 | `IsPlatformAdmin`, `IsCompany` ruxsatlari | Kompaniya admin API'siga → 403; `is_staff` admin qilmaydi | TESTED AND PASSED |
| 4.7 | Rate limit: login 5/daqiqa, ro'yxatdan o'tish 10/soat | 6-urinish → 429; IP bo'yicha; refresh va `/me` ta'sirlanmaydi | TESTED AND PASSED |
| 4.8 | Testlar (`tests/test_auth.py`, 44 ta) + to'liq to'plam | 174 ta test o'tadi | TESTED AND PASSED |

## Faza 5 — Admin tekshiruvi

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 5.1 | `reviewed_by` (PROTECT), `reviewed_at`; `site_review_matches_status` cheklovi | `pending` ↔ ko'rib chiquvchi yo'q; qaror ↔ ko'rib chiquvchi bor | TESTED AND PASSED |
| 5.2 | `GET /api/admin/sites/` — filtr, qidiruv, 20 tadan sahifa | Admin 200; kompaniya 403; tokensiz 401 | TESTED AND PASSED |
| 5.3 | `GET /api/admin/sites/{id}/` | Fayl yo'li oshkor bo'lmaydi; noma'lum id → 404 | TESTED AND PASSED |
| 5.4 | `GET .../documents/{permit\|cadastre\|certificate}/` | Faqat admin; `nosniff`, `attachment`; noma'lum tur → 404 | TESTED AND PASSED |
| 5.5 | `POST .../approve/` | Admin va vaqt yoziladi; qayta qaror → 409 | TESTED AND PASSED |
| 5.6 | `POST .../reject/` | Sabab ≥ 10 belgi, aks holda 400 | TESTED AND PASSED |
| 5.7 | Bir vaqtdagi ikki qaror (`select_for_update`) | Faqat birinchisi qo'llanadi (qulfsiz test yiqilishi tasdiqlandi) | TESTED AND PASSED |
| 5.8 | `HasApprovedSite` | Faqat egasi va faqat `approved` | TESTED AND PASSED |
| 5.9 | `tests/test_admin_review.py` + to'liq to'plam | 214 ta test o'tadi | TESTED AND PASSED |

**Keyinga qoldirilgan:** rad etilgan arizani qayta yuborish; email/SMS xabarnoma; kompaniyaning o'z hujjatlarini yuklab olishi.

## Faza 6 — Sun'iy yo'ldosh tasviri

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 6.1 | `sites/satellite.py` — 500 × 500 m bbox, Esri rasm URL, OSM havola, manba | Backend faqat URL tuzadi, tashqi so'rov yo'q | TESTED AND PASSED |
| 6.2 | Unit testlar (`tests/test_satellite.py`, 13 ta) | 250 m ≈ 0.002246°; maydon yerda kvadrat; O'zbekiston chekkalarida ishlaydi | TESTED AND PASSED |
| 6.3 | `GET /api/admin/sites/{id}/` ga `satellite` bloki | Admin ko'radi; kompaniya 403 | TESTED AND PASSED |
| 6.4 | To'liq test to'plami | 229 ta test o'tadi | TESTED AND PASSED |
| 6.5 | Qo'lda: Yunusobod sinov nuqtasi URL'i | Esri 200, `image/jpeg`, 800×800; rasmda shahar hududi ko'rindi | TESTED AND PASSED |
| 6.6 | `docs/ARCHITECTURE.md` (API jadvali, D6, D8–D11) | Yangilandi | TESTED AND PASSED |

**Cheklovlar:** Esri — production uchun ArcGIS akkaunt/kalit kerak; tasvir sanasi noma'lum; avtomatik tahlil yo'q.

---|---|
| 6 — sun'iy yo'ldosh | Koordinata bo'yicha Esri World Imagery tasviri |

## Faza F — Frontend (oddiy HTML/CSS/JS, Django `/` da beradi)

**Qarorlar:** texnologiya — oddiy HTML/CSS/JS (build yo'q); tokenlar — access xotirada, refresh `sessionStorage` da
(production'da `httpOnly` cookie'ga o'tkazish tavsiya etiladi); hash-routing (`/#/login`); CSP sarlavhasi.

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| F1 | Django `frontend/` ni `/` da, css/js ni `/static/` da beradi | `/` 200 + CSP; `/api`, `/admin` o'zgarmagan (`tests/test_frontend.py`, 7 ta) | TESTED AND PASSED |
| F2 | Sahifa qobig'i: Eco mavzu, o'zbekcha, mobil | 360 px da gorizontal siljish 0; XSS sinovi o'tdi; CSP va konsol xatosi yo'q | TESTED AND PASSED |
| F3 | `api.js`: token, avtomatik refresh, maydon xatolari | Refresh muvaffaqiyatsiz → login; parallel 401 da 1 ta refresh (mutatsiya bilan tasdiqlangan) | TESTED AND PASSED |
| F4 | `router.js`: rolga qarab ruxsat | 3 rol × 6 manzil jadvali, Orqaga, Chiqish, buzilgan sessiya (26 ta brauzer tekshiruvi) | TESTED AND PASSED |
| F5 | Kirish sahifasi | Xato parol, 429, aloqa yo'q — o'zbekcha; Enter; 1 ta so'rov; kompaniya → #/my | TESTED AND PASSED |
| F6 | Ro'yxatdan o'tish (3 qadam, fayllar) | 201; takroriy STIR maydon ostida + 1-qadamga qaytdi; .exe va 10 MB+ rad; Orqaga saqlaydi (14 ta tekshiruv) | TESTED AND PASSED |
| F6.1 | Backend xabarlari o'zbekchada (`LANGUAGE_CODE='uz'`, `locale/uz/…/django.po`, model nomlari) | Unique, parol, DRF, JWT xabarlari o'zbekcha; to'liq to'plam 236 passed | TESTED AND PASSED |
| F7 | Kompaniya: mening arizalarim | 3 holat, sabab (HTML matn bo'lib qoladi), 'Yangilash', mobil (11 ta tekshiruv) | TESTED AND PASSED |
| F8 | Admin: arizalar ro'yxati | Filtr, qidiruv, sahifalash (20 ta), barqaror tartib (-created_at, -id), filtrlar saqlanadi, XSS, mobil kartochkalar (20 ta tekshiruv) | TESTED AND PASSED |
| F9 | Admin: bitta ariza | Hujjat yuklab olish (token faqat o'z serverga), sun'iy yo'ldosh + yuklanmasa xabar, tasdiqlash (so'rov bilan) / rad etish (≥10 belgi), 409 o'zbekcha, kechikkan javob yangi sahifani buzmaydi (20 ta tekshiruv) | TESTED AND PASSED |
| F10 | Chiqish va yakuniy tekshiruv | Ro'yxatdan o'tish → admin rad etadi → kompaniya sababni ko'radi; har chiqishdan keyin refresh token serverda bekor, 'Orqaga' himoyalangan sahifani ochmaydi (19 ta tekshiruv); backend to'liq to'plami o'tdi | TESTED AND PASSED |

---

## Faza 7 — Loyihani boshqarish (tasdiqlangan ob'ekt uchun)

Modullar: **7A** qavatlar va progress → 7B jadval va prognoz → 7C ishchilar va davomat → 7D materiallar →
7E kechikish narxi va tavsiyalar. Keyinga qoldirilgan: ob-havo API, SOS, AI kamera, BIM (IFC), BLE.

Kelishilgan qarorlar: yangi `management` ilovasi; qavatlar ariza tasdiqlanganda yaratiladi; faqat kompaniya
o'zgartiradi (admin ko'rishi keyinroq); bir nechta qavat parallel "jarayonda" bo'lishi mumkin, sharti —
pastki qavat qabul qilingan.

### 7A — Qavatlar va progress

| # | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 7A.1 | `management` ilovasi, `Floor` modeli, migratsiya | 7 ta qoida bazada (UNIQUE + CHECK); har holat o'z shakliga ega; admin panelda faqat ko'rish (`tests/test_floors.py`, 22 ta) | TESTED AND PASSED |
| 7A.2 | Tasdiqlashda qavatlar yaratiladi (signal `site_approved`) + ma'lumot migratsiyasi | N ta "reja" qavat; rad etishda yo'q; xatoda tasdiqlash ham bekor (mutatsiya bilan tasdiqlangan); migratsiya takrorlansa dublikat yo'q (7 ta test); dev bazada "arin" → 12 qavat | TESTED AND PASSED |
| 7A.3 | Ish qoidalari: boshlash, foiz, qabul qilish, to'xtatish, davom ettirish | Pastki qavat qabul qilinmaguncha boshlanmaydi; foiz 0–99 butun son; sabab 5–1000 belgi; noto'g'ri o'tish → `FloorStateError` (o'zbekcha); qator qulfi mutatsiya bilan tasdiqlangan (`tests/test_floor_rules.py`, 38 ta) | TESTED AND PASSED |
| 7A.4 | API `/api/sites/{id}/floors/…` | Faqat egasi va faqat tasdiqlangan ob'ekt; boshqa kompaniya 404, tasdiqlanmagan 403, admin 403; 400 maydon bilan, 409 o'zbekcha; har javobda `actions` (`tests/test_floors_api.py`, 25 ta) | TESTED AND PASSED |
| 7A.5 | Backend testlari | To'liq to'plam 331 passed; qo'shildi: `actions` haqiqiy qoidalarga mos (har holat × har amal, mutatsiya bilan tasdiqlangan), admin panelda qavatlar faqat ko'rish | TESTED AND PASSED |
| 7A.6 | Frontend: "Ob'ektni ochish", `#/sites/{id}` rangli qavatlar | Bino ko'rinishi (yuqori qavat tepada), 4 rang, tugmalar faqat `actions` dan; foiz surgichi, qabul qilishda so'rov, to'xtatish sababi, 409 → haqiqiy holat; XSS yo'q; begona ob'ekt 404; 360 px da panel birinchi (20 ta tekshiruv) | TESTED AND PASSED |
| 7A.7 | Uchidan-uchigacha tekshiruv va hujjatlar | Ro'yxatdan o'tish → admin tasdiqlaydi → 4 ta kulrang qavat → boshlash, 50%, qabul qilish → 2-qavat ochiladi → qayta yuklashda saqlangan → chiqish (11 ta tekshiruv); to'liq to'plam 333 passed; ARCHITECTURE yangilandi (API, management, D12–D14) | TESTED AND PASSED |

### 7B — Jadval va prognoz

Kelishilgan qarorlar: `TIME_ZONE = Asia/Tashkent`; reja muddat bo'yicha qavatlarga teng bo'linadi; prognoz kamida
1 ta qavat qabul qilingandan keyin; jadval qavatlar javobi ichida qaytadi (alohida endpoint yo'q).

| # | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 7B.1 | `TIME_ZONE = 'Asia/Tashkent'`; ruxsatnoma tekshiruvi `date.today()` → `timezone.localdate()` | UTC 20:30 da Toshkent sanasi ishlatiladi (2 ta mutatsiya bilan tasdiqlangan); API vaqtlari `+05:00`; to'liq to'plam 334 passed | TESTED AND PASSED |
| 7B.2 | `management/schedule.py` — sof hisoblash funksiyalari | Reja oraliqlari (uzluksiz, oxirgisi muddatda), reja va haqiqat, tezlik, prognoz, 4 holat; 1/200 qavat, boshlanmagan, oldinda, orqada, muddat o'tgan, birinchi kunda qabul (`tests/test_schedule.py`, 19 ta; 2 ta mutatsiya) | TESTED AND PASSED |
| 7B.3 | API: qavatlar javobiga `schedule` va har qavatga reja sanalari | `schedule` (holat, reja/haqiqat, tezlik, prognoz) va har qavatga `plan_start`, `plan_end`, `deviation_days`; har amaldan keyin yangilanadi; UTC vaqt Toshkent kuniga aylantiriladi (mutatsiya bilan tasdiqlangan); 5 ta yangi API testi | TESTED AND PASSED |
| 7B.4 | Frontend: "Muddat va prognoz" kartochkasi, qavat panelida reja sanalari | Muddat, prognoz (qizil/yashil), tezlik, reja va haqiqat; qavat rejasi va farqi; qabul qilingach darhol yangilanadi; boshlanmagan / ma'lumot yetarli emas ochiq aytiladi; sana formati bir xil KK.OO.YYYY (12 ta tekshiruv) | TESTED AND PASSED |
| 7B.5 | Testlar, brauzer tekshiruvi, hujjatlar | To'liq to'plam 357 passed; uchidan-uchigacha ssenariyga muddat kartochkasi qo'shildi (13 ta tekshiruv); ARCHITECTURE: prognoz formulasi, D15–D16 | TESTED AND PASSED |

### 7C — Ishchilar va davomat

Kelishilgan qarorlar: ishchilar ro'yxati kompaniya darajasida, davomat ob'ekt bo'yicha; shaxsiy ma'lumot minimal
(F.I.Sh., kasb, ixtiyoriy telefon); ishchi o'chirilmaydi, arxivlanadi; bir ishchi bir kunda bitta ob'ektda;
ortiqcha ish (kuniga > 8 soat, haftasiga > 40 soat) faqat ogohlantirish; "qaysi qavatda" maydoni 7E ga qoldirildi.

| # | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 7C.1 | `Worker` va `Attendance` modellari, migratsiya | 6 ta qoida bazada (ism bo'sh emas, kasb, telefon, kuniga bitta yozuv, holat, soat↔holat); ishchi alohida o'chirilmaydi (`RESTRICT`), akkaunt o'chirilsa hammasi o'chadi; admin panelda faqat ko'rish (`tests/test_workers.py`, 32 ta) | TESTED AND PASSED |
| 7C.2 | Ish qoidalari: ishchi qo'shish/tahrirlash/arxivlash, kunlik davomatni bir yo'la saqlash, ortiqcha ish hisobi | Kunlik varaq butunligicha bitta tranzaksiyada saqlanadi, ro'yxatda yo'q belgi o'chadi; bitta xato bo'lsa hech narsa yozilmaydi, barcha xatolar ishchi id bo'yicha; begona/noma'lum, yangi arxivdagi, o'sha kuni boshqa ob'ektdagi, takrorlangan ishchi, kelajak sana, tasdiqlanmagan ob'ekt rad; ishchi qatori qulflanadi (parallel test); hafta Du–Ya, kun >8 soat, hafta >40 soat (barcha ob'ektlar bo'yicha) (`tests/test_workforce.py`, 58 ta; 8 ta mutatsiya ushlandi) | TESTED AND PASSED |
| 7C.3 | API: `/api/workers/`, `/api/sites/{id}/attendance/?date=…`, haftalik yig'indi | Begona kompaniya ma'lumoti hech bir javobda yo'q (maxfiy ism bilan tekshirilgan); begona id/ob'ekt 404, o'z tasdiqlanmagan ob'ekti 403, token yo'q 401, admin 403; sana formati va 2000–2100 oralig'i; URL `api/` ga ko'chirildi (`tests/test_workforce_api.py`, 55 ta; 5 ta mutatsiya ushlandi) | TESTED AND PASSED |
| 7C.4a | Ob'ekt bo'limlari menyusi (`site-nav.js`), "Ishchilar" sahifasi (`workers.js`) | Qo'shish, joyida tahrirlash, arxivlash/qaytarish, Faol/Arxiv; server xatolari maydon ostida; raqib ishchisi ko'rinmaydi; begona ob'ekt 404, tekshiruvdagi 403; telefonda siljish yo'q (brauzer: 32 ta tekshiruv). Topilgan: bo'sh ismga ikki xabar → bitta (test qo'shildi) | TESTED AND PASSED |
| 7C.4b | Kunlik davomat varag'i (`attendance.js`) | Holat va soat, "Hammasi keldi — 8 soat", boshqa ob'ektda band ishchi "Band: …", server xatosi o'sha qatorda va hech narsa yozilmaydi, belgini olib tashlash, kunlar bo'ylab yurish (kelajakka yo'q), saqlanmagan o'zgarish ogohlantirishi; 404/403; telefonda siljish yo'q (brauzer: 31 ta tekshiruv) | TESTED AND PASSED |
| 7C.4c | Haftalik hisobot (`attendance-week.js`), "Kunlik / Haftalik" almashtirgich | Du–Ya jadval, >8 soat kun va >40 soat jami sariq (40 — sariq emas), boshqa ob'ektlar soati alohida, haftalar bo'ylab yurish; kunlik varaqdan saqlanmagan holda chiqishda so'raladi; "Jami" telefonda doim ko'rinadi (brauzer: 22 ta tekshiruv). Topilgan: boshqa ob'ektdagi uzun kun bu jadvalda sariq "—" bo'lib chiqardi → tuzatildi | TESTED AND PASSED |
| 7C.5 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat interfeys orqali: kirish → ob'ekt → ishchi qo'shish → davomat (10 va 8 soat) → qayta yuklashda saqlangan → haftalikda 10 sariq → arxivlash, tarix saqlanadi → raqib kompaniya 4 ta bo'limda ham "Ob'ekt topilmadi.", nom va ishchilar ko'rinmaydi (19 ta tekshiruv); to'liq to'plam 505 passed | TESTED AND PASSED |

Ma'lum cheklovlar (7C): o'tgan kunlar davomatini muddatsiz o'zgartirish mumkin; sana maydoni ko'rinishi brauzer
tiliga bog'liq; saqlanmagan o'zgarish ogohlantirishi faqat sahifa ichidagi havolalarda (brauzerni yopish/yangilashda yo'q).

### 7D — Materiallar

Kelishilgan qarorlar: material ob'ektga tegishli (nomi, birligi, ixtiyoriy narx USD); qoldiq maydoni yo'q — u
harakatlar daftaridan ("keldi" / "ishlatildi") hisoblanadi, qoldiqdan ortiq sarf rad etiladi; yozuv tahrirlanmaydi,
o'chiriladi (qoldiq manfiy bo'lmasa); "necha kunga yetadi" = qoldiq ÷ so'nggi 7 kun o'rtacha sarfi, < 3 kun sariq;
buyurtma / yetkazib beruvchi DEFERRED.

| # | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 7D.1 | `Material` va `MaterialMovement` modellari, migratsiya `0004_materials`, admin panelda faqat ko'rish | 6 ta qoida bazada (nom bo'sh emas, ob'ektda nom takrorlanmaydi — harf katta-kichikligiga qaramay, birlik ro'yxatdan, narx ≥ 0, harakat turi, miqdor > 0); o'zbekcha xabarlar, kelajak sana rad; ob'ekt / akkaunt o'chirilsa materiallar ham o'chadi (`tests/test_materials.py`, 26 ta; 2 ta mutatsiya ushlandi). Rejadan farq: `RESTRICT` o'rniga `CASCADE` — `RESTRICT` ob'ekt va akkaunt o'chirilishini ham to'sar edi (mutatsiya bilan isbotlandi); "tarixi bor material o'chirilmaydi" 7D.2 da kodda | TESTED AND PASSED |
| 7D.2 | Ish qoidalari: material qo'shish/tahrirlash/o'chirish, keldi/ishlatildi, yozuvni o'chirish, qoldiq va necha kunga yetadi | Qoldiq hech bir kunda manfiy bo'lmaydi (orqa sana bilan yozilgan sarf ham tekshiriladi), rad etilganda "ko'pi bilan X ishlatish mumkin"; ikki parallel sarf bir qoldiqni ikki marta ishlata olmaydi (qulf, parallel test); qoldiqni manfiy qiladigan o'chirish kun va miqdor bilan rad; yozuvi bor material o'chirilmaydi va birligi o'zgarmaydi; nom takrori "name" maydonida; o'rtacha sarf so'nggi 7 kun, yangi materialda o'z kunlariga bo'linadi; < 3 kun sariq (`tests/test_material_rules.py`, 61 ta; 7 ta mutatsiya ushlandi) | TESTED AND PASSED |
| 7D.3 | API `/api/sites/{id}/materials/…`, `/movements/{id}/` | 7 ta endpoint: token yo'q 401, admin 403, o'z tasdiqlanmagan ob'ekti 403; raqib ob'ekti, raqib materiali yoki yozuvi bizning ob'ekt orqali, o'zimizning boshqa ob'ekt materiali bu ob'ekt orqali — 404, maxfiy nom hech bir javobda yo'q; har yozuvdan keyin yangilangan qoldiq va daftar qaytadi; tanadagi `site` e'tiborsiz (`tests/test_materials_api.py`, 30 ta; 4 ta mutatsiya ushlandi). Topilgan: GROUP BY so'rovida `Meta.ordering` ishlamaydi — ro'yxat tartibsiz edi → aniq tartib + test | TESTED AND PASSED |
| 7D.4 | Frontend: "Materiallar" bo'limi (`materials.js` — ro'yxat va qo'shish, `material.js` — bitta material) | Ro'yxat nom bo'yicha: qoldiq, kuniga sarf, necha kunga yetadi, kam qolgani sariq + yuqorida ogohlantirish; qo'shish (xatolar maydon ostida, takror nom), yozuvsiz materialni o'chirish; material sahifasi: qoldiq kartochkasi, keldi/ishlatildi formasi (sana bugundan keyin yo'q), qoldiqdan ko'p va yuk kelishidan oldingi sarf rad, ishlatilgan yukni o'chirish rad, tarix, narx tahriri (birlik yozuvi borida o'chiq); raqib / yo'q material "Material topilmadi.", tekshiruvdagi ob'ekt 403; telefonda siljish yo'q (brauzer: 36 ta tekshiruv + menyu 360 px). Topilgan: 4 bo'lim telefonda sig'mas edi → ixcham menyu; tarix javobiga `today` va `low_stock_days` qo'shildi (ortiqcha 2 so'rov olib tashlandi) | TESTED AND PASSED |
| 7D.5 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat interfeys orqali: kirish formasi → ob'ekt → Materiallar → material qo'shish → kecha 100 keldi, bugun 60 ishlatildi → qoldiq 40, ~1,3 kun, sariq → qayta yuklashda saqlangan, ro'yxat ogohlantirishida → raqib kompaniya sahifalar orqali ham, API orqali ham hech narsa ko'rmaydi va o'zgartira olmaydi (14 ta tekshiruv); to'liq to'plam 623 passed; ARCHITECTURE: modellar jadvali (7C da qolib ketgan Worker, Attendance ham), D18 | TESTED AND PASSED |

Ma'lum cheklovlar (7D): buyurtma / yetkazib beruvchi yo'q (DEFERRED); bugungi to'liq yozilmagan sarf 7 kunlik o'rtachaga kiradi; material tarixi sahifalanmaydi; sana maydoni ko'rinishi brauzer tiliga bog'liq.

### 7E — Kechikish narxi va tavsiyalar

Kelishilgan qarorlar: narxlar har ob'ekt uchun (`SiteCostRates`: ishchi soati, texnika / kun, jarima / kun — hammasi
ixtiyoriy, kiritilmagani "noma'lum", 0 emas); Δ$ = kechikish kunlari × (kunlik o'rtacha ish soati × soat narxi +
texnika / kun + jarima / kun), kechikish kunlari — 7B prognozi bo'yicha muddatdan o'tgan kunlar; tavsiyalar qoidalarga
asoslangan ("AI" deb atalmaydi); hammasi "Qavatlar" sahifasida (5-bo'lim yo'q); ob-havo, SOS, kamera, BLE — DEFERRED.

| # | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 7E.1 | `SiteCostRates` modeli, migratsiya `0005_cost_rates`, admin panelda faqat ko'rish | Har narx ixtiyoriy, aniq saqlanadi; manfiy narx bazada rad (3 ta CHECK); ob'ektga bitta yozuv (UNIQUE); akkaunt o'chirilsa narxlar ham o'chadi (`tests/test_cost_rates.py`, 8 ta; 1 ta mutatsiya ushlandi) | TESTED AND PASSED |
| 7E.2 | `management/costs.py` — sof hisoblash (`delay_cost`) + `labor_hours_per_day` davomatdan | Qismlar alohida (ishchi kuchi, texnika, jarima) va kunlik narxi bilan; kiritilmagan narx yoki davomat yo'q → `None` va `missing`, jami faqat ma'lum qismlar; muddatda → 0, prognoz yo'q → noma'lum; sentlar yaxlitlangan kunlik narxdan (sahifada qo'shilganda mos keladi). Soat — kalendar kuniga (rejadan farq: "davomat yozilgan kunlar" emas — kechikish kalendar kunlarida, aks holda ~7/6 ortiqcha), so'nggi 7 to'liq kun, bugun kirmaydi, birinchi yozuvdan boshlab (`tests/test_costs.py`, 18 ta; 6 ta mutatsiya ushlandi) | TESTED AND PASSED |
| 7E.3 | Tavsiyalar qoidalari (`management/recommendations.py`, `site_overview`) | 7 qoida: kechikish (zarar, hisoblanmagan qismlar, ulgurish uchun kerakli tezlik / muddat o'tgan), reja bo'yicha orqada (prognozgacha), to'xtatilgan qavat (texnika bekor turishi), kam / tugagan material (havola bilan), haftalik > 40 soat, bugungi davomat yo'q, narxlar kiritilmagan; qizil → sariq → ko'k → yashil; begona kompaniya ma'lumoti hech bir tavsiyaga kirmaydi (`tests/test_recommendations.py`, 26 ta; 6 ta mutatsiya ushlandi). Topilgan: muddatdan kech tugagan ob'ektga "har kun yo'qotyapsiz" chiqmasligi testda yo'q edi → test qo'shildi | TESTED AND PASSED |
| 7E.4 | API `GET /api/sites/{id}/overview/`, `GET`/`PUT /api/sites/{id}/cost-rates/` | Tokensiz 401; platforma admini va tasdiqlanmagan o'z ob'ekti 403; begona ob'ekt 404 va uning narxi o'zgarmaydi; PUT — to'liq almashtirish (bo'sh = "noma'lum"), javobda yangi overview; noto'g'ri narx 400 o'zbekcha va hech narsa o'zgarmaydi (`tests/test_overview_api.py`, 16 ta; 3 ta mutatsiya ushlandi); regressiya 163 passed | TESTED AND PASSED |
| 7E.5 | Frontend: "Qavatlar" sahifasida tavsiyalar, kechikish narxi, narxlar formasi (`js/pages/site-overview.js`) | Tavsiyalar server bilan bir xil va tartibda; material havolasi ishlaydi, "Kiritish" formaga olib boradi (manzil o'zgarmaydi); kiritilmagan narx "kiritilmagan" va summa "kamida $X" ($0 emas); xato maydon ostida; saqlangach summa va tavsiyalar darhol yangilanadi, qayta yuklashda saqlanadi; qavat amalidan keyin tavsiyalar yangilanadi; 360 px da siljish yo'q; raqib ko'rmaydi va API 404 (27 ta brauzer tekshiruvi) | TESTED AND PASSED |
| 7E.6 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar (D19) | Faqat UI orqali: yangi ob'ekt (prognoz yo'q, summa o'ylab topilmaydi) → 1-qavat boshlanib qabul qilinadi → karta prognozga o'tadi → narxlar kiritiladi → chiqib qayta kirilganda hammasi joyida (9 ta brauzer tekshiruvi); to'liq to'plam 691 passed; ARCHITECTURE.md: API, hisoblash bo'limi, D19 | TESTED AND PASSED |

Ma'lum cheklovlar (7E): ishchi soati narxi hamma kasb uchun bitta; texnika va jarima summasi qo'lda kiritiladi (shartnomadan); soat — so'nggi 7 kunlik davomat o'rtachasi (yangi ob'ektda bir kunlik ma'lumot ham hisobga olinadi); zarar 7B prognoziga bog'liq — prognoz noaniq bo'lsa, zarar ham taxminiy; tavsiyalar belgilangan qoidalar, o'rganuvchi model emas; valyuta faqat USD.

---

## Faza 8 — Qo'shimcha hujjatlar (litsenziya va loyiha chizmalari)

Maqsad: admin arizani tasdiqlashdan oldin kompaniya litsenziyasini va ob'ekt loyihasini ham ko'radi.

Kelishilgan qarorlar (2026-12-02): litsenziya **ixtiyoriy** (majburiyligi yuristdan aniqlanmaguncha; keyin majburiy
qilish oson); loyiha chizmalari — **bitta PDF, 50 MB gacha, ixtiyoriy**; eski arizalardan hech narsa so'ralmaydi, admin
sahifasida "yuborilmagan"; yuborilgandan keyin hujjat qo'shish — alohida vazifa (rejada yo'q).

| # | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 8.1 | Talablarni aniqlash | Qarorlar yuqorida yozilgan | TESTED AND PASSED |
| 8.2 | Validator: hujjat turiga qarab hajm va tur (`core/validators.py`: umumiy `_check`, yangi `validate_project_document` — faqat PDF, ≤ 50 MB) | Eski `validate_document` nomi, qoidasi va xabarlari o'zgarmagan (eski 13 ta test + xabarlar testi); chizma: 50 MB qabul, +1 bayt rad, JPG/PNG/DWG rad, soxta PDF rad (`tests/test_validators.py`, jami 26 ta; 6 ta mutatsiya ushlandi); regressiya 131 passed; migratsiya kerak emas | TESTED AND PASSED |
| 8.3 | `Company`: `license_number`, `license_document` (`documents/licenses/`, PDF/JPG/PNG ≤ 10 MB), `license_valid_until`; migratsiya `companies/0003_company_license` (faqat qo'shadi, eski qatorlar `''`/`NULL`) | 3 ta cheklov PostgreSQL'da: raqam va hujjat birga (muddat faqat litsenziya bilan), raqam bosh-oxirida bo'sh joysiz, raqam takrorlanmas (bo'sh raqamlar hisobga olinmaydi); Django `clean()` — o'zbekcha maydon xatolari, raqam tozalanadi; admin panelda fayl nomi (`tests/test_companies.py`, 35 ta, 17 tasi yangi; 7 ta mutatsiya ushlandi); regressiya 158 passed | TESTED AND PASSED |
| 8.4 | `ConstructionSite.project_document` (`documents/projects/`, `validate_project_document`, ixtiyoriy); migratsiya `sites/0004_site_project_document` (faqat qo'shadi); admin panelda fayl nomi | Chizmasiz ob'ekt to'g'ri; PDF saqlanadi; 11 MB PDF chizma sifatida qabul, ruxsatnoma sifatida rad; > 50 MB, JPG, PNG, soxta PDF rad (`tests/test_sites.py`, 54 ta, 7 tasi yangi; 4 ta mutatsiya ushlandi); regressiya 175 passed | TESTED AND PASSED |
| 8.5 | Ro'yxatdan o'tish: yangi ixtiyoriy maydonlar + so'rov hajmi chegarasi (100 MB, `config/middleware.py`) | Xatoda bazada ham, diskda ham hech narsa qolmaydi; muddati o'tgan litsenziya rad; >100 MB so'rov 413; 45 test (2 fayl), mutatsiya 8/8, regressiya 250 passed (`--create-db`) | TESTED AND PASSED |
| 8.6 | Admin API: yangi ma'lumotlar va hujjatni yuklab olish (`license`, `project`) | Ariza tafsilotida litsenziya raqami va muddati; `documents.license`/`project` — havola yoki yuborilmagan bo'lsa `null`; yuklab olish faqat admin (401/403), yuborilmagan 404; fayl yo'li oshkor emas (`tests/test_admin_review.py`, 47 ta, 9 tasi yangi; 7 ta mutatsiya ushlandi) | TESTED AND PASSED |
| 8.7 | Frontend: ro'yxatdan o'tish formasi (`js/pages/register.js`); takroriy litsenziya xatosi endi maydon ostida (`Company.clean()` oldindan tekshiradi, PostgreSQL cheklovi saqlanadi) | 4 ta yangi maydon "(ixtiyoriy)"; chizma faqat PDF, 50 MB (11 MB qabul, 50 MB+1 va JPG rad); raqam/hujjat juftligi va muddat qoidasi brauzerda; o'tgan muddat rad; yangi maydonlarsiz va to'liq ariza yuboriladi (bazada tekshirildi); takroriy raqam → xato maydon ostida, 1-qadamga qaytadi; 360 px da siljish yo'q (21 ta brauzer tekshiruvi); model testlari 81 passed, 2 ta mutatsiya ushlandi | TESTED AND PASSED |
| 8.8 | Frontend: admin ariza sahifasi (`js/pages/admin-detail.js`) | Kompaniya bo'limida "Litsenziya": raqam va muddat, yo'q bo'lsa "yuborilmagan", muddati o'tgan bo'lsa qizil belgi; hujjatlar 5 ta: yuborilganlari yuklab olinadi (to'g'ri fayl), yuborilmaganlari "yuborilmagan", tugmasiz va so'rovsiz; 360 px da siljish yo'q (13 ta brauzer tekshiruvi) | TESTED AND PASSED |
| 8.9 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar (D20) | Faqat UI orqali: litsenziya va 11 MB chizma bilan ro'yxatdan o'tish → admin litsenziyani ko'radi, ikkala hujjatni yuklab oladi (chizma to'liq) → tasdiqlaydi → kompaniya "Tasdiqlangan" (8 ta brauzer tekshiruvi). Topilgan va tuzatilgan xato: `review()` chizmani qayta tekshirib faylni ochiq qoldirardi → endi chetlab o'tadi, regressiya testi (tuzatishsiz yiqiladi). To'liq to'plam 752 passed (`--create-db`); ARCHITECTURE (API, modellar, oqim, D20), PROJECT_TREE, CHANGELOG, DEVELOPMENT_HISTORY yangilandi | TESTED AND PASSED |

## Faza 9 — BIM (IFC) va 3D ko'rinish

Maqsad: kompaniya ob'ektning IFC modelini yuklaydi; qavatlar modeldagi qavatlarga bog'lanadi, har qavatning elementlari
soni ko'rinadi; 3D binoda qavatlar 4D rangda.

Kelishilgan qarorlar (2026-12-02): IFC **serverda** o'qiladi, yangi kutubxonasiz (brauzer yuborgan sonlarga
ishonilmaydi); fayl **50 MB gacha**; model qavatlari soni ob'ekt qavatlariga teng bo'lmasa — 400.
Qo'shimcha (tavsiyalar bilan): **F** — faylda bir nechta bino bo'lsa, kompaniya binoni tanlaydi (server ro'yxatini
qaytaradi); **G** — 3D ko'rinish kutubxonasiz SVG izometrik bino (qavatlar ustma-ust, 4D rangda), Three.js qo'shilmaydi;
**H** — IFC fayl saqlanadi (`documents/bim/`), bazada o'qilgan qisqa ma'lumot.
Topilgan: MVP'dagi 3D model IFC geometriyasini emas, sonlardan chizilgan binoni ko'rsatgan; `samples/namuna_bino.ifc`
da qavatlar binoga bog'lanmagan (`IFCRELAGGREGATES` yo'q), `samples/navroz_majmuasi.ifc` da 4 ta bino.
Keyinga qoldirilgan: haqiqiy geometriya (`ifcopenshell`), element darajasidagi holat, zonalar, kamera, BLE.

| # | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 9.1 | Talablarni aniqlash | Qarorlar yuqorida yozilgan | TESTED AND PASSED |
| 9.2 | IFC fayl tekshiruvi (`core/validators.py`: `validate_ifc`) | `.ifc`, `ISO-10303-21;` sarlavha, `FILE_SCHEMA` IFC2X3 / IFC4 (boshqasi o'zbekcha xabar bilan rad); 50 MB qabul, +1 bayt rad; bo'sh va soxta fayl rad; eski validatorlar o'zgarmagan; `.IFC` katta harfda ham, BOM va bo'sh qatorlarga chidamli; faqat birinchi 64 KB o'qiladi; hajm tekshiruvi umumiy `_check_size` ga ajratildi, eski xabarlar o'zgarmadi (`tests/test_validators.py`, 52 ta, 26 tasi yangi; 11 ta mutatsiya ushlandi); regressiya 187 passed; migratsiya kerak emas | TESTED AND PASSED |
| 9.3 | `management/ifc.py` — sof o'quvchi | Ikkala namuna: binolar, qavatlar balandlik tartibida, nomi, elementlar turi bo'yicha; ko'p qatorli yozuv, `''`, `\X2\` kirillcha; binoga bog'lanmagan qavatlar bitta binoga; buzuq / qavatsiz fayl — o'zbekcha xato; 50 MB tezligi o'lchanadi (> 10 s bo'lsa to'xtab maslahat). **Natija:** namunalar fayldagi xom sonlar bilan mos (namuna: 128 to'sin, 118 ustun, 90 devor; Navroz: 4 bino 8/3/2/1 qavat); xona (`IfcSpace`) ichidagi element o'z qavatiga; uchastkadagi element hisoblanmaydi; possessive regex — yopilmagan matn < 1 s da rad; 50 MB (1 mln yozuv) 1,1 s, izohli 1,8 s (`tests/test_ifc.py`, 25 ta; 16 ta mutatsiya ushlandi) | TESTED AND PASSED |
| 9.4 | `BimModel` (ob'ektga bitta), migratsiya `management/0006_bim_model` (faqat jadval qo'shadi); `.ifc` kengaytmasi saqlanadi (`core/storage.py`); admin panelda faqat ko'rish, fayl nomi | Fayl, sxema, bino (GlobalId + nom), qavatlar (JSON), yuklangan vaqt ("kim" maydoni yo'q: kompaniyada bitta foydalanuvchi); PostgreSQL'da: bitta ob'ektga bitta (UNIQUE), sxema faqat IFC2X3/IFC4, bino nomi bo'sh emas; ob'ekt bilan o'chadi; `validate_ifc` (`tests/test_bim_model.py` 11 ta + storage 1 ta yangi; 7 ta mutatsiya, migratsiyada ham, ushlandi); regressiya 143 passed | TESTED AND PASSED |
| 9.5 | Ish qoidasi: yuklash / almashtirish (`save_bim` — `management/models.py`) | Faqat tasdiqlangan ob'ekt; fayl `validate_ifc` + `read_ifc` (xato `file` ostida); qavatlar soni teng emas → "\"Blok A\" modelida 9 ta qavat, ob'ektda esa 12 ta"; bir nechta bino va tanlanmagan → `BimBuildingChoice` (binolar ro'yxati), noma'lum kalit → `building` xatosi; sxema asosiy nomda (IFC4_ADD2 → IFC4); almashtirishda bitta qator, eski fayl faqat commit'dan keyin o'chadi; rad etilgan almashtirishda eski model va fayl joyida; bazada xato bo'lsa yangi fayl o'chadi; ob'ekt qatori qulflanadi (bir vaqtdagi ikki yuklash) (`tests/test_bim_rules.py`, 20 ta; 11 ta mutatsiya ushlandi) | TESTED AND PASSED |
| 9.6 | API `GET`/`PUT /api/sites/{id}/bim/`, `GET …/bim/file/`; `/floors/` da qavatga `bim` | Faqat tasdiqlangan ob'ekt egasi: anonim 401, admin 403, tasdiqlanmagan 403, begona 404 (modeli ham ko'rinmaydi); `PUT` multipart (`file`, `building`) → `{"model"}`; bir nechta bino → 400 `building` + `buildings` ro'yxati, tanlov bilan qayta yuborilsa saqlanadi; fayl yo'li javobda yo'q; yuklab olish `bim-{id}.ifc`, nosniff, no-store; `/floors/` da `bim` (bino, vaqt) va har qavatda `bim` (nomi, elementlar), qavat amallaridan keyin ham (`tests/test_bim_api.py`, 16 ta; 9 ta mutatsiya ushlandi; ortiqcha tekshiruv olib tashlandi); regressiya 247 passed (`test_floors_api` shakl testiga `bim` qo'shildi) | TESTED AND PASSED |
| 9.7 | Frontend: "BIM" bo'limi (`js/pages/site-bim.js`) | Yuklash, bino tanlash, xato maydon ostida, natija jadvali; "Qavatlar"da elementlar; brauzer tekshiruvi | TESTED AND PASSED — brauzer (Edge, headless) 22/22: yorliq, bo'sh holat, brauzer tekshiruvlari (so'rovsiz), IFC4X3 xatosi fayl ostida, 4 binoli faylda mos bino yo'q → hammasi o'chiq + tushuntirish, yuklash → xabar/karta/9 qatorli jadval, yuklab olish baytma-bayt bir xil, almashtirish (bazada 1 qator), "Qavatlar" panelida "Modelda", 3 qavatli ob'ektda "Maktab" avtomatik tanlanadi, boshqa kompaniya → "Ob'ekt topilmadi.", 360 px siljimaydi, JS xatosi yo'q; sinov ma'lumotlari o'chirildi |
| 9.8 | Frontend: SVG 3D ko'rinish | 4D ranglar, qavat bosilganda tafsilot, holat o'zgarsa yangilanadi; 360 px, JS xatosiz, CSP buzilmaydi; brauzer tekshiruvi | TESTED AND PASSED — `js/pages/site-bim-3d.js` (kutubxonasiz izometrik SVG; `dom.js` ga `svg()`; `FLOOR_STATUSES` va `elementsText` `choices.js` ga ko'chdi). Brauzer 17/17: 9 qavat × 3 yuz, pastdan yuqoriga; holat klasslari va CSS ranglari (qabul / to'xtatilgan / reja); legenda; inline style yo'q; bosish, Enter, Space (sahifa siljimaydi), Tab bilan yetish; tafsilot: foiz, modeldagi nom, elementlar, to'xtatish sababi; "Qavatlar"da davom ettirilgan qavat 3D da sariq; 200 qavat: raqamlar 1 / har 5-qavat / 200, chizma 70vh oynada aylanadi, Enter bilan tanlash; 360 px siljimaydi; JS / CSP xatosi yo'q. Regressiya: 9.7 (22/22, 2 marta), 8.9 (8/8) |
| 9.9 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar (D21) | Faqat UI: ro'yxatdan o'tish → tasdiqlash → "Navroz" fayli → bino tanlash → 3D; to'liq to'plam o'tadi | TESTED AND PASSED — uchidan-uchigacha (faqat UI) 11/11: mehmon 3 qavatli ob'ektni ro'yxatdan o'tkazdi → admin tasdiqladi → kompaniya "BIM" ni ochdi → 4 binoli fayl → faqat "Maktab" mos va tanlangan → yuklandi → 3D da 3 qavat, jadvalda model nomlari → "Qavatlar"da boshlangan 1-qavat 3D da sariq (sichqoncha bilan pastki qavat bosildi) → IFC yuklab olindi, baytma-bayt bir xil; JS / CSP xatosi yo'q (400 faqat bitta — bino tanlovi); sinov ma'lumotlari va fayllar o'chirildi. To'liq to'plam `--create-db`: **851 passed** (22 daq 43 s; 752 + 99 yangi). Hujjatlar: ARCHITECTURE (API, `BimModel`, BIM oqimi, D21), PROJECT_TREE, CHANGELOG, DEVELOPMENT_HISTORY (F148–F155, C019–C023) |

Bog'liqlik: 9.2 → 9.3 → 9.4 → 9.5 → 9.6 → 9.7 → 9.8 → 9.9 (9.2 va 9.3 bazasiz).

Ma'lum cheklovlar (9): 3D — sxematik ko'rinish (qavatlar qutisi), haqiqiy geometriya emas; juda ko'p qavatda (≈120 dan ortiq) qavat qalinligi 3 birlikka tushadi — sichqoncha bilan aniq bosish qiyin, Tab/Enter va jadval ishlaydi; IFC2X3 / IFC4 dan boshqa sxemalar qabul qilinmaydi; modelning bino tanlovi qavatlar soniga bog'liq.

Topilgan eski xato (Faza 9 ga tegishli emas, 9.8 brauzer tekshiruvida takrorlandi): "Mening arizalarim" (`js/pages/my-applications.js`) yuklanayotganda boshqa sahifaga o'tilsa, kechikkan `/api/auth/me/` javobi yangi sahifa ustidan chiziladi (`stillOn` tekshiruvi yo'q). Tuzatildi (2026-12-03): sahifa boshida hash eslab qolinadi, kech kelgan javob (muvaffaqiyatli yoki xato) foydalanuvchi boshqa sahifada bo'lsa chizilmaydi — TESTED AND PASSED: brauzer 8/8 (sekin javob va sekin 500 xato — BIM sahifasi joyida; sekin javob haqiqatan berilgani ham tekshiriladi; oddiy ochilish), har ikki tekshiruv olib tashlansa test FAIL beradi (2/2 mutatsiya), regressiya 9.9 11/11. Boshqa sahifalar tekshirildi: `admin-list.js` alohida konteynerga chizadi va `requestId` bilan himoyalangan, qolganlarida `stillOn` bor.

---

## Faza 10 — Ish haqi

Nima uchun bu faza (2026-12-03 tahlili): asosiy ustuvorliklar — kompaniya va ob'ektlarni boshqarish, materiallar, davomat,
ish haqi, xarajat nazorati. Kodda ish haqi umuman yo'q (ishchida stavka yo'q, kechikish narxida hamma kasbga bitta soat
narxi), `budget_usd` esa hech qayerda ishlatilmaydi. Ish haqi — xarajat nazoratining (Faza 11) asosi. Faza 12 — yangi
ob'ekt qo'shish va rad etilgan arizani qayta yuborish.

Kelishilgan qarorlar (2026-12-03):
- **P1 Valyuta — so'm (UZS)**, Decimal, tiyingacha. Budjet USD da — Faza 11 da kurs masalasi hal qilinadi.
- **P2 Oylik maosh** har ishchiga, tarix bilan; o'zgarish oy boshidan kuchga kiradi (bir oyda bitta oylik).
- **P3 Hisob — kunlarga mutanosib:** asosiy summa = oylik × "keldi" kunlari ÷ oyning ish kunlari (barcha ob'ektlar bo'yicha).
  "Kasal" va "ta'tilda" to'lanmaydi (qonunga bog'liq hisob — keyinga, sahifada aniq yoziladi).
- **P4 Ish kunlari sonini kompaniya kiritadi** (tizim Du–Sh sonini taklif qiladi); oy yopilganda qulflanadi.
- **P5 Ortiqcha ish — kuniga 8 soatdan ortig'i**: soat narxi = oylik ÷ (ish kunlari × 8), × kompaniya koeffitsienti
  (kiritilmasa 1.0). Haftalik 40 soat to'lovga ta'sir qilmaydi (6 kunlik haftada oddiy ish ham 48 soat) — ogohlantirish bo'lib qoladi.
- **P6 Oyni yopish** — summalar saqlanadi (keyin o'zgarmaydi); yopilgan oyning davomati, oyligi va ish kunlari o'zgarmaydi (409).
  To'lovlar faqat yopilgan oyga, jami hisoblangandan oshmaydi.
- Soliq va ushlanmalar doiradan tashqarida: "hisoblangan summa, soliqlarsiz".

| № | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 10.1 | Talablarni aniqlash | Qarorlar (P1–P6) yuqorida yozilgan | TESTED AND PASSED |
| 10.2 | `WorkerSalary` modeli (ishchi, oy, oylik) + migratsiya `management/0007_worker_salary` (faqat jadval qo'shadi) | Oylik 0,01 — 1 mlrd so'm (tiyingacha); ishchi + oy takrorlanmas; oy — 1-kun (o'zbekcha xabar); tarix (yangisi birinchi); kompaniya akkaunti bilan o'chadi; admin faqat ko'radi; hammasi PostgreSQL'da ham (`tests/test_worker_salary.py`, 17 ta; 10 ta mutatsiya, migratsiyada ham, ushlandi); regressiya 68 passed; ishlab chiqish bazasiga qo'llandi | TESTED AND PASSED |
| 10.3 | `PayrollMonth` (kompaniya, oy, ish kunlari, koeffitsient, yopilgan vaqt) va `PayrollLine` (yopilgandagi summalar) + migratsiya `management/0008_payroll_month` (faqat jadvallar qo'shadi) | Kompaniya + oy takrorlanmas; oy — 1-kun; ish kunlari 1–31 (bazada) va o'sha oy kunlaridan oshmaydi (kabisa yili hisobga olinadi, o'zbekcha xabar); koeffitsient 1–5, sukut 1; qator: ishchiga bitta, oylik > 0, kunlar ≤ 31, soat va summalar ≥ 0, jami = asosiy + ortiqcha (bazada); qatori bor ishchini o'chirib bo'lmaydi, kompaniya akkaunti bilan hammasi o'chadi; admin faqat ko'radi. Ob'ektlar bo'yicha taqsimot saqlanmaydi — yopilgan oy qulflangani uchun qayta hisoblanadi (Faza 11) (`tests/test_payroll_month.py`, 31 ta; 24 ta mutatsiya ushlandi — birinchi urinishda bittasi o'tib ketdi, takroriy qator testi boshqa summalar bilan kuchaytirildi); regressiya 127 passed; ishlab chiqish bazasiga qo'llandi | TESTED AND PASSED |
| 10.4 | Hisoblash `management/payroll.py` (sof funksiya, Django'siz) | `worker_pay()`: asosiy = oylik × "keldi" kunlari ÷ ish kunlari; ortiqcha soat — har kunning 8 dan oshgani (qisqa kun ayirmaydi); ortiqcha ish = soat × (oylik ÷ (ish kunlari × 8)) × koeffitsient, soat narxi yaxlitlanmaydi; natija tiyingacha (ROUND_HALF_UP) bir marta; kasal / ta'til / kelmadi to'lanmaydi; normadan ortiq kun kunlik narxda; oyligi yo'q → `None` + `salary_missing` (kunlar saqlanadi); ob'ektlar ulushi: asosiy — kunlar, ortiqcha — soatlar bo'yicha, tiyingacha kesilib qolgan tiyinlar eng katta ulushga (tenglikda birinchisiga) — yig'indi doim jamiga teng; noto'g'ri argument → `ValueError` (`tests/test_payroll.py`, 22 ta; 16 ta mutatsiya ushlandi; test `split()` da tiyin noto'g'ri tomonga ketishini topdi — tuzatildi) | TESTED AND PASSED |
| 10.5 | Qoidalar: oylik belgilash, oyni ochish / yopish, yopilgan oyning davomatini qulflash | `management/models.py`: `set_salary`, `payroll_sheet` (yangi oy uchun Du–Sh soni va oldingi oyning koeffitsienti taklif qilinadi), `save_month_settings`, `month_pay`, `close_month`; `save_day` da oy qulfi; `AttendanceView` → 409. Yopish: faqat oy tugagach, ish kunlari saqlangan bo'lsa, bitta tranzaksiyada, ikki marta emas; kelgan kuni bor-u oyligi yo'q ishchi bo'lsa — rad (ismlari bilan). Ro'yxat: oyda davomati borlar + oyligi bor faol ishchilar. Yopilgan oyga (va undan oldingi oylarga) oylik, ish kunlari, davomat → 409. Varaq qatori `select_for_update` bilan qulflanadi — parallel davomat va yopish bir-birini kutadi (ikki tomonlama parallel test) (`tests/test_payroll_rules.py`, 59 ta; 23 ta mutatsiya ushlandi — birinchi urinishda 2 tasi o'tib ketdi, xabar testi va teskari parallel test qo'shildi); regressiya 255 passed | TESTED AND PASSED |
| 10.6 | To'lovlar (`PayrollPayment`) | `PayrollPayment` (qator, summa, sana) + migratsiya `management/0009_payroll_payment` (faqat jadval qo'shadi); `add_payment`, `lines_with_balance`. Faqat yopilgan oyning qatoriga; summa > 0, tiyingacha (bazada ham > 0); jami to'langan ≤ hisoblangan — oshsa qoldiq ko'rsatiladi, to'liq to'langanda "To'liq to'langan."; sana YYYY-MM-DD, bo'sh → bugun, kelajak va oydan oldingi sana rad; begona kompaniya qatori → 404; qator `select_for_update` bilan qulflanadi (parallel test: ikki to'lov birga ortiqcha to'lay olmaydi); qoldiq saqlanmaydi, hisoblanadi; kompaniya akkaunti bilan o'chadi; admin faqat ko'radi (`tests/test_payroll_payment.py`, 28 ta; 16 ta mutatsiya, migratsiyada ham, ushlandi); regressiya 206 passed; ishlab chiqish bazasiga qo'llandi | TESTED AND PASSED |
| 10.7 | API: `/api/payroll/?month=`, oylik, yopish, to'lovlar | `GET/PUT /api/payroll/{YYYY-MM}/` (oy jadvali: ochiq oyda jonli hisob, yopiqda saqlangan qatorlar + to'langan / qoldiq; sozlamalar), `POST /api/payroll/{YYYY-MM}/close/`, `GET/POST /api/payroll/lines/{id}/payments/` (201), `GET/PUT /api/workers/{id}/salary/`. Faqat kompaniya akkaunti (tokensiz 401, admin 403); begona ishchi / qator → 404, ma'lumoti chiqmaydi; xatolar maydon ostida (400), yopilgan oy → 409 `detail`; summalar JSON son. Payload: `management/serializers.py` (`payroll_payload`, `line_payments_payload`, `salary_history_payload`) (`tests/test_payroll_api.py`, 38 ta; 15 ta mutatsiyadan 14 tasi ushlandi, 1 tasi natijaga ta'sir qilmaydi — `None`ni 0 deb qo'shish jamini o'zgartirmaydi; birinchi urinishda 2 tasi o'tib ketdi — oyning oxirgi kuni va boshqa qator to'lovlari testlari qo'shildi); regressiya 191 passed | TESTED AND PASSED |
| 10.8 | Frontend: "Ish haqi" sahifasi, ishchida oylik | `frontend/js/pages/payroll.js` (`#/payroll/YYYY-MM`, `#/payroll` → joriy oy); yon menyuda "Ish haqi" (tasdiqlangan ob'ekti bor kompaniyaga, butun kompaniya uchun). Oy tanlash (‹ › va oy maydoni); sozlamalar (ish kunlari, koeffitsient; saqlanmagan bo'lsa taklif bilan ogohlantirish); ishchilar: kunlar, ortiqcha soat, asosiy + ortiqcha = jami, oyligi yo'qlar qizil; jami / to'langan / qoldiq; "Oyni yopish" (tasdiqlash so'raladi; oy tugamagan yoki sozlama saqlanmagan bo'lsa sababi bilan o'chiq); yopilgan oyda qator bo'yicha to'lov (summa qoldiq bilan to'ldiriladi, tarix); oylik belgilash (ishchi, oy, summa, tarix). Server xatolari maydon ostida, 409 xabari formada. Tuzatildi: `apiForm` maydonsiz xatoda (409) bo'sh xabar ko'rsatardi. Brauzer tekshiruvi 25 holat (menyu, sozlama xatosi, oyligi yo'q bilan yopish rad, oylik → yopish → to'lov → ortiqcha to'lov rad, yopilgan oyga oylik 409, 360 px, noto'g'ri oy, kutilayotgan kompaniyada menyu yo'q, konsol toza) — hammasi o'tdi; `tests/test_frontend.py` 7 passed | TESTED AND PASSED |
| 10.9 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat UI: oylik → davomat → hisob → yopish → to'lov; to'liq to'plam o'tadi | TESTED AND PASSED — uchidan-uchigacha (faqat UI) 12/12: "Davomat" sahifasida o'tgan oyga 2 kun (biri 10 soat) → "Ish haqi"da "Oylik kiritilmagan" → oylik 5 200 000 va sozlamalar (26 kun, koeffitsient 2) → 400 000 + 100 000 = 500 000 → oy yopildi → 300 000 va 200 000 to'lov, qoldiq 0, tarixda 2 ta → yopilgan oy davomatini o'zgartirish 409 → summa o'zgarmadi; konsol toza; sinov ma'lumotlari o'chirildi. To'liq to'plam: **1046 passed** (20 daq 38 s; 851 + 195 yangi). Hujjatlar: ARCHITECTURE (API, 4 model, ish haqi oqimi, D22–D23), PROJECT_TREE, CHANGELOG, DEVELOPMENT_HISTORY (F156–F166, C025–C029), PROJECT_OVERVIEW |

Bog'liqlik: 10.2 → 10.3 → 10.4 → 10.5 → 10.6 → 10.7 → 10.8 → 10.9 (`Worker`, `Attendance` ga tayanadi).

---

## Faza 11 — Budjet nazorati

Nima uchun (asosiy ustuvorliklardan "xarajat nazorati"): ob'ektning `budget_usd` maydoni hech qayerda ishlatilmaydi,
xarajatlar esa uch joyda va ikki valyutada: ish haqi (so'm, kompaniya bo'yicha), materiallar (USD, faqat joriy narx),
texnika / subpudrat umuman yozilmaydi. Kechikish narxi — prognoz, haqiqiy xarajat emas (alohida ko'rsatiladi).

Kelishilgan qarorlar (2026-12-07):
- **B1 Valyuta:** budjet USD da qoladi. Har oy uchun kursni (1 $ = N so'm) kompaniya kiritadi; so'mdagi xarajatlar o'sha
  oy kursi bilan USD ga o'tadi. Kurs kiritilmagan oy hisobotda ogohlantirish bilan, jamiga kirmaydi. Tashqi servis yo'q.
  Oyning ish haqi yopilgach, o'sha oy kursi ham o'zgarmaydi (yopilgan summa USD da ham qotadi).
- **B2 Materiallar — kirim paytidagi narx:** "keldi" yozuvi o'sha paytdagi narxni saqlaydi (sukut — materialning narxi);
  xarajat = kirim miqdori × o'sha narx. Mavjud kirimlarga migratsiyada materialning hozirgi narxi yoziladi.
  Narxsiz kirim "narxi noma'lum" deb sanaladi va ogohlantiriladi.
- **B3 Boshqa xarajatlar daftari:** ob'ektga yozuv — sana, turi (texnika / subpudrat / transport / boshqa), summa (so'm), izoh.
  Xato yozuvni o'chirish mumkin.
- **B4 Ish haqi:** yopilgan oylar — aniq xarajat; ochiq oy davomatdan taxminiy, "hisoblanmoqda" deb alohida, jamiga kirmaydi.
  Ishchi bir necha ob'ektda ishlasa, summa ob'ektlarga bo'linadi: asosiy — kunlar, ortiqcha — soatlar bo'yicha (10.4 `split`).
- **B5 Ogohlantirishlar:** budjetning 80% va 100% i; xarajat foizi qurilish foizidan 10 punktdan ko'p oldinda bo'lsa.

| № | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 11.1 | Talablarni aniqlash | Qarorlar (B1–B5) yuqorida yozilgan | TESTED AND PASSED |
| 11.2 | `ExchangeRate` (kompaniya, oy, 1 $ = N so'm) + migratsiya, `set_rate` qoidasi | `ExchangeRate` + migratsiya `management/0010_exchange_rate` (faqat jadval qo'shadi); `set_rate`. Kompaniya + oy takrorlanmas; kurs 1 — 1 000 000 so'm, tiyingacha (bazada ham); oy — 1-kun (o'zbekcha xabar); son bo'lmasa aniq xabar; qayta yuborilsa almashtiriladi; ish haqi yopilgan oyga (kursi bo'lsa ham, bo'lmasa ham) → 409, boshqa oylar va boshqa kompaniyalar ochiq; `PayrollMonth` qatori qulflanadi — yopilayotgan oyga kurs kutadi va 409 oladi (parallel test); kompaniya akkaunti bilan o'chadi; admin faqat ko'radi (`tests/test_exchange_rate.py`, 32 ta; 13 ta mutatsiya, migratsiyada ham, ushlandi); regressiya 133 passed; ishlab chiqish bazasiga qo'llandi | TESTED AND PASSED |
| 11.3 | Kirim narxi: `MaterialMovement.price_usd` + migratsiya (mavjud kirimlarga materialning hozirgi narxi) | `MaterialMovement.price_usd` + migratsiya `management/0011_movement_price` (maydon + mavjud kirimlarga materialning hozirgi narxi + cheklov). `record_movement`: narx berilmasa — materialning o'sha paytdagi narxi, bo'sh (`null` / `""`) — noma'lum; ishlatildida narx → xato (bazada ham: narx faqat kirimda, ≥ 0); material narxi keyin o'zgarsa eski kirim o'zgarmaydi; narx tekshiruvi `_price_or_error` ga ajratildi — material narxi ham shu bilan (xabarlar o'zgarmadi). Migratsiya testi: 0010 holatida eski kirimlar → 0011 (narxli material kirimi to'ldirildi, narxsizi va ishlatildi — `NULL`) → orqaga (ustun olib tashlandi, yozuvlar qoldi). Ishlab chiqish bazasida harakat yo'q edi — mavjud ma'lumot o'zgarmadi (`tests/test_movement_price.py`, 24 ta; 11 ta mutatsiya, migratsiyada ham, ushlandi); regressiya 186 passed (materiallar testlari o'zgarmay o'tdi); ishlab chiqish bazasiga qo'llandi | TESTED AND PASSED |
| 11.4 | `SiteExpense` (ob'ekt, sana, turi, summa so'm, izoh) + migratsiya, qo'shish / o'chirish qoidalari | Summa > 0, tur — ro'yxatdan, sana kelajakda emas; faqat o'z ob'ekti (begona 404); 38 test, mutatsiya 16/16; ishlab chiqish bazasiga qo'llandi | TESTED AND PASSED |
| 11.5 | Ish haqining ob'ektlar bo'yicha ulushi (yopilgan oylar + ochiq oy taxmini) | Har yopilgan qator uchun ob'ektlar ulushi yig'indisi qator jamiga **teng**; bir ob'ektda ishlagan — to'liq o'sha ob'ektga; ochiq oy alohida. `site_payroll(site)` (oyma-oy: `closed`, `total_uzs`, `salary_missing`); yopilgan oy — saqlangan `PayrollLine` asosiy kunlar, ortiqcha soatlar bo'yicha bo'linadi (qayta hisoblanmaydi); ochiq oy — jonli taxmin, oyligi yo'qlar soni alohida; bo'lish `payroll.site_shares` ga ajratildi (`worker_pay` ham shuni ishlatadi), `_month_days` umumiy. Migratsiya yo'q. Cheklov: ob'ekt o'chirilsa davomati ham o'chadi va yopilgan ulushi qolgan ob'ektlarga o'tadi (`tests/test_site_payroll.py`, 16 ta; 13 ta mutatsiya ushlandi); ish haqi regressiyasi 164 passed | TESTED AND PASSED |
| 11.6 | Budjet hisobi `management/budget.py` (sof funksiya) | Oy × tur bo'yicha xarajat, USD ga kurs bilan; jami, foiz, qoldiq; kurssiz oylar va narxsiz kirimlar ro'yxati; B5 ogohlantirishlari; Decimal, bir marta yaxlitlash. `site_budget` (sof): oy × 6 tur (materiallar, ish haqi, texnika, subpudrat, transport, boshqa) katakchalari, har biri bir marta tiyinga yaxlitlanadi, jamilar — katakchalar yig'indisi; materiallar USD da (kurs kerak emas); kurssiz oyning so'm summalari `None` (0 emas) va `missing_rate_months` da; ochiq oy ish haqi — `estimate_usd`, jamiga kirmaydi; narxsiz kirimlar soni va material nomlari; qoldiq manfiy bo'lishi mumkin; ogohlantirishlar ko'rsatiladigan (1 xonali) foiz bo'yicha: ≥ 80 `budget_80`, ≥ 100 `over_budget`, sarf − qurilish > 10 punkt `ahead_of_progress`. `budget_of(site)` (bazadan yig'adi) va `built_percent(site)` (qavatlar sahifasi bilan bir xil formula). Migratsiya yo'q (`tests/test_budget.py`, 30 ta; 20 ta mutatsiya ushlandi); regressiya 313 passed | TESTED AND PASSED |
| 11.7 | API: `/api/sites/{id}/budget/`, `/api/rates/{YYYY-MM}/`, `/api/sites/{id}/expenses/`, kirimga narx | Faqat o'z kompaniyasi (begona 404, admin 403); xatolar maydon ostida; yopilgan oy kursi 409. `GET /api/sites/{id}/budget/` (jami, turlar, oylar: kurs, `rate_locked`, kurssiz katakcha `null`, ochiq oy taxmini; ogohlantirishlar), `GET/PUT /api/rates/{YYYY-MM}/` (`{month, uzs_per_usd, locked}`, kompaniya akkaunti), `GET/POST /api/sites/{id}/expenses/` (201), `DELETE .../expenses/{eid}/` (yangilangan ro'yxat; boshqa ob'ekt / kompaniya → 404); material tarixida kirim narxi `price_usd`. Tasdiqlanmagan o'z ob'ekti 403; tokensiz 401. Payload: `budget_payload`, `rate_payload`, `expenses_payload` (`tests/test_budget_api.py`, 38 ta; 16 ta mutatsiya ushlandi); regressiya 232 passed | TESTED AND PASSED |
| 11.8 | Frontend: ob'ekt menyusida "Budjet" — umumiy holat, turlar, oylar jadvali (kurs kiritish bilan), xarajat daftari; material kirimida narx | Budjet / sarflangan / qoldiq / foiz va qurilish foizi; kurssiz oy belgilangan; 360 px. `frontend/js/pages/budget.js` (`#/sites/{id}/budget`, menyuda "Materiallar"dan keyin): ogohlantirishlar (budjet, qurilishdan oldinda, kurssiz oylar, narxsiz kirimlar, oyligi yo'qlar), budjet / sarflangan / qoldi (ortiqcha — qizil), sarf va qurilish chiziqlari (kenglik `style.width` orqali — `style=""` atributini CSP bloklaydi), turlar, oylar (har oyda kurs formasi; ish haqi yopilgan oyda qulflangan; kurssiz katakcha "kurs kerak"; ochiq oy taxmini), xarajat daftari (qo'shish, o'chirish tasdiq bilan, jami). Material sahifasida kirim narxi maydoni (faqat "Keldi"da; bo'sh — joriy narx) va tarixda narx. `.field[hidden]` tuzatildi (`display: flex` `hidden`ni bosib ketardi). Brauzer tekshiruvi 28/28 (menyu, kurs xatosi / saqlash / qulf, taxmin, xarajat xatosi / qo'shish / o'chirish, kirim narxi, ish haqi yopilgach jami 821,25 $ = 690 + 31,25 + 100, chiziqlar, 360 px, begona ob'ekt, konsol); materiallar tekshiruvlari 7D.4 va 7D.5 (selektorlari yon menyuga moslandi) to'liq o'tdi; `tests/test_frontend.py` 7 passed | TESTED AND PASSED |
| 11.9 | "Bugun nima qilish kerak"ga budjet tavsiyalari | B5 holatlari, kurs kiritilmagan oy, narxsiz kirimlar — har biri testda. `recommendations._budget_tips` (`budget_of` dan): `budget_over` (qizil, "Budjet tugadi: N% sarflandi ($…), ortiqcha $…"), `budget_80` (sariq, qoldiq bilan), `spend_ahead` (sariq, sarf va qurilish foizi), `budget_rate_missing` (info, oylar nomi bilan), `receipt_price_missing` (info, materiallar nomi, havola "Materiallar"ga); qolganlari havola "Budjet"ga. `test_most_urgent_first` kutgan ro'yxatiga yangi `receipt_price_missing` qo'shildi (testdagi kirim narxsiz — yangi qoida to'g'ri ishladi) (`tests/test_budget_tips.py`, 10 ta; 10 ta mutatsiyadan 9 tasi ushlandi, 1 tasi natijaga ta'sir qilmaydi — `budget.py` "over_budget" va "budget_80" ni hech qachon birga bermaydi); tavsiyalar va overview API testlari 52 passed | TESTED AND PASSED |
| 11.10 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat UI: kurs → kirim narxi bilan → xarajat → ish haqi yopildi → budjet sahifasida to'g'ri jami; to'liq to'plam o'tadi | TESTED AND PASSED — uchidan-uchigacha (faqat UI) 17/17: narxsiz material qo'shildi → o'tgan oy kursi 12 800 → kirimlar (Sement 10 t × 50 $, Armatura narxsiz — tarixda "narxsiz") → transport 1 280 000 so'm → ochiq oyda ish haqi faqat taxmin (jami 600 $) → "Ish haqi"da oy yopildi → budjet 631,25 $ = 500 + 31,25 + 100, qoldi 4 368,75 $, 12,6%, kurs qulflangan, ogohlantirishlar (qurilishdan oldinda, narxsiz kirim) → "Qavatlar"da `spend_ahead` va `receipt_price_missing` tavsiyalari, "Ochish" budjet va materiallarga olib boradi → qayta yuklangach ham 631,25 $ → chiqish; konsol toza; sinov ma'lumotlari o'chirildi. To'liq to'plam: **1235 passed** (16 daq 18 s; 1046 + 189 yangi). Hujjatlar: ARCHITECTURE (API, 2 model, budjet oqimi, D24), PROJECT_TREE, CHANGELOG, DEVELOPMENT_HISTORY (F167–F178, C030–C034), PROJECT_OVERVIEW |

Bog'liqlik: 11.2, 11.3, 11.4, 11.5 bir-biridan mustaqil → 11.6 (hammasiga tayanadi) → 11.7 → 11.8 → 11.9 → 11.10.

Doiradan tashqarida: budjetni o'zgartirish (ariza ma'lumoti, admin tekshirgan), soliqlar, kursni avtomatik olish, kechikish
narxini haqiqiy xarajatga qo'shish (u prognoz — budjet sahifasida alohida "xavf" bo'lib turadi).

---

## Faza 12 — Ob'ektlarni boshqarish

Nima uchun: hozir kompaniya faqat ro'yxatdan o'tishda bitta ob'ekt yubora oladi. Ikkinchi ob'ekt qo'shib bo'lmaydi,
rad etilgan ariza esa abadiy rad etilgan bo'lib qoladi — kompaniya xatoni tuzatib qayta yubora olmaydi.

Kelishilgan qarorlar (2026-12-08):
- **R1 Qayta yuborish — o'sha arizani tahrirlab:** faqat `rejected` ariza tahrirlanadi va yana `pending` ga qaytadi
  (tekshiruvchi va vaqt tozalanadi). `pending` va `approved` ariza tahrirlanmaydi (409).
- **R2 Tekshiruv tarixi saqlanadi:** har bir qaror (tasdiq / rad, sabab, kim, qachon) alohida yozuv; admin qayta
  tekshirganda avvalgi rad sabablarini ko'radi, kompaniya ham.
- **R3 Hujjatlar:** qayta yuborishda eski fayllar qoladi; kompaniya xohlagan hujjatni almashtiradi, eski fayl
  tranzaksiya muvaffaqiyatli tugagach diskdan o'chiriladi (xato bo'lsa yangi fayl o'chiriladi).
- **R4 Yangi ob'ekt:** ro'yxatdan o'tishdagi ob'ekt qadami bilan bir xil maydonlar va qoidalar (bitta umumiy
  tekshiruv — takrorlanmaydi); ariza `pending` bo'lib admin tekshiruviga tushadi; tasdiqlanganda qavatlar mavjud
  signal orqali yaratiladi.

| № | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 12.1 | Talablarni aniqlash | Qarorlar (R1–R4) yuqorida yozilgan | TESTED AND PASSED |
| 12.2 | `SiteReview` (ob'ekt, qaror, sabab, admin, vaqt) + migratsiya (mavjud tasdiq / rad qarorlari tarixga ko'chiriladi); `review()` har qarorni yozadi | Har qaror — bitta yozuv, `review()` bilan bitta tranzaksiyada; rad — sabab majburiy (bazada ham); mavjud ma'lumot ko'chishi migratsiya testida; admin faqat ko'radi. `SiteReview` + migratsiya `sites/0005_site_review` (jadval + mavjud tasdiq / rad qarorlari ko'chiriladi; orqaga — jadval olib tashlanadi, arizalar qoladi). Bazada: qaror faqat approved / rejected, rad — sabab bilan, tasdiq — sababsiz, ob'ektga bitta tasdiq; tekshiruvchi `PROTECT`; ob'ekt bilan o'chadi. `review()` holat va tarix yozuvini bitta tranzaksiyada yozadi (vaqt bir xil); qayta qaror va sababsiz rad hech narsa yozmaydi (`tests/test_site_review.py`, 14 ta; 12 ta mutatsiya, migratsiyada ham, ushlandi — birinchi urinishda bittasi o'tib ketdi: noma'lum qarorni sabab cheklovi ham rad etardi, test endi aynan `review_decision_valid` ni tekshiradi); regressiya 136 passed; ishlab chiqish bazasiga qo'llandi (1 ta qaror ko'chdi) | TESTED AND PASSED |
| 12.3 | Ob'ekt arizasi tekshiruvini umumiy qilish (ro'yxatdan o'tish va yangi ob'ekt bitta qoidadan foydalanadi) | Ro'yxatdan o'tish testlari o'zgarmay o'tadi; xato xabarlari va maydon nomlari bir xil. `sites/application.py`: `SITE_FIELDS`, `prefixed_errors`, `SiteApplicationSerializer` (ob'ekt maydonlari + `check_site(attrs, site=None)` — saqlanmagan ob'ekt va `site_` nomli xatolar; mavjud arizani yangilashi mumkin, o'z ruxsatnoma raqami takror hisoblanmaydi); `RegistrationSerializer` undan meros oladi; `delete_stored_files` → `core/storage.py`. (`tests/test_site_application.py`, 11 ta; 6 ta mutatsiya ushlandi); ro'yxatdan o'tish, akkaunt, kompaniya, saqlash testlari 142 passed — o'zgarmagan | TESTED AND PASSED |
| 12.4 | `NewSiteSerializer` (`sites/application.py`) — yangi ob'ekt arizasi: `is_valid()` → `save(company=...)` | Faqat kompaniya akkaunti (12.6 da view tekshiradi); `pending`; ruxsatnoma raqami takrorlanmas (parallel so'rovda ham); fayllar tekshiriladi, xatoda diskda qolmaydi | TESTED AND PASSED — `test_new_site.py` 13 ta, mutatsiya 8/8, ro'yxatdan o'tish regressiyasi 114 ta o'tdi |
| 12.5 | `resubmit_site(company, site_id, data)` — rad etilgan arizani tuzatib qayta yuborish | Faqat o'z `rejected` arizasi (begona 404, boshqa holat 409); qator qulflanadi; hujjat almashtirilsa eskisi commit'dan keyin o'chadi; tarix saqlanib qoladi | TESTED AND PASSED — `test_resubmit_site.py` 16 ta, mutatsiya 16/16, regressiya 176 ta o'tdi. 409 ni API (12.6) `SiteNotRejected` dan qaytaradi |
| 12.6 | API: `POST /api/sites/` (multipart, 201), `GET /api/sites/{id}/application/` (o'z arizasi + tarix), `PUT /api/sites/{id}/application/` (qayta yuborish, multipart); admin arizasida tarix | Tokensiz 401, admin 403, begona 404; xatolar maydon ostida; hajm chegarasi (413) ishlaydi; hujjat yo'llari berilmaydi | TESTED AND PASSED — `test_site_application_api.py` 27 ta, mutatsiya 14/14, regressiya 185 ta o'tdi. Kompaniyaga admin nomi va fayl yo'llari ko'rsatilmaydi |
| 12.7 | Frontend: "Yangi ob'ekt" sahifasi (ro'yxatdan o'tishdagi ob'ekt formasi qayta ishlatiladi) va "Ariza holati"da tugma | Xatolar maydon ostida; yuborilgach "Ariza holati"da `Tekshiruvda`; 360 px | TESTED AND PASSED — `#/my/new`; ob'ekt formasi `js/site-form.js` ga ko'chirildi (ro'yxatdan o'tish ham undan foydalanadi); brauzer tekshiruvi `check_12_9.js` |
| 12.8 | Frontend: rad etilgan arizani tahrirlash — maydonlar to'ldirilgan, joriy hujjatlar nomi, ixtiyoriy almashtirish, rad sabablari tarixi; admin sahifasida tarix | Faqat rad etilganda tugma; qayta yuborilgach `Tekshiruvda`; admin avvalgi sabablarni ko'radi | TESTED AND PASSED — `#/my/sites/{id}`; hujjat **nomi emas**, "Yuborilgan / Avval yuborilmagan" ko'rsatiladi (diskdagi nom tasodifiy, asl nom saqlanmaydi — 3-bosqich qarori); kompaniya tarixida admin nomi yo'q, admin sahifasida bor |
| 12.9 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat UI: ro'yxatdan o'tish → admin rad etadi → kompaniya tuzatib qayta yuboradi → admin tarixni ko'rib tasdiqlaydi → menyuda ob'ekt; ikkinchi ob'ekt qo'shiladi va tasdiqlanadi; to'liq to'plam o'tadi | TESTED AND PASSED — `check_12_9.js` 33/33 (yangi ob'ekt → server xatosi → yuborildi → admin rad etdi → kompaniya tuzatdi, hujjat almashtirildi, eski fayl o'chdi → admin tarixni ko'rib tasdiqladi → menyuda; 360 px); ro'yxatdan o'tish UI'dan — `check_7a7` 13/13 va `check_8_7` (eskirgan ikki joyi tuzatildi); to'liq to'plam **1316 passed**. Tuzatish oqimi ikkinchi ob'ektda tekshirildi; ro'yxatdagi birinchi arizaning rad etilishi xuddi shu kod yo'lidan o'tadi, UI'da alohida tekshirilmadi |
| 12.10 | Throttle: `POST /api/sites/` va `PUT /api/sites/{id}/application/` — bitta hisoblagich (`site_application`, 20/soat, foydalanuvchiga); GET cheklanmaydi; 429 xabari "Birozdan keyin…" | 21-so'rov 429; yangi + qayta yuborish umumiy; o'qish bepul; boshqa kompaniyaga ta'sir qilmaydi | TESTED AND PASSED — 3 ta yangi test, mutatsiya 5/5, `test_site_application_api` + `test_auth` 74 ta o'tdi (commit qilinmagan) |

Bog'liqlik: 12.2 → 12.3 → 12.4, 12.5 → 12.6 → 12.7, 12.8 → 12.9 (`ConstructionSite.review`, ro'yxatdan o'tish
serializeri, admin tekshiruvi sahifasiga tayanadi).

Doiradan tashqarida: tasdiqlangan ob'ekt ma'lumotlarini (budjet, muddat, qavatlar) o'zgartirish, arizani o'chirish yoki
qaytarib olish, kompaniya ma'lumotlarini (litsenziya) yangilash, adminga bildirishnoma (email / SMS).

---

## Faza 13 — Tasdiqlangan ob'ektni tahrirlash

Nima uchun: ob'ekt tasdiqlangach uning budjeti, muddati va qavatlar sonini o'zgartirib bo'lmaydi. Ish davomida ular
o'zgaradi (qo'shimcha mablag', muddat uzaytirilishi, loyiha o'zgarishi), budjet nazorati (Faza 11) va prognoz (7B) esa
eski qiymatlar bilan ishlayveradi.

Qarorlar (foydalanuvchi tanlovi, 2026-12-08):
- **E1:** o'zgarish **darhol** kuchga kiradi, admin tasdig'i kerak emas; har saqlash tarixga yoziladi (eski → yangi
  qiymatlar, kim, qachon, **sabab** majburiy); admin tarixni ko'radi.
- **E2:** faqat ish maydonlari: nomi, budjet, tugash muddati, qavatlar soni, umumiy maydon; boshlanish sanasi — faqat
  hali birorta qavat boshlanmagan bo'lsa. Ruxsatnoma, kadastr, manzil, koordinata, turi — o'zgarmaydi (admin tekshirgan).
- **E3:** qavatlar soni ko'paytirilsa — yangi qavatlar "Reja" holatida qo'shiladi; kamaytirilsa — faqat olib
  tashlanadigan yuqori qavatlar hali boshlanmagan (reja, 0%) bo'lsa, aks holda xato. Ish tarixi yo'qolmaydi.

| ID | Vazifa | Qabul shartlari | Holat |
|---|---|---|---|
| 13.1 | Talablarni aniqlash | Qarorlar (E1–E3) yuqorida | TESTED AND PASSED |
| 13.2 | `SiteChange` modeli (ob'ekt, o'zgarishlar `{maydon: [eski, yangi]}`, sabab, kim — PROTECT, vaqt) + migratsiya; admin panelida faqat ko'rish | Bo'sh o'zgarish va sababsiz yozuv bazada ham rad etiladi; ob'ekt o'chsa tarix ham o'chadi | TESTED AND PASSED — `sites.SiteChange`, migratsiya `0006`; `EDITABLE_FIELDS`, `MIN_CHANGE_REASON = 5`; `test_site_change.py` 22 ta, mutatsiya 12/12 |
| 13.3 | `edit_site(company, site_id, data, user)` — qator qulfi; faqat o'z `approved` ob'ekti (begona 404, boshqa holat 409); faqat E2 maydonlari; model qoidalari (muddat > boshlanish, budjet > 0, qavatlar 1–200); hech narsa o'zgarmasa 400 | Bitta tranzaksiya: ob'ekt + qavatlar + tarix yoki hech narsa; parallel ikki tahrirda ikkinchisi birinchisining natijasini ko'radi | TESTED AND PASSED — `sites/editing.py` (`SiteEditSerializer`, `edit_site`), `SiteNotApproved`; hozircha nomi, budjet, tugash muddati, maydon (qavatlar va boshlanish sanasi — 13.4); ruxsat etilmagan maydon nomi bilan rad etiladi; `test_edit_site.py` 30 ta, mutatsiya 12/12 |
| 13.4 | Qavatlar soni (E3) va boshlanish sanasi qoidasi; BIM modeli bilan munosabatni tekshirish (model qavatlari soni mos kelmay qolsa — ogohlantirish, model o'chmaydi) | Ko'payganda yangi `plan` qavatlar; kamayishda boshlangan qavat bo'lsa xato va hech narsa o'zgarmaydi; qavat boshlangan bo'lsa boshlanish sanasi o'zgarmaydi | TESTED AND PASSED — `sites` `site_edited` signali yuboradi (bog'liqlik bir tomonlama qoladi), `Floor.follow_site_edit` qavat qatorlarini qulflab qo'shadi / o'chiradi yoki rad etadi (butun tahrir bekor bo'ladi); BIM javobida `floors_match`; `test_edit_site_floors.py` 17 ta, mutatsiya 11/11, qavat / BIM / tahrir regressiyasi 174 ta o'tdi |
| 13.5 | Ta'sirni tekshirish: budjet hisobi, jadval / prognoz, kechikish narxi va tavsiyalar yangi qiymatlardan hisoblanadi | Integratsiya testlari: budjet o'zgargach foiz va ogohlantirish, muddat o'zgargach prognoz va kechikish | TESTED AND PASSED — yangi kod kerak bo'lmadi (hisoblar har safar ob'ektning joriy qiymatlaridan); `test_edit_site_effects.py` 6 ta (budjet ↑ / ↓, yaqinroq muddat → kechikish va narx, boshlanish → reja, kamroq qavat → foiz, yangi nom); mutatsiya qilinmadi — sinaladigan yangi kod yo'q |
| 13.6 | API: `GET/PATCH /api/sites/{id}/details/` (joriy qiymatlar + nima o'zgartirsa bo'ladi), `GET /api/sites/{id}/changes/` (tarix); admin ariza javobida `changes` | 401 / 403 / 404 / 409; xatolar maydon ostida; javobda faqat E2 maydonlari | TESTED AND PASSED — `SiteDetailsView` (GET qiymatlar + o'zgarmaydigan ma'lumotlar, PATCH tahrir), `SiteChangesView`; admin ariza javobida `changes` (muallif bilan). Rejadan farq: tasdiqlanmagan o'z ob'ekti **403** (loyihadagi `HasApprovedSite` qoidasi), 409 emas; javobda "nima qulflangan" berilmaydi (`sites` `management`ni import qilmaydi) — rad etish sababi server xatosida maydon ostida; `test_edit_site_api.py` 23 ta, mutatsiya 8/8 |
| 13.7 | Frontend: ob'ekt menyusida "Ob'ekt ma'lumotlari" — forma (sabab bilan) va o'zgarishlar tarixi; admin sahifasida o'zgarishlar tarixi | Xatolar maydon ostida; saqlangach yangi qiymatlar va tarix; 360 px | TESTED AND PASSED — `pages/site-details.js` (menyuda "Ma'lumotlar", faqat o'zgargan maydonlar yuboriladi, saqlangach menyu ham yangilanadi), BIM sahifasida `.bim-mismatch` ogohlantirishi, admin sahifasida "Ob'ekt o'zgarishlari"; brauzerda 13.8 skripti bilan tekshirildi |
| 13.8 | Uchidan-uchigacha tekshiruv (faqat UI), to'liq to'plam, hujjatlar | Budjet o'zgartiriladi → "Budjet" sahifasida yangi foiz; qavat qo'shiladi → "Qavatlar"da yangi qavat; muddat → prognoz; admin tarixni ko'radi; to'liq to'plam o'tadi | TESTED AND PASSED — brauzer (`check_13_8`, faqat UI) 19/19: sababsiz / boshlangan qavat / boshlanish sanasi / hech narsa o'zgarmagan — xato joyida va baza o'zgarmaydi; budjet + 7 qavat + muddat → tarix, "Budjet" 8 000 $, "Qavatlar" 7 ta, BIM ogohlantirishi; yangi nom menyuda; admin 2 ta tahrirni muallifi bilan ko'radi; 360 px. Regressiya: `check_12_9` 33/33 (birinchi urinishda bitta navigatsiya timeout — kompyuter pytest bilan band edi, qayta ishga tushirishda o'tdi). To'liq to'plam **1415 passed** (55 daq.) |

Bog'liqlik: 13.2 → 13.3 → 13.4 → 13.5 → 13.6 → 13.7 → 13.8 (`Floor.create_plan`, `build_schedule`, `budget_of`,
`save_bim` qavatlar tekshiruvi, admin ariza sahifasiga tayanadi).

Doiradan tashqarida: ruxsatnoma / kadastr / manzilni o'zgartirish (qayta tekshiruv kerak bo'ladi), ob'ektni o'chirish yoki
yopish, o'zgarishni bekor qilish (undo), bildirishnomalar.

---

## Faza 14 — Brauzer testidan keyingi tuzatishlar

Nima uchun: foydalanuvchi brauzerda test qilib, xatolar ro'yxatini berdi (qavat 0% da qabul qilinadi, admin manzili,
ro'yxatdan o'tish formasi, davomat sanasi, kichik UI xatolari).

Qarorlar (foydalanuvchi tanlovi, 2026-12-09):
- **Q1:** foiz 0–100 yoziladi; qavat faqat foiz 100 bo'lganda qabul qilinadi (server 400, tugma ungacha o'chiq).
- **Q2:** boshlash va qabul orasida minimal muddat **yo'q**; prognozda qavat kamida 1 kun deb olinadi (bu D16 da bor edi).
- **Q3:** qabul qilishda dalolatnoma / foto — keyinga qoldirildi (alohida faza).

| ID | Vazifa | Qabul shartlari | Holat |
|---|---|---|---|
| 14.1 | Qabul qilish faqat 100% da: `Floor.accept` qator qulfi ostida foizni tekshiradi (400 `{"progress": [...]}`), `set_progress` 0–100, `actions()` "accept"ni faqat 100% da beradi; frontendda tugma o'chiq + izoh | 0 / 1 / 99% da rad, baza o'zgarmaydi; 100% da qabul; API 400 | TESTED AND PASSED — `ACCEPT_NEEDS_FULL_PROGRESS`; testlar: 6 fayl 100% ga moslandi, yangi rad etish testlari; 162 ta o'tdi, mutatsiya 7/7, brauzer (`check_14_1`) 10/10 |
| 14.2 | Prognozda 1 kundan qisqa qavat — 1 kun | Bir zumda qabul katta xulosa bermaydi | TESTED AND PASSED — yangi kod kerak bo'lmadi: `days_per_floor` allaqachon kamida 1 kun (D16, `test_schedule_moves_with_every_action`); asl sabab 0% da qabul edi — 14.1 yopdi; minimal muddat Q2 bo'yicha qo'yilmadi |
| 14.3 | Admin manzili `DJANGO_ADMIN_URL` orqali (standart `admin/`); `.env.example`; DEBUG — kod allaqachon `DJANGO_DEBUG` dan o'qiydi (standart False), deploy eslatmasi | Boshqa qiymatda `/admin/` 404, yangi manzil ishlaydi | TESTED AND PASSED — `settings.admin_url()` (bo'sh yoki `/api/` ostidagi qiymat — ImproperlyConfigured), `ADMIN_URL`, `config/urls.py`; admin testlari manzilni sozlamadan oladi; `test_admin_url.py` 12 ta (alohida jarayonda `DJANGO_ADMIN_URL=boshqaruv-sinov` → `/admin/` 404, yangi manzil 302 login); admin testlari boshqa manzil bilan ham o'tdi (28 ta); mutatsiya 5/5. DEBUG — kod o'zgarmadi: lokal `.env` da `True` (dev), production `.env` da `DJANGO_DEBUG=False` bo'lishi shart |
| 14.4 | Davomat sanasi ob'ekt boshlanishidan oldin emas (server + `min`) | Oldingi kun 400; boshlanish kuni o'tadi | TESTED AND PASSED — `save_day` va `Attendance.clean()` (`before_start`), varaq javobida `site.start_date`; frontendda `min`, "◀" boshlanish kunida o'chiq, oraliqdan tashqari kun yozilsa maydon qaytadi; GET (ko'rish) cheklanmadi. 4 ta yangi test; 8 ta eski test o'tgan kunlarga davomat yozardi (ob'ekt bugun boshlanadi) — ularda ob'ekt avvalroq boshlangan qilindi (tekshiruv mazmuni o'zgarmadi); 13 fayl regressiyasi + qayta ishga tushirish 216 passed; mutatsiya 4/4; brauzer (`check_14_4`) 4/4. **Cheklov:** boshlanish sanasi keyinroqqa surilsa (Faza 13, ish boshlanmagan bo'lsa), undan oldingi eski davomat qoladi |
| 14.5 | Ishchi F.I.Sh.da `<` `>` taqiqlanadi (server) | `<img…>` 400; oddiy ism o'tadi | TESTED AND PASSED — `Worker.clean()` (qo'shish va tahrirlash, API 400 `full_name`); migratsiya kerak emas (DB CHECK qo'shilmadi — admin paneli ham `clean()` dan o'tadi); sahifalar baribir escape qiladi; 10 ta yangi test (apostrof, tire, kirill ismlar o'tadi), worker testlari 90 passed, mutatsiya 3/3 |
| 14.6 | Ro'yxatdan o'tish: 2-qadamda sana tekshiruvi, 3-qadamda parol ≥ 8, server xatolari qadam ko'rsatkichida belgilanadi | Brauzerda uch holat | TESTED AND PASSED — `site-form.js` `watchSiteDates` (ro'yxatdan o'tish va yangi ob'ekt / tuzatish formalarida); parolga `setCustomValidity` (brauzer `minlength`ni skript / avto-to'ldirishda tekshirmaydi); `markSteps` — xatoli qadamlar `has-error` + qizil nuqta; brauzer (`check_14_8`) |
| 14.7 | UI: `#/my/sites/<id>` 404 → "Ob'ekt topilmadi."; ishchilar sahifasida eski xabar tozalanadi; qavat panelida eski xato tozalanadi; native validatsiya xabarlari o'zbekcha (umumiy helper) | Brauzerda har biri | TESTED AND PASSED — `api.js`: 404 da server (DRF inglizcha) matni ko'rsatilmaydi; `site-application.js` 404 → "Ob'ekt topilmadi." (qayta urinishsiz); `workers.js` `onStart` → eski xabar o'chadi; `site.js` har tugmada paneldagi eski xatolar o'chadi; `validation.js` (`invalid` hodisasi, sahifaning o'z xabarlariga tegmaydi); brauzer (`check_14_8`) |
| 14.8 | Uchidan-uchigacha tekshiruv, "buzmaslik kerak" regressiyasi, to'liq to'plam, hujjatlar | Hammasi o'tadi | TESTED AND PASSED — brauzer: `check_14_8` 18/18, `check_14_1` 10/10, `check_14_4` 4/4; regressiya `check_13_8` 19/19, `check_12_9` 33/33 (bitta qadam yangilandi: muddat xatosini endi brauzer to'xtatadi); to'liq to'plam **1446 passed**. `check_7a7` (Faza 7A) qavatni 0% da qabul qiladi — 14.1 dan keyin eskirgan, ishga tushirilmadi |
| 14.9 | Testlarni tezlashtirish (foydalanuvchi so'rovi): testlarda tez parol hasheri (`MD5PasswordHasher`, faqat `tests/conftest.py`), parol saqlanishini tekshiruvchi test `real_password_hasher` belgisi bilan haqiqiy PBKDF2 da | Barcha testlar o'tadi; production sozlamasi o'zgarmaydi | TESTED AND PASSED — to'liq to'plam 52 daq 51 s → **3 daq 11 s** (1446 passed); 4 fayl namunasi 419 s → ~50 s |


---

## Faza 15 — Dizaynni yangilash (faqat ko'rinish)

Nima uchun: interfeys prototipdek ko'rinadi (bir xil oq kartalar, mayda kulrang matn, ikonkasiz menyu, ajralmaydigan
asosiy raqamlar). Namuna: Linear, Vercel dashboard, Procore — toza, bezaksiz, lekin "boy".

Shartlar: API, mantiq, ID / `name` atributlari va validatsiya o'zgarmaydi; matnlar o'zbekcha; shrift va ikonkalar loyiha
ichida (CDN yo'q); mavjud brauzer skriptlari — regressiya.

Qarorlar (foydalanuvchi tanlovi, 2026-12-09):
- **V1:** telefonda (< 768px) menyu — chapdan chiqadigan panel (☰).
- **V2:** tungi rejim — avtomatik (`prefers-color-scheme`).
- **V3:** yon menyudagi ob'ekt blokida holat va foiz faqat ochiq ob'ekt uchun (sahifa ma'lumotidan); API o'zgarmaydi.

| ID | Vazifa | Holat |
|---|---|---|
| 15.1 | Dizayn tizimi: ranglar (zumrad #0F766E, amber #F59E0B, slate; tungi mavzu), Inter (woff2, loyiha ichida, OFL), oraliqlar 4/8, radius 12, soya; tugma, karta, pill, input, jadval, xabar, fokus, animatsiya 150–200ms | TESTED AND PASSED — `css/app.css` qayta yozildi (eski klasslar saqlandi); Inter v4.1 `frontend/fonts/` da, brauzerda `document.fonts` → Inter:loaded |
| 15.2 | Ikonkalar (Lucide, inline SVG, ISC) va logo SVG | TESTED AND PASSED — `js/icons.js` (Lucide shakllari + o'z logo; litsenziya `frontend/licenses/LUCIDE.txt`) |
| 15.3 | Qobiq: yon menyu (ikonka, faol chiziq, ob'ekt bloki, pastda kompaniya + Chiqish), yuqori panel (avatar), telefonda chiqadigan panel | TESTED AND PASSED — ochiq ob'ekt kartasi (holat + %), avatar harflari CSS'dan (panel matni o'zgarmadi); ☰ panel fon / Esc / sahifa o'zgarganda yopiladi |
| 15.4 | Umumiy komponentlar: toast, skeleton, bo'sh holat, holat pill'i, ko'rsatkich kartasi, fayl zonasi, SVG diagrammalar | TESTED AND PASSED — `js/ui.js`; toast = `.view > .notice-success[role=status]` CSS bilan (element DOM'da qoladi); fayl zonasi haqiqiy `input[type=file]` ni o'raydi |
| 15.5 | Kirish va ro'yxatdan o'tish: ikkiga bo'lingan ekran, raqamli qadamlar | TESTED AND PASSED |
| 15.6 | Ob'ekt bosh sahifasi: 4 ko'rsatkich, aylana progress, "Bugun" bloki, bino ko'rinishidagi qavatlar | TESTED AND PASSED — "Sarflangan budjet" mavjud `GET …/budget/` dan (xato bo'lsa "—", sahifa to'xtamaydi) |
| 15.7 | Budjet: turlar bo'yicha bar, oylar bo'yicha ustunlar (SVG) | TESTED AND PASSED |
| 15.8 | Davomat, ish haqi, ishchilar, materiallar | TESTED AND PASSED — avatarlar; kunlik davomatda 4 rang; haftalikda faqat "keldi" yashil + ortiqcha sariq (kelmadi / kasal / ta'til haftalik API'da yo'q); "necha kunga yetadi" chizig'i; bo'sh holatda "Birinchi … qo'shing" |
| 15.9 | Qolgan sahifalar: arizalar, ma'lumotlar, BIM, admin | TESTED AND PASSED — mehmon sahifasi: hero + imkoniyatlar kartalari (raqamlar "namuna" deb belgilangan) |
| 15.10 | Telefon ko'rinishi, barcha brauzer regressiyalari, hujjatlar | TESTED AND PASSED — quyida |

**15.10 testlari (2026-12-09):**
- Backend: to'liq to'plam — 1446 passed (backend kodi o'zgarmagan).
- Brauzer, dizayn tegadigan hamma narsa o'tdi: 7D.4 (36), 7D.5 (14), 7E.5 (27), 7E.6 (9), 7B.4 (12), 10.9 (12), 11.10 (17), 12.9 (33), 13.8 (19), 14.8 (18), 9.8 ning 3D qismi (11), yangi `check_15_bim` (6: drop-zona orqali IFC yuklash, fayl nomi / hajmi, toast, IFC bo'lmagan fayl rad), F2 (XSS, CSP).
- Telefon: 320 / 360 / 390 px da mehmon, kirish va ro'yxatdan o'tish sahifalarida gorizontal oshish 0 px; ob'ekt sahifalarida 390 px da 0 px. Shu jarayonda topilib tuzatildi: hero nuri, `.auth` va `.grid-2` ustunlari, BIM jadvalidagi holat belgilari rangi.
- Skriptlar yangilandi (faqat eskirgan kutilmalar): `check_12_9` (izoh endi `.dropzone` dan keyin), `check_14_8` (xato nuqtasi rangi #dc2626), `check_7b4` va `check_7e6` (qabuldan oldin foiz 100 — 14.1); fixture'lar `f7b4`, `f98` (100% da qabul), `f99e2e` (ob'ekt boshlanishi o'tgan oyga — 14.4).
- Ishlatib bo'lmadi yoki eskirgan, dizayn bilan bog'liq emas: `check_f4`, `check_f5` login qismi (haqiqiy `navroz_demo` hisobining paroli boshqa — haqiqiy foydalanuvchi ma'lumotiga tegilmadi), `check_f5` 429 matni (12.10 da o'zgargan), `check_nav` (6 ta bandni kutadi, menyuda 9 ta; 360 px da "menyu tepada" — V1 bo'yicha endi chiqadigan panel), `check_9_7`, `check_9_9`, `check_7c5` (Faza 10 da olib tashlangan `.tabs`).

---

## Faza 16 — Material buyurtmalari va yetkazib beruvchilar

Nima uchun: 7D da material kam qolganini ko'ramiz, lekin buyurtma berib, uning kelishini kuzatib bo'lmaydi
(7D da DEFERRED). Budjetda berilgan, lekin hali kelmagan buyurtmalar ko'rinmaydi.

Qarorlar (foydalanuvchi tasdig'i, 2026-12-09):
- **Q1:** yetkazib beruvchi kompaniyaga tegishli (barcha ob'ektlar uchun bitta ro'yxat).
- **Q2:** bitta buyurtma — bitta material.
- **Q3:** qisman yetkazish yo'q: buyurtma to'liq keladi yoki bekor qilinadi.
- **Q4:** yangi kutubxona yo'q.

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 16.1 | `Supplier` modeli (kompaniya, nomi, telefon, izoh, `is_active`), migratsiya `management/0013_supplier`, admin panelda faqat ko'rish | 3 ta qoida bazada (nom bo'sh emas; kompaniyada nom takrorlanmaydi — harf katta-kichikligiga qaramay; telefon formati); nomda `<` `>` yo'q, bo'shliqlar tozalanadi; boshqa kompaniyada shu nom bo'la oladi; akkaunt o'chirilsa o'chadi; o'chirilmaydi, arxivlanadi (`tests/test_suppliers.py`, 17 ta); regressiya: admin panel, materiallar, ishchilar — 67 passed | TESTED AND PASSED |
| 16.2 | `PurchaseOrder` modeli (material, yetkazib beruvchi, miqdor, narx, kutilgan sana, izoh, holat, `movement`, `cancelled_at`), migratsiya `management/0014_purchase_order`, admin panelda faqat ko'rish | `site` maydoni yo'q (ob'ekt = `material.site`, takror ma'lumot bo'lmasin); 4 ta qoida bazada (holat, miqdor > 0, narx ≥ 0, holat ↔ `movement`/`cancelled_at`); bitta kirim — bitta buyurtma; buyurtmasi bor yetkazib beruvchi va buyurtma kirimi alohida o'chmaydi (RESTRICT), material yoki akkaunt o'chirilsa hammasi birga o'chadi (`tests/test_purchase_orders.py`, 13 ta); regressiya: materiallar, budjet, yetkazib beruvchilar — 227 passed | TESTED AND PASSED |
| 16.3 | Ish qoidalari: `add_supplier`, `edit_supplier`, `set_supplier_active`; `place_order`, `receive_order`, `cancel_order` (`OrderStateError` → 409); `delete_movement` / `delete_material` buyurtmani hisobga oladi; `_save_material` umumiy `_save_named` ga ajratildi | Xatolar maydon ostida, buyurtmada hammasi bir yo'la; begona va arxivdagi yetkazib beruvchiga bir xil javob; begona material/buyurtma/yetkazib beruvchi — DoesNotExist (404); kutilgan sana bugundan oldin emas; "keldi" — buyurtma narxi bilan bitta kirim, sana kelajakda va buyurtma kunidan oldin emas; faqat ochiq buyurtma o'zgaradi; buyurtma kirimi va buyurtmasi bor material o'chmaydi; ikki parallel "keldi" — bitta kirim (qulf olib tashlanganda test yiqiladi) (`tests/test_order_rules.py`, 32 ta); regressiya: materiallar, budjet, buyurtmalar — 272 passed | TESTED AND PASSED |
| 16.4 | API: `GET/POST /api/suppliers/`, `PATCH /api/suppliers/{id}/`, `POST …/archive|restore/`; `GET /api/sites/{id}/orders/?status=`, `POST …/materials/{mid}/orders/`, `POST …/orders/{oid}/receive|cancel/`; material tarixida `from_order` | 201 / 400 (xatolar maydon ostida) / 401 / 403 (admin, tasdiqlanmagan ob'ekt) / 404 (begona yetkazib beruvchi, ob'ekt, material, buyurtma, noma'lum amal) / 409 (yopilgan buyurtma); raqib nomlari hech bir javobda yo'q; `overdue`, `total_usd`, `received_on` (`tests/test_orders_api.py`, 16 ta); regressiya: materiallar, ishchilar, budjet API — 125 passed | TESTED AND PASSED |
| 16.5 | Budjet: `ordered_usd`, `ordered_count`, `remaining_after_orders_usd` (sof `budget.py` ga `ordered` ro'yxati), ogohlantirish `over_with_orders`; tavsiyalar: `budget_orders_over`, `orders_overdue`, kam qolgan materialda "buyurtma kutilmoqda (sana)" | Ochiq buyurtma sarflanganga kirmaydi; kelgani oddiy kirim sifatida bir marta sanaladi; bekor qilingani hech qayerda yo'q; aniq budjetgacha — ogohlantirish yo'q (`tests/test_order_budget.py`, 9 ta); regressiya: budjet, tavsiyalar — 129 passed | TESTED AND PASSED |
| 16.6 | Frontend: "Buyurtmalar" bo'limi (`pages/orders.js` — filtrlar, kechikkan belgisi, "Keldi" sana bilan, "Bekor qilish", yetkazib beruvchilar: qo'shish / tahrirlash / arxiv); material sahifasida "Buyurtma berish" va ochiq buyurtmalar, buyurtma kirimi "Buyurtmadan" (o'chirish tugmasiz); budjetda "Kutilayotgan xarajat"; menyuda `truck` ikonkasi | Brauzer tekshiruvida topilib tuzatildi: 320 px da 4 ta filtr sig'masdi (10 px) → telefonda ikki qatorga; buyurtma formasi maydonlari ustma-ust edi (`ord-form-fields` grid qoidasiga qo'shildi); `test_frontend.py` 7 passed | TESTED AND PASSED |
| 16.7 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat interfeys orqali (`check_16.js`, 34 ta): kam qoldi → xato sana maydon ostida → buyurtma → "buyurtma kutilmoqda" → Buyurtmalar (kechikkan belgisi, jami 2 210 $) → budjetda kutilayotgan, sarflangan o'zgarmagan → "Keldi" → qoldiq 1 → 21 t, kirim "Buyurtmadan" → kechikkanini bekor qilish → yetkazib beruvchi: telefon xatosi, qo'shish, arxivlash → raqib nomi 4 ta sahifada yo'q, raqib ob'ekti "Ob'ekt topilmadi." → 320 / 360 / 390 px da siljish 0 → JS xatosi yo'q. Regressiya brauzerda: 7D.4, 7D.5, 11.10 (17) — FAIL yo'q. To'liq to'plam **1533 passed** | TESTED AND PASSED |

Ma'lum cheklovlar (16): xato "keldi" ni qaytarib bo'lmaydi (tuzatish — "ishlatildi" yozuvi); qisman yetkazish yo'q (Q3).

---

## Faza 17 — Haqiqiy IFC geometriyasi (3D)

Nima uchun: Faza 9 dagi 3D — sxematik qutilar (D21 cheklovi). Foydalanuvchi modelning haqiqiy shaklini (devor,
ustun, plita) qavat holati ranglari bilan ko'rishni so'radi (2026-12-10, "Haqiqiy IFC geometriyasi").

Qarorlar (foydalanuvchi tasdig'i, 2026-12-10):
- **Q1:** IFC brauzerda o'qiladi (`web-ifc`, WebAssembly) va `three.js` bilan chiziladi; kutubxonalar loyiha ichida (`frontend/vendor/`, CDN yo'q).
- **Q2:** 3D faqat tugma bosilganda yuklanadi (~10 MB); sxematik SVG zaxira sifatida sahifada qoladi.
- **Q3:** fayl mavjud `/api/sites/{id}/bim/file/` dan olinadi — yangi API yo'q.
- **Q4:** doiradan tashqarida: gzip, xossalar jadvali, o'lchash, kesim.

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 17.1 | Kutubxonalar loyiha ichiga: `three` 0.187.0 (r187) (`three.module.js`, `three.core.js`, `OrbitControls.js`), `web-ifc` 0.0.81 (`web-ifc-api.js`, `web-ifc.wasm`), litsenziyalar (MIT, MPL-2.0) | npm tarball'laridan, sha256 yozib olindi; `OrbitControls` dagi `'three'` importi `'./three.module.js'` ga (import map inline skript talab qiladi — CSP taqiqlaydi); `test_frontend.py`: fayllar joyida, import loyiha ichidan | TESTED AND PASSED |
| 17.2 | CSP: `script-src 'self' 'wasm-unsafe-eval'`; `.wasm` → `application/wasm` | `'unsafe-eval'` yo'q (oddiy `eval` taqiqlangan qoladi); wasm to'g'ri MIME bilan beriladi (`test_frontend.py`) | TESTED AND PASSED |
| 17.3 | Spike: geometriyali namuna `samples/geometriya_bino.ifc` (generator `generate_geometry_ifc.py`: 5 qavat × 22 element) | Brauzerda 110 element, 1320 uchburchak, CSP buzilishi yo'q. Topildi: avvalgi namunalarda geometriya yo'q; STEP'da inline yozuv va `'` belgisi xato beradi → generator tuzatildi | TESTED AND PASSED |
| 17.4 | Backend: modelda qavatning STEP id'si (`step_id`), migratsiya `0015_bim_storey_step_ids` (bor modellar faylidan to'ldiriladi) | O'quvchi id beradi; saqlanadi; ko'p binoli faylda tanlangan bino; migratsiya: to'ldiradi / fayl yo'q bo'lsa o'tkazib yuboradi / orqaga qaytadi (`tests/test_bim_step_ids.py`, 8 ta); BIM regressiya — 97 passed; dev bazadagi bitta model to'ldirildi | TESTED AND PASSED |
| 17.5 | Ko'ruvchi (`pages/site-bim-viewer.js`): tugma bilan yuklash, aylantirish / yaqinlashtirish, rang — qavat holati (4D), boshqa sahifaga o'tganda xotira bo'shatiladi, xato bo'lsa tushunarli xabar va sxema qoladi | Brauzer tekshiruvida topilib tuzatildi: kamera binoni noto'g'ri ko'rsatardi (chegara qutisi joylashuv matritsasidan oldin olingan → `scene.updateMatrixWorld`), shuning uchun element bosilmas edi | TESTED AND PASSED |
| 17.6 | Qavat filtri (hammasi / N-qavatgacha / faqat N), elementni bosish → turi, nomi, qavati, holati; "Ko'rinishni tiklash"; afsona; telefon | Topildi va tuzatildi: filtr `select`lari stilsiz edi; 3D panel sxemaning `iso-details` class'ini qayta ishlatgani uchun 9.8 brauzer testi buzildi → o'z class'i `bim-viewer-details` | TESTED AND PASSED |
| 17.7 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat interfeys orqali (`check_17.js`, 18 ta): kutubxonalar bosilgunga qadar yuklanmaydi → 110 element → bosilgan element tafsiloti → filtrlar 22 / 66 / 110 → sahifadan chiqqanda canvas qolmaydi → "Qavatlar" da 2-qavat to'xtatildi → 3D da u "To'xtatilgan" va qizil (skrinshot) → geometriyasiz model: xabar, sxema qoladi → raqib modeli: sahifa "Ob'ekt topilmadi.", fayl 404 → 360 px da siljish 0 → JS / CSP xatosi yo'q. Regressiya brauzerda: 9.8 (11), 15 BIM (6) — FAIL yo'q. To'liq to'plam **1551 passed** | TESTED AND PASSED |

Ma'lum cheklovlar (17): katta modelda har bir geometriya alohida mesh (birlashtirish yo'q) — minglab elementda sekinlashishi mumkin; kutubxonalar ~10 MB, gzip'siz (bir marta yuklanadi, keyin brauzer keshida); `step_id` siz eski model (fayli o'qilmagan) qayta yuklanishi kerak — sahifa buni aytadi; WebGL yo'q brauzerda faqat sxema.

---

## Faza 18 — Kompaniya jamoasi: bir nechta foydalanuvchi va rollar

Nima uchun: kompaniyada bitta login edi (`Company.user`, OneToOne) — prorab, hisobchi va direktor bitta parolni
bo'lishardi: kim nima qilgani noma'lum, prorab ish haqi va budjetni ko'radi, ishdan ketgan odamni yopib bo'lmaydi.

Qarorlar (foydalanuvchi tasdig'i, 2026-12-10):
- **Q1:** rollar — egasi (ro'yxatdan o'tgan foydalanuvchi, hammasi), prorab (faqat biriktirilgan ob'ektlar), hisobchi (barcha ob'ektlar, pul tomoni).
- **Q2:** ruxsatlar jadvali (`ARCHITECTURE.md`, "Kompaniya jamoasi va rollar"): prorab material narxini ko'radi va yozadi (kirim nakladnoy narxi bilan), lekin budjet, ish haqi, kechikish narxi, soat narxlari, yetkazib beruvchilar va "Ma'lumotlar" (budjet bor) unga yopiq; buyurtmada faqat "Keldi".
- **Q3:** egasi `CompanyMember` ga ko'chirilmadi — `Company.user` bo'lib qoladi (bitta egasi OneToOne bilan kafolatlangan, ma'lumot takrorlanmaydi, ko'chirish migratsiyasi kerak emas).
- **Q4:** vaqtinchalik parolni server yaratadi (12 belgi, bir marta ko'rsatiladi), birinchi kirishda almashtirish majburiy; email / SMS yo'q (tashqi servis kerak bo'lardi).

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 18.1 | `sites.CompanyMember` (foydalanuvchi, kompaniya, F.I.Sh., rol, prorab ob'ektlari, `must_change_password`), migratsiya `sites/0007_company_member`, admin panelda faqat ko'rish | Rol va F.I.Sh. bazada ham (CHECK); bitta foydalanuvchi — bitta kompaniya; kompaniya o'chsa a'zolik o'chadi, ob'ekt o'chsa faqat biriktirish; migratsiya oldinga / orqaga (`tests/test_company_member.py`, 11 ta) | TESTED AND PASSED |
| 18.2 | `company_of(user)` — `request.user.company` ning 27 joyi bitta yordamchiga | Xulq o'zgarmadi: mavjud testlar tegilmasdan — to'liq to'plam 1561 passed | TESTED AND PASSED |
| 18.3 | `sites/permissions.py`: `role_of`, `sites_of`, `CompanyRole` (har view `roles` ni metod bo'yicha e'lon qiladi; e'lon qilinmagani — faqat egasi), `HasApprovedSite` undan; ob'ekt qidiruvi `sites_of` orqali; `/me/` da `team_role` va faqat ochiladigan ob'ektlar | 52 ta API × 3 rol jadval bo'yicha (ruxsat — 403 emas, taqiq — 403 va rol xabari); har kompaniya API `CompanyRole` bilan (yangi API unutilsa test yiqiladi); biriktirilmagan va raqib ob'ekt — 404; arxivlangan — darhol 401 (`tests/test_team_permissions.py`, 9 ta); mutatsiya tekshiruvi: budjetni hammaga ochganda test yiqildi; `test_auth.py` dagi `/me/` kutilgan javobiga yangi maydon qo'shildi | TESTED AND PASSED |
| 18.4 | Jamoa API (faqat egasi): `GET/POST /api/team/`, `PATCH /api/team/{id}/`, `POST …/archive|restore|reset-password/`; qoidalar `sites/models.py` da (`add_member`, `edit_member`, `set_member_active`, `reset_member_password`), `User.end_sessions()` | Xatolar maydon ostida bir yo'la; login band (harf katta-kichikligiga qaramay); prorabga ≥ 1 tasdiqlangan o'z ob'ekti, hisobchiga ob'ekt yo'q; rol o'zgarsa ob'ektlar ham; arxiv — access va refresh darhol ishlamaydi, tarix qoladi; parolni tiklash — eski parol va sessiyalar yopiladi; raqib a'zosi — 404 (`tests/test_team_api.py`, 14 ta) | TESTED AND PASSED |
| 18.5 | Birinchi kirishda parolni almashtirish: `POST /api/auth/password/` (throttle 5/min); vaqtinchalik parol bilan boshqa har qanday kompaniya API — 403 `code: password_change_required`; `/me/` da `must_change_credentials` | Joriy parol noto'g'ri / takror mos emas / eskisiga teng / Django qoidalari — 400 maydon ostida; almashtirgach eski refresh'lar yopiladi, javobda yangi juftlik; egasi hech qachon bloklanmaydi; 6-urinish 429 (`tests/test_password_change.py`, 11 ta). `/me/` dagi maydon nomida "password" so'zi yo'q — mavjud xavfsizlik testi (`test_me_hides_sensitive_data`) zaiflashtirilmadi | TESTED AND PASSED |
| 18.6 | Frontend: `session.js` — `can()`, rollar, rolga qarab menyu va bosh sahifa, yuqori panelda "Parol"; `router.js` — sahifa rollari va majburiy parol sahifasi; `api.js` — `password_change_required` → forma, `code` forma xatosi emas; yangi `pages/team.js`, `pages/password.js`; tugmalar rolga qarab: `site.js`, `attendance.js`, `workers.js`, `materials.js`, `material.js`, `orders.js`, `site-bim.js`, `site-details.js` | Topildi va tuzatildi: prorabda "Qavatlar", material va buyurtmalar sahifalari umuman ochilmas edi (taqiqlangan `/overview/`, `/suppliers/` `Promise.all` ichida so'ralardi) → faqat ruxsat bo'lsa so'raladi; telefonda yuqori paneldagi "Parol" sig'masdi (3 px) → menyu pastiga; 320 px da jamoa qatorining 3 tugmasi (14 px) → ikki qatorga; parol kartasi ikki ustunga bo'linardi | TESTED AND PASSED |
| 18.7 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat interfeys orqali (`check_18.js`, 34 ta): egasi prorab (ob'ektsiz xato, band login xatosi) va hisobchi qo'shadi → vaqtinchalik parol bir marta → prorab birinchi kirishda faqat parol sahifasi (ob'ekt manzili ham shunga qaytadi) → parol almashadi → prorab menyusi va sahifalari jadval bo'yicha, B blok "Ob'ekt topilmadi.", API: budjet 403, B blok 404, raqib 404, jamoa 403 → "Keldi" ishlaydi → hisobchi: qavat tugmalari yo'q, davomat faqat ko'rish, budjet ochiladi → egasi prorabni arxivlaydi — prorabning ochiq tabi kirish sahifasiga chiqadi → 360 / 320 px siljish 0 → JS / CSP xatosi yo'q. Regressiya brauzerda (egasi uchun o'zgarmaganini ko'rsatadi): 16 (34), 17 (18), 9.8 (11), 15 BIM (6), 7E.6 (9), 10.9 (12), 10.8 (24), 11.10 (17), 12.9 (33), 13.8 (19) — FAIL yo'q; 10.8, 11.10, nav skriptlarida "Chiqish" va menyu selektori aniqlashtirildi (yuqori panelda endi "Parol" ham bor). To'liq to'plam **1596 passed** | TESTED AND PASSED |

Ma'lum cheklovlar (18): "kim kiritdi" jurnali yo'q (keyingi faza nomzodi); egasining akkaunti o'chirilsa (faqat admin qila oladi) xodimlarning `User` qatorlari qoladi — a'zolik o'chgani uchun ular hech narsa qila olmaydi; email / SMS taklifnoma yo'q — parolni egasi o'zi yetkazadi; throttle hisoblagichlari bitta jarayon xotirasida (oldingi kabi). Eskirgan brauzer skriptlari (Faza 18 dan oldin ham yiqilardi): `check_7c5` (Faza 15 da olib tashlangan `.tab` yorliqlari), `check_nav` (Faza 11 dan oldingi menyu ro'yxati va Faza 15 dan oldingi telefon tartibi).

---

## Faza 19 — BIM inspeksiya ko'ruvchisi (frontend)

Nima uchun: Faza 17 dagi 3D faqat ko'rsatardi (qavat filtri, element turi va nomi). Foydalanuvchi muhandislik
ko'ruvchisini so'radi (2026-12-10): model daraxti, element xossalari (IFC), yashirish / izolyatsiya, shaffoflik,
qavatlarni ajratish, kesim va o'lchash.

Qarorlar (foydalanuvchi tasdig'i, 2026-12-10, "davom et"):
- **Q1:** React, React Three Fiber va `@thatopen/*` qo'shilmadi — frontend yig'ish bosqichisiz oddiy JS (npm yo'q); hammasi mavjud `three` r187 va `web-ifc` 0.0.81 bilan. Yangi qaramlik yo'q.
- **Q2:** faqat frontend: backend o'zgarmadi, yangi API yo'q (fayl mavjud `/bim/file/` dan). Elementlar holati, inspeksiyalar va dalillar (backend) — keyingi faza (20), alohida reja bilan.
- **Q3:** namunadagi IFC ma'lumotlari (material, property set, o'lchamlar) generator orqali fayl oxiriga qo'shildi — oldingi `#id` lar (qavat `step_id` lari) o'zgarmadi.

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 19.0 | Namuna `samples/geometriya_bino.ifc` ga IFC ma'lumotlari (generator): m² / m³ birliklari, materiallar (beton, g'isht), `Pset_WallCommon` (`IsExternal` 4 tashqi devorda rost, ichkisida yolg'on; `LoadBearing`), `Pset_ColumnCommon`, `Pset_SlabCommon`, `Qto_*BaseQuantities` (IFC4 nomlari bilan); to'sinlarda ataylab property set va o'lcham yo'q | Avvalgi 1364 yozuv bayt-baytigacha o'zgarmadi (diff); brauzerdagi spike: web-ifc GlobalId, to'plamlar, o'lchamlar va materiallarni o'qiydi; BIM testlari 80 passed | TESTED AND PASSED |
| 19.1 | Ko'ruvchini modullarga bo'lish: `js/bim/engine.js` (kutubxonalar, sahna, kamera, tanlash, ko'rinish holati — bitta joyda), `pages/site-bim-viewer.js` faqat karta va boshqaruv | Faza 17 tekshiruvi (`check_17.js`, 18 ta) o'zgarishsiz o'tdi | TESTED AND PASSED |
| 19.2 | Model daraxti (`js/bim/tree.js`): bino → IFC qavatlari → element turlari → elementlar (nomi IFC dan, guruh ochilganda o'qiladi); daraxt ↔ 3D tanlash; qavat / tur uchun ko'rsatish belgisi va "Faqat shu" | Daraxt faqat chizilgan elementlardan quriladi (3D bilan farq qilmaydi); 1-qavat: devor 5, plita 1, to'sin 4, ustun 12; daraxtdan tanlash 3D da belgilaydi va aksincha (qavat va tur ochiladi, qator belgilanadi) | TESTED AND PASSED |
| 19.3 | Inspektor (`js/bim/inspector.js`, `js/bim/ifc-data.js`): IFC turi, nomi, GlobalId, IFC qavati, ARIN qavati va holati, tavsif / obyekt turi / teg, IFC o'lchamlari (fayldagi birlik bilan), hisoblangan o'lcham (alohida bo'lim), material, property set'lar (element va uning turi) | Faylda yo'q qiymat — "Mavjud emas" (to'sin: o'lchamlar va xossalar); hisoblangan o'lcham "IFC qiymati emas" deb belgilangan; birlik faylda e'lon qilinmagan bo'lsa qo'yilmaydi. Topildi va tuzatildi: web-ifc 0.0.81 da `getPropertySets(..., includeTypeProperties = true)` elementning o'z to'plamlarini qaytarmaydi → element va tur to'plamlari alohida o'qiladi | TESTED AND PASSED |
| 19.4 | Ko'rinish: elementni yashirish, "Faqat shu" (element / qavat / tur), "Hammasini ko'rsatish"; tashqi elementlar (IFC `IsExternal`) oddiy / shaffof / yashirin | Yashirish → 109, qavat belgisi → 88, 2-qavat ustunlari → 12 (bosilganlar faqat ular), tashqi yashirin → 90 (20 ta), shaffof devor orqali ichkaridagi element tanlanadi; `IsExternal` yo'q faylda ochiq xabar | TESTED AND PASSED |
| 19.5 | Ajratish (`js/bim/tools.js`): slayder, "Qavatlar" yoki "Qavat va turlar"; har mesh o'zining IFC joylashuvidan siljiydi | 100% da balandlik 16 → 35.2 m, turlar bilan 70.72 m; 0 da aniq 16.000 m (asl joy) | TESTED AND PASSED |
| 19.6 | Kesim: gorizontal, vertikal X / Y, holat slayderi; kesilgan qismdagi element bosilmaydi | 30% → 4.80 m; X 50% → 12.00 m; kesimda bosilgan element 1–2-qavatdan | TESTED AND PASSED |
| 19.7 | O'lchash: ikki nuqta → chiziq va yorliq sahnada; "geometriyadan hisoblangan, IFC qiymati emas"; o'lchash rejimida bosish tanlamaydi; tozalash | Masofa va yorliq chiqadi, tanlov o'zgarmaydi, tozalangach yorliq qolmaydi | TESTED AND PASSED |
| 19.8 | Joylashuv, tekshiruv, hujjatlar: kamera tugmalari (boshlang'ich, ekranga sig'dirish, to'liq ekran), "Ko'rinishni tiklash" hammasini qaytaradi; ≥1400 px — daraxt / 3D / inspektor bir qatorda, undan torda 3D tepada, telefonda ustma-ust | Faqat interfeys orqali (`check_19.js`, 40 ta): yuqoridagilarning hammasi + "Ko'rinishni tiklash" (110, ajratish 0, kesim yo'q, o'lchash o'chiq, tanlov yo'q, holat satri tiklangan) + 1600 / 1280 px joylashuv + 360 / 320 px siljish 0 + sahifadan chiqqanda canvas qolmaydi + JS / CSP xatosi yo'q. Regressiya brauzerda: 17 (18), 15 BIM (6), 18 (34) — FAIL yo'q; 9.8 — 10 ta OK, keyin Faza 15 dan beri eskirgan `.tabs` selektorida to'xtaydi (oldin ham shunday). To'liq to'plam **1596 passed** (backend o'zgarmadi) | TESTED AND PASSED |

Ma'lum cheklovlar (19): katta modelda har geometriya alohida mesh — minglab elementda sekinlashishi mumkin (Fragments kabi birlashtirish — kerak bo'lsa alohida qaror, yangi qaramlik); hisoblangan o'lcham — o'qlarga parallel quti (qiya element uchun kattaroq chiqadi); tashqi element faqat `IsExternal` bo'yicha (bu belgisiz faylda aniqlanmaydi, sahifa shuni aytadi); qavatga emas, binoga yoki uchastkaga biriktirilgan elementlar (masalan tom) chizilmaydi va daraxtda yo'q (Faza 17 dagi kabi); kesimda kesilgan yuza yopilmaydi (ichi ko'rinadi); telefonda asboblar paneli uzun — 3D undan pastda; elementlar holati (Not started / In progress …), inspeksiya va dalillar — Faza 20.

---

## Faza 20 — BIM elementlari: holat, tekshiruv va dalillar

Nima uchun: Faza 19 ko'ruvchisi faqat ko'rsatardi. Prorab har bir element (ustun, devor, plita) ustidagi ishni
belgilashi, rasm biriktirishi, egasi esa tekshirib qabul qilishi yoki rad etishi kerak — har qadam kim / qachon bilan.

Qarorlar (foydalanuvchi tasdig'i, 2026-12-10, "davom et"):
- **Q1:** element bazada **GlobalId** bilan; yangi model yuklansa holat va tarix saqlanadi; yangi faylda yo'q element o'chirilmaydi — `in_model = False`.
- **Q2:** elementlarni serverdagi mavjud IFC o'quvchi yozadi (yangi kutubxona yo'q).
- **Q3:** holatlar: Boshlanmagan → Jarayonda → Tekshiruvda → Tugagan / Rad etilgan; prorab va egasi ishni olib boradi, **Tugagan / Rad etilgan va qayta ochish — faqat egasi**, rad etish va qayta ochish sababsiz bo'lmaydi; hisobchi faqat ko'radi; avtomatik qaror yo'q.
- **Q4:** qavat foiziga ta'sir qilmaydi (u qo'lda qoladi).
- **Q5:** dalil — JPG / PNG / PDF, 10 MB, 5 tagacha, `validate_document`; faqat API orqali beriladi; o'chirish yo'q.
- **Q6:** guruh bo'yicha belgilash bor (daraxtdagi qavat · tur).
- **Q7:** model versiyalari va solishtirish — Faza 21.

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 20.1 | IFC o'quvchi har qavat elementlarini GlobalId, tur va nom bilan beradi (yig'ma elementning qismlari ham, masalan zina → marshlar; GlobalId'siz element o'tkazib yuboriladi); `BimElement` (migratsiya `0016`), `sync_elements` — `save_bim` tranzaksiyasi ichida; `0017` — oldin yuklangan modellar elementlari fayldan | O'quvchi faqat elementlar boshlanish o'rnini eslaydi (katta fayl ikki marta saqlanmaydi); qavat sanoqlari o'zgarmadi; namunada 110 qator, har qavatda 22; qayta yuklash: holat va tarix saqlanadi, nom fayldan yangilanadi, yo'qolgan element belgilanadi va qaytsa tiklanadi; rad etilgan yuklash qatorlarga tegmaydi; migratsiya to'ldiradi / takrorlanmaydi / fayl yo'q bo'lsa o'tkazadi / orqaga qaytadi; dev bazadagi bitta modelga 193 element yozildi | TESTED AND PASSED |
| 20.2 | `BimInspection` (oldingi va yangi holat, izoh, muallif — `PROTECT`, vaqt), `BimEvidence` (fayl, asl nom, hajm); `record_inspection` (bitta yoki guruh, hammasi yoki hech narsa), `allowed_targets`, `TRANSITIONS` | Qadam tashlab o'tish 409; faqat egasi qaror qiladi; sababsiz rad / qayta ochish 400 (bazada ham CHECK); izohsiz va faylsiz "izoh" yozuvi 400; guruhda allaqachon shu holatdagi element — butun so'rov rad; boshqa ob'ekt elementi alohida; noto'g'ri / soxta / 6 ta fayl — 400, diskka hech narsa yozilmaydi; saqlash yiqilsa yozilgan fayl o'chiriladi; muallifni o'chirib bo'lmaydi (`tests/test_bim_elements.py`, 30 ta, migratsiya orqaga-oldinga bilan) | TESTED AND PASSED |
| 20.3 | API: `GET /bim/elements/` (ro'yxat + holatlar soni), `GET /bim/elements/{GlobalId}/` (tarix, mualliflar, chaqiruvchining amallari), `POST /bim/inspections/` (JSON yoki multipart: `global_ids`, `status`, `note`, `files`), `GET /bim/evidence/{id}/` (fayl: `attachment`, `nosniff`, `no-store`); admin panelda faqat ko'rish | Rollar jadvaliga 4 ta yo'l qo'shildi (o'qish — hammaga, o'zgartirish — egasi va prorab); javobda fayl yo'li yo'q; boshqa ob'ekt / raqib dalili 404; biriktirilmagan prorab 404 (`tests/test_bim_elements_api.py`, 11 ta; `test_team_permissions.py`) | TESTED AND PASSED |
| 20.4 | 3D: "Rang: qavat holati / element holati" (afsona almashadi), har chizilgan element GlobalId bilan server qatoriga bog'lanadi; daraxtda holat nuqtasi; tur guruhida "Holat" | Ranglar va nuqtalar server holatiga mos; "Ko'rinishni tiklash" qavat rangiga qaytaradi | TESTED AND PASSED |
| 20.5 | Inspektorda "Holat va tekshiruvlar" (`js/bim/status.js`): holat, tugmalar faqat server bergan `actions` bo'yicha (qoidalar frontendda takrorlanmaydi), izoh, dalil (bitta elementga), tarix (yangisi tepada, muallif va rol), dalilni yuklab olish; guruh paneli (holatlar soni, bir xil holatda bo'lsa amal) | Topildi va tuzatildi: tor daraxtda tur nomlari harflarga bo'linardi → tugmalar keyingi qatorga; tugagan elementni qayta ochish "Ishni boshlash" deb yozilardi → "Qayta ochish"; inspektor sarlavhasidagi qavat holati element holati bilan adashardi → "1-qavat: …" | TESTED AND PASSED |
| 20.6 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | Faqat interfeys orqali, uch alohida sessiya (`check_20.js`, 26 ta): prorab — faqat "Ishni boshlash", bo'sh izoh xatosi, Jarayonda, izoh + foto bilan Tekshiruvga, guruh (2-qavat ustunlari, 12 ta) → hisobchi — faqat tarix, dalil yuklab olindi (baytlar bir xil) → egasi — sababsiz rad etish xatosi, rad etish → prorab qayta → egasi qabul qiladi, tarixda 6 yozuv, "Qayta ochish" → rang rejimi va afsona → tiklash → 360 px siljish 0 → JS / CSP xatosi yo'q. Regressiya: 19 (40), 17 (18), 18 (34), 16 (34), 15 BIM (6) — FAIL yo'q (`check_19` ikki joyda yangilandi: daraxtdagi yangi "Holat" tugmasi va inspektor endi tarmoqdan holat ham olgani uchun kutish sharti). To'liq to'plam **1637 passed** | TESTED AND PASSED |

Ma'lum cheklovlar (20): ~~model versiyalari saqlanmaydi~~ — Faza 21 da hal qilindi; element holati qavat foiziga ta'sir qilmaydi (ataylab); dalil fayllari ob'ekt yoki kompaniya o'chirilganda diskdan o'chmaydi (boshqa hujjatlar kabi); guruh amali faqat bir xil holatdagi elementlarga; chizilmaydigan elementlar (qavatga emas, binoga biriktirilgan) ro'yxatda bor, lekin 3D da yo'q; muallifni (foydalanuvchini) o'chirib bo'lmaydi — arxivlanadi.

---

## Faza 21 — BIM model versiyalari va solishtirish

Nima uchun: yangi IFC fayl eskisini o'chirib yuborardi — arxitektor nimani o'zgartirgani, qabul qilingan ish yangi
loyihada siljiganmi, bilib bo'lmasdi.

Qarorlar (foydalanuvchi tasdig'i, 2026-12-10, "davom et"):
- **Q1:** `BimVersion` jadvali; elementlar nusxasi bitta `JSONField` da (`GlobalId → [tur, nom, qavat, barmoq izi]`). Joriy model — doim eng katta raqamli versiya. *Amalga oshirishda:* fayl maydoni `BimModel` da ham qoldi (joriy versiya bilan bir xil yo'l, diskda bitta nusxa) — mavjud sahifalar va migratsiyalarni qayta yozmaslik uchun.
- **Q2:** eski fayllar diskda saqlanadi, avtomatik o'chirish yo'q.
- **Q3:** "o'zgardi" = barmoq izi (geometriya, joylashuv, atributlar), tur, qavat, nom; xossalar (Pset) hozircha yo'q.
- **Q4:** 3D: joriy model ustida "Rang: o'zgarishlar" + ro'yxat; eski versiyani faqat ko'rish uchun ochish; ikki modelni ustma-ust qo'yish yo'q.
- **Q5:** tiklash = eski fayl yangi versiya bo'lib qayta yuklanadi (tarix faqat oldinga yuradi).
- **Q6:** ko'rish va solishtirish — hamma rol; yuklash va tiklash — faqat egasi.

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 21.1 | `ifc.py`: har element uchun barmoq izi (Merkle xesh: o'z atributlari + havola qilingan hamma narsa, `#n` raqamlarsiz; GlobalId, OwnerHistory, nom kirmaydi; sonlar 6 xonagacha yaxlitlanadi; aylanib o'tish o'z steki bilan) | Raqamlari +5000 ga surilib, tartibi teskari qilingan fayl — izlar bir xil; 10 sm siljigan ustun / qalinroq devor — faqat o'sha element izi o'zgaradi; nom o'zgarishi izga ta'sir qilmaydi; yaxlitlash shovqini va OwnerHistory sanasi e'tiborsiz; halqa yoki yo'q havola osilib qolmaydi; 5000 qavatli zanjir rekursiya chegarasiga urilmaydi; dev bazadagi haqiqiy model (156 KB, 193 element) 0,04 s, hamma izlar har xil | TESTED AND PASSED |
| 21.2 | `BimVersion` (migratsiya `0018`), `save_bim` har qabul qilingan yuklashni keyingi versiya qiladi (eski fayl o'chirilmaydi), `restore_bim_version`; `0019` — oldin yuklangan modeldan 1-versiya (o'sha fayl) | Rad etilgan yoki yarim yo'lda yiqilgan yuklash versiya yaratmaydi va diskda fayl qoldirmaydi; 501 belgili izoh rad; tiklash — nusxa fayl bilan yangi versiya, joriysini tiklab bo'lmaydi, fayli yo'q versiya — tushunarli xato; bazada raqam noyob va `restored_from < number`; yuklovchini alohida o'chirib bo'lmaydi (`RESTRICT`), kompaniya butunlay o'chirilsa versiyalar ham ketadi; migratsiya fayldan izlar bilan to'ldiradi, fayl yo'q bo'lsa qatorlardan (izsiz), takrorlanmaydi, orqaga qaytadi; dev bazada 4-ob'ekt modeli 1-versiyaga aylandi (193 element) | TESTED AND PASSED |
| 21.3 | `compare_versions(old, new)` — qo'shilgan / olib tashlangan / o'zgargan (shakl, tur, qavat, nom), har birida hozirgi holat; Tekshiruvda yoki Tugagan element shakli / turi / qavati o'zgarsa yoki olib tashlansa — `attention` | Holatlar o'zgarmaydi; faqat nomi o'zgargan qabul qilingan element `attention` olmaydi; o'zi bilan — bo'sh; teskari tartibda — qo'shilgan va olib tashlangan almashadi; izsiz versiyada shakl solishtirilmaydi (`tests/test_bim_versions.py`, 27 ta) | TESTED AND PASSED |
| 21.4 | API: `GET /bim/versions/`, `GET /bim/versions/{n}/file/`, `GET /bim/compare/?from=&to=`, `POST /bim/versions/{n}/restore/`; `PUT /bim/` `note` va muallifni yozadi, model javobida `version` | Rollar jadvaliga 4 yo'l (o'qish — hamma, tiklash — egasi); noto'g'ri raqam 400, yo'q versiya 404, joriysini tiklash 409; javobda fayl yo'li yo'q; raqib kompaniya 404 (`tests/test_bim_versions_api.py`, 6 ta) | TESTED AND PASSED |
| 21.5 | Frontend: yuklash formasida "Nima o'zgardi" izohi (tasdiqlash oynasi olib tashlandi — eski versiya saqlanadi), model kartasida versiya raqami, "Versiyalar" kartasi (`site-bim-versions.js`: ro'yxat, yuklab olish, 3D da ko'rish, egasi uchun tiklash, ikki versiyani solishtirish ro'yxati), 3D da "Rang: o'zgarishlar" + versiya tanlovi + o'zgarishlar ro'yxati (bosilsa element tanlanadi), eski versiya "faqat ko'rish" rejimida (`bim/compare.js` — umumiy yordamchilar) | Eski versiyada holat bo'limi, guruh "Holat" tugmasi va rang tanlovi yo'q; telefon kengligida solishtirish formasi va ro'yxat sig'adi | TESTED AND PASSED |
| 21.6 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | `check_21.js` (33 ta): egasi izoh bilan 2-versiyani yuklaydi → ro'yxat → kartada solishtirish (1 / 2 / 1, 2 ta e'tibor) → 3D rang va ro'yxat, ro'yxatdan element tanlash → 1-versiya faqat ko'rish rejimida → qaytish → 1-versiya faylini yuklab olish (baytlar bir xil) → tiklash (3-versiya) → prorab: tiklash va yuklash yo'q → 360 px siljish 0 → JS / CSP xatosi yo'q. Regressiya: 19 (40), 20 (26), 17 (18), 15 BIM (6). **Topildi va tuzatildi:** birinchi variantda `uploaded_by = PROTECT` kompaniya egasini (va butun kompaniyani) o'chirishni butunlay to'sardi — `check_15_bim` sinov ma'lumotlarini tozalay olmadi; `RESTRICT` ga o'tkazildi (commit qilinmagan `0018` qayta yaratildi, qolib ketgan sinov ma'lumotlari tozalandi). To'liq to'plam **1670 passed** | TESTED AND PASSED |

Ma'lum cheklovlar (21): har versiya — to'liq fayl, disk o'sadi, eski versiya fayllari hech qachon o'chirilmaydi; xossa (Pset) o'zgarishlari solishtirilmaydi; ba'zi dasturlar qayta eksportda ko'rinmaydigan tafsilotni o'zgartirsa, element "o'zgargan" chiqishi mumkin — shuning uchun faqat belgi, avtomatik qaror yo'q; olib tashlangan elementlar joriy 3D da yo'q (ro'yxatda, eski versiyani ochib ko'rish mumkin); versiyalar ro'yxati har versiyaning elementlar nusxasini o'qiydi (juda ko'p versiya va katta modelda sekinlashishi mumkin); ikki versiyani bir sahnada ustma-ust ko'rsatish yo'q. **Faza 20 dan meros:** `BimInspection.author = PROTECT` ham kompaniya egasini o'chirishni to'sadi — xuddi shunday `RESTRICT` ga o'tkazishni alohida vazifa sifatida taklif qilaman. — Faza 22.0 da bajarildi.

---

## Faza 22 — Faoliyat jurnali ("kim kiritdi")

Nima uchun: jamoa (Faza 18) paydo bo'lgach, davomatni, material kirimini yoki ish haqini kim, qachon va qanday
o'zgartirgani hech qayerda ko'rinmasdi.

Qarorlar (reja tavsiyalari bilan tasdiqlandi, 2026-12-10):
- Alohida `activity` ilovasi, bitta `ActivityEntry` jadvali; yozuv o'zgarmaydi va o'chirilmaydi (model darajasida ham).
- Yozuv o'zgarish bilan **bitta tranzaksiyada** (`logged()`): rad etilgan o'zgarish yozuv qoldirmaydi, yozuv saqlanmasa o'zgarish ham bekor bo'ladi; hech narsa o'zgarmagan bo'lsa (masalan, bir xil qiymat bilan saqlash) yozuv yo'q.
- Yozuvda kim (ism va rol yozilgan paytdagisi), qaysi ob'ekt (nomi ham — ob'ekt o'chsa ham qoladi), o'zbekcha bir qator va tafsilot (`details`, tahrirda eski → yangi).
- Qamrov: davomat, qavatlar, materiallar va daftar, buyurtmalar, ishchilar va oylik, ish haqi, kurs, xarajatlar, kechikish narxlari, ta'minotchilar va **jamoa amallari** (vaqtinchalik parol jurnalga hech qachon tushmaydi). BIM va ob'ekt tahrirlarining o'z tarixi bor (Faza 13, 20, 21) — takrorlanmaydi.
- Ko'rish: egasi va hisobchi — butun kompaniya; prorab — faqat o'z ob'ektlari (kompaniya darajasidagi yozuvlarsiz).

| ID | Vazifa | Qabul mezoni | Holat |
|---|---|---|---|
| 22.0 | `BimInspection.author`: `PROTECT` → `RESTRICT` (migratsiya `0020`; Faza 21 dagi taklif) | Muallifni alohida o'chirib bo'lmaydi; butun kompaniya o'chirilsa tarix ham ketadi (`test_bim_elements.py`, 42 ta bilan birga) | TESTED AND PASSED |
| 22.1 | `activity` ilovasi: `ActivityEntry` (kompaniya CASCADE, ob'ekt SET_NULL + nomi, muallif RESTRICT + ismi va roli, `action`, `summary` ≤ 500, `details`), `record()`, `changes()`, `logged()` | Saqlangan yozuvni o'zgartirish / o'chirish — xato; kompaniyasiz foydalanuvchi — xato; ob'ekt o'chsa yozuv va ob'ekt nomi qoladi; bazada bo'sh amal / matn / noto'g'ri rol rad (`test_activity.py`, 9 ta) | TESTED AND PASSED |
| 22.2 | Materiallar, daftar yozuvlari, buyurtmalar jurnalga (`management/journal.py`) | Qo'shish / tahrir (eski → yangi, `97.50` = `97.5`) / o'chirish / kirim / buyurtma berish, kelishi, bekor qilish — bittadan yozuv, to'g'ri muallif va ob'ekt bilan; rad etilgan so'rov yozuv qoldirmaydi; yozuv saqlanmasa material ham yaratilmaydi (`test_activity_materials.py`, 7 ta) | TESTED AND PASSED |
| 22.3 | Davomat (kunlik varaq: kim o'zgardi), qavatlar (boshlash, foiz, to'xtatish sababi bilan, davom, qabul), ishchilar, oylik | Bir xil varaqni qayta saqlash — yozuv yo'q; foiz "0% → 40%" (`test_activity_site_work.py`, 5 ta) | TESTED AND PASSED |
| 22.4 | Ish haqi (sozlamalar, yopish, to'lov), kurs, xarajatlar, kechikish narxlari, ta'minotchilar; jamoa (`sites/journal.py`) | Jamoa yozuvlarida parol yo'q; qo'riqchi test: `management.views` va `sites.views` dagi ma'lumot o'zgartiradigan har metod `logged(` ni chaqiradi (o'z tarixi borlar ro'yxat bilan istisno) (`test_activity_office.py`, 6 ta) | TESTED AND PASSED |
| 22.5 | API: `GET /api/activity/` — filtrlar (`site`, `actor`, `kind`, `from`, `to`), 50 tadan sahifa, filtr tanlovlari | Egasi va hisobchi hammasini, prorab faqat o'z ob'ektlarini (boshqa ob'ekt id si bilan ham bo'sh); raqib kompaniya hech qachon; admin 403; noto'g'ri filtr 400; `next_page`; nomi o'zgargan ob'ekt / odam tanlovda bir marta; rollar jadvaliga yo'l qo'shildi (`test_activity_api.py`, 13 ta) | TESTED AND PASSED |
| 22.6 | Frontend: "Jurnal" sahifasi (`#/activity`, filtrlar manzilda), menyuda umumiy "Jurnal" va har ob'ekt ostida o'z jurnali, "Nima o'zgardi" ochiladigan ro'yxat, "Yana yuklash" | Filtr o'zgarsa manzil o'zgaradi ("Orqaga" oldingi filtrga qaytaradi); noto'g'ri filtrli manzil — xato va "Filtrni tozalash"; telefonda filtrlar ikki ustun | TESTED AND PASSED |
| 22.7 | Uchidan-uchigacha tekshiruv, to'liq to'plam, hujjatlar | `check_22.js` (23 ta): egasi — menyuda 3 ta "Jurnal", 50 ta yozuv, eng yangisi tepada, "Yana yuklash" (58), kim / rol / vaqt, API orqali haqiqiy material qo'shish va tahrirlash tepada chiqadi, "Narxi ($): 95 → 97.5", bo'lim filtri manzilda, ob'ekt jurnali havolasi, sana filtri, noto'g'ri filtr, 375 px siljish 0 → prorab: faqat A blok, B blok va kompaniya yozuvlari yo'q, B blok manzili bilan ham bo'sh → hisobchi: ish haqi yozuvi → raqib yozuvi hech qayerda yo'q → JS / CSP xatosi yo'q. Regressiya: 18 (34), 17 (18). `check_nav` 3 ta FAIL — Faza 22 o'zgarishlarisiz ham bir xil (eski 5 bo'limli menyu va eski telefon tartibini kutadi; eskirgan skript, alohida yangilash kerak). To'liq to'plam **1711 passed** | TESTED AND PASSED |

Ma'lum cheklovlar (22): BIM holatlari, BIM versiyalari va ob'ekt tahrirlari umumiy jurnalda emas — o'z sahifalaridagi tarixda; jurnal o'chirilmaydi va hajmi o'sadi (arxivlash yo'q); filtr tanlovlari har so'rovda butun ko'rinadigan jurnaldan hisoblanadi (juda katta jurnalda sekinlashishi mumkin); egasining ismi — login (egasida F.I.Sh. maydoni yo'q); ob'ekt egasi rolining yorlig'i serverda "Ob'ekt egasi", menyuda "Egasi".

---

## Bloklangan vazifalar

Yo'q.

## MVP holati (EXISTING AT INITIAL AUDIT)

FastAPI MVP (`main.py`, `static/`, `tests/test_arin.py`) ishlaydi; oxirgi tekshiruvda 25 ta test o'tgan.
U Django tayyor bo'lguncha o'zgartirilmaydi.
