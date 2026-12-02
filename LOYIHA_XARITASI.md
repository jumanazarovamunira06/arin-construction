# ARIN Construction — loyiha xaritasi

Bu fayl loyihaning **yo'l xaritasi**: qaysi papkada nima bor, qaysi qism **qaysi tartibda** yoziladi
va har bir qadam tugaganini qanday tekshiramiz.

> **Hozirgi holat:** papkalar va ularning tavsifi (`README.md`) tayyor. Kod hali eski joyida
> (`main.py`, `static/`) va server o'sha yerdan ishlayapti. Ko'chirish qadamma-qadam, buyruq berilganda boshlanadi.

---

## 1. Umumiy tuzilma

```
arin-project/
├── LOYIHA_XARITASI.md        <- shu fayl
├── README.md                 <- loyiha haqida qisqacha, ishga tushirish
│
├── backend/                  <- SERVER (Python, FastAPI)      — 1-navbatda
│   ├── app/
│   │   ├── core/             B1   sozlamalar va konstantalar
│   │   ├── database/         B2   SQLite: ulanish, jadvallar
│   │   ├── security/         B3   parol, sessiya, cheklovlar
│   │   ├── schemas/          B4   kiruvchi ma'lumot modellari
│   │   ├── services/         B5–B10  biznes mantiq (Oltin uchburchak)
│   │   ├── simulation/       B11  fon taymeri
│   │   ├── api/              B12  HTTP manzillar
│   │   └── main.py           B13  ilovani yig'ish va ishga tushirish
│   ├── tests/                B14  avtomatlashtirilgan testlar
│   ├── tools/                B15  simulyator, start.bat
│   └── samples/              B15  namuna IFC fayllar
│
└── frontend/                 <- BRAUZER (HTML, CSS, JS)       — 2-navbatda
    ├── assets/css/           F1   Eco mavzu
    ├── js/core/              F2   api, router, jonli yangilanish
    ├── js/auth/              F3   kirish, ro'yxatdan o'tish
    ├── js/onboarding/        F4   yangi ob'ekt, IFC o'quvchi
    ├── js/pages/             F5   8 ta sahifa
    ├── bim/                  F6   3D model
    ├── camera/               F7   telefon kamerasi + AI
    ├── vendor/               —    tashqi kutubxonalar
    └── index.html            F8   hammasini ulash
```

Har bir papkada `README.md` bor: papka vazifasi, ichidagi fayllar va ular nima qilishi.

---

## 2. Nega aynan shu tartib?

Backend **pastdan yuqoriga** yoziladi: har bir qadam faqat oldingi qadamlarga tayanadi,
shuning uchun har bir qadamdan keyin dastur ishlaydigan holatda qoladi.

```
B1 core ──► B2 database ──► B3 security ──► B4 schemas
                                               │
        ┌──────────────────────────────────────┘
        ▼
B5 state ─► B6 delay_cost ─► B7 schedule ─► B8 workers ─► B9 recommendations ─► B10 facade
                                                                                    │
B11 simulation ◄────────────────────────────────────────────────────────────────────┘
        │
        ▼
B12 api ──► B13 main.py ──► B14 tests ──► B15 tools/samples
                                │
                                ▼
                    FRONTEND: F1 ─► F2 ─► F3 ─► F4 ─► F5 ─► F6 ─► F7 ─► F8
```

Frontend backend tugagandan keyin yoziladi, chunki u faqat API'dan tayyor natija oladi.

---

## 3. BACKEND — qadamlar

| № | Papka / fayl | Nima yoziladi | Tayanadi | Hozir qayerda | Tekshiruv | Holat |
|---|---|---|---|---|---|---|
| B1 | `core/config.py`, `core/reference_data.py` | CONFIG koeffitsientlari, texnika narxi, 14 hudud, ishchilar ro'yxati, materiallar | — | `main.py` 30–100 | eski `main.py` bilan 100% bir xil | ✅ |
| B2 | `database/` + `security/passwords.py` | SQLite ulanishi, 5 ta jadval, demo kompaniya, loyihani o'qish. Demo parol shifrlanishi uchun `passwords.py` ham shu qadamda | B1 | `main.py` 197–295 | `arin.db` ochiladi, Golden House bor | ☐ |
| B3 | `security/` | PBKDF2 parol, token sessiya, 401/403, kirish cheklovi 429, sozlama validatsiyasi | B1, B2 | `main.py` 206–215, 296–305, 734–880 | xavfsizlik testlari | ☐ |
| B4 | `schemas/` | 15 ta Pydantic klass: STIR, parol, qavatlar, BIM, kamera | — | `main.py` 563–702, 1016–1024 | chegaraviy testlar | ☐ |
| B5 | `services/state.py` | Xotiradagi aktiv loyiha, `initial_state()`, ogohlantirishlar | B1, B2 | `main.py` 102–194, 280–316 | loyiha ochiladi | ☐ |
| B6 | `services/delay_cost.py` | **Oltin uchburchak** formulasi, unumdorlik, ob-havo, `forecast()` (jarima prognozga bog'liq, shuning uchun bir faylda) | B5 | `main.py` 317–392 | $540 testi | ☐ |
| B7 | `services/schedule.py` | Qavatlar grafigi, aktiv qavat, xavf sabablari | B6 | `main.py` 394–434 | Ish grafigi sahifasi | ☐ |
| B8 | `services/workers.py` | Charchoq, ishchi kelmasligi, zarar ogohlantirishi | B6 | `main.py` 435–442, 989–1013 | charchoq chegara testlari | ☐ |
| B9 | `services/recommendations.py` | AI tavsiyalar ro'yxati | B6–B8 | `main.py` 443–482 | Bosh sahifa tavsiyalari | ☐ |
| B10 | `services/facade.py` | `public_state()` — hamma natija bitta JSON'da (Facade pattern) | B5–B9 | `main.py` 483–520 | `/api/state` javobi | ☐ |
| B11 | `simulation/loop.py` | Har soniyalik progress, `lifespan()` | B5, B10 | `main.py` 522–561 | taymer 00:01, 00:02… | ☐ |
| B12 | `api/` (8 ta router) | 34 ta HTTP manzil | B3–B11 | `main.py` 704–1231 | `/docs` sahifasi | ☐ |
| B13 | `app/main.py` | FastAPI yaratish, routerlarni ulash, HTTPS 8443 | B12 | `main.py` 1–29, 1233–oxiri | sayt ochiladi | ☐ |
| B14 | `tests/` | 25 ta test yangi importlarga moslanadi | B1–B13 | `tests/test_arin.py` | **25 passed** | ☐ |
| B15 | `tools/`, `samples/` | simulyator, start.bat, IFC namunalar | B13 | `simulator.py`, `start.bat`, `samples/` | IFC yuklanadi | ☐ |

**Backend tugadi degani:** `pytest` → 25 passed, sayt `https://localhost:8443` da avvalgidek ishlaydi.

---

## 4. FRONTEND — qadamlar

| № | Papka | Nima yoziladi | Hozir qayerda | Holat |
|---|---|---|---|---|
| F1 | `assets/css/` | Eco ranglar, tugma, karta, jadval, status belgilari, menyu joylashuvi | `static/app.html` `<style>` | ☐ |
| F2 | `js/core/` | `api()`, router, har 1 s yangilanish, `esc()` himoya, toast, SOS, xabar tarjimalari | `static/app.html` `<script>` | ☐ |
| F3 | `js/auth/` | Kirish va ro'yxatdan o'tish formalari | `static/app.html` | ☐ |
| F4 | `js/onboarding/` | 4 bosqichli yangi ob'ekt, `parseIfcStructure()` | `static/app.html` | ☐ |
| F5 | `js/pages/` | 8 ta sahifa: bosh, 3D, grafik, ishchilar, kameralar, materiallar, moliya, sozlamalar | `static/app.html` | ☐ |
| F6 | `bim/` | 3D sahna, qavatlar, atrof ob'ektlari | `static/bim.html` | ☐ |
| F7 | `camera/` | Telefon kamerasi, COCO-SSD, kadrga to'rtburchak | `static/camera.html` | ☐ |
| F8 | `index.html` | Hammasini ulaydigan qobiq; backend `frontend/` papkasini beradi | `static/app.html` | ☐ |

---

## 5. Kod yozish qoidalari

1. **Izohlar qisqa.** Har bir qatorga emas — har bir **fayl, klass va funksiya** boshida bir qator: u nima qiladi.
   ```python
   class LoginInput(BaseModel):
       """Kirish formasi: STIR va parol."""
   ```
   Faqat tushunish qiyin joyda (formula, chegara qiymati) qator ichida qisqa izoh.
2. **Batafsil tavsif papkadagi `README.md` da**, kod ichida emas.
3. **Bitta fayl — bitta vazifa.** Fayl 300 qatordan oshsa, bo'linadi.
4. **Nomlar:** Python — `snake_case` funksiya, `PascalCase` klass; JS — `camelCase`.
5. **Har bir qadamdan keyin:** `pytest` va saytni ochib tekshirish, keyin keyingi qadamga o'tish.
6. **Muhim kod saqlanadi:** ko'chirishda mantiq o'zgartirilmaydi, faqat joyi o'zgaradi.
   Eski `main.py` va `static/` oxirgi qadam tekshirilguncha o'chirilmaydi.

---

## 6. Loyiha tarixi (nima allaqachon qilingan)

| Bosqich | Natija |
|---|---|
| MVP | Bitta `main.py` (1247 qator) + `static/app.html` — hakatonda ishlovchi demo |
| 3D | Oq fonli arxitektura modeli, IFC fayldan har qavat alohida |
| Kamera | Telefon kamerasi, AI odam sanash, davomat |
| Sifat | 25 ta test, 2 ta himoya (sozlama auth, kirish cheklovi) |
| **Hozir** | **Papkalarga ajratish: B1 tayyor ✅, keyingisi B2** |

> **Ish tartibi:** har safar **bitta qadam** — yoziladi, tekshiriladi, to'xtaladi. Keyingi qadam buyruq bilan boshlanadi.
