# ARIN Construction — loyiha haqida umumiy ma'lumot

## Maqsad

ARIN Construction qurilish kompaniyalari uchun **qurilishni boshqarish platformasi**.
Asosiy g'oyasi: maydondagi har bir uzilishni loyihaning **muddati va puliga** bog'lab ko'rsatish
va rahbarga nima qilish kerakligini aytish.

Hisob-kitob asosi — **"Oltin uchburchak" formulasi**:

```
Δ$ = (Δt × C_labor) + (T_idle × R_machinery) + P_penalty
```

| Belgi | Ma'nosi |
|---|---|
| Δt | Ish kechikkan vaqt (soat) |
| C_labor | Ishchi kuchi yo'qotishi, $/soat |
| T_idle | Texnika bekor turgan vaqt |
| R_machinery | Texnika ijarasi, $/soat |
| P_penalty | Muddat o'tsa — jarima |

**Misol:** 4 ta ustadan 2 tasi kelmadi → beton quyish 3 soatga kechikadi → loyiha +1.5 kun → **$540 zarar**.

## Hal qilinadigan muammo

Qurilishda kichik hodisalar — ishchi kelmasligi, ob-havo, material tugashi, xavfsizlik buzilishi —
zanjir bo'lib butun loyihani kechiktiradi. Rahbar buni odatda kech, jarima kelganda biladi.
ARIN bu ta'sirni **darhol** raqamda ko'rsatadi.

## Foydalanuvchilar

| Rol | Vazifasi |
|---|---|
| **Admin** (platforma) | Kompaniyalar arizalarini tekshiradi: hujjatlar, kadastr, ruxsatnoma, sun'iy yo'ldosh tasviri. Tasdiqlaydi yoki rad etadi |
| **Qurilish kompaniyasi** | Ro'yxatdan o'tadi, ob'ektlarini qo'shadi, tasdiqlangandan keyin qurilishni boshqaradi |

## Asosiy funksiyalar

**Hozirgi bosqich (Django):**

1. **Kompaniyani ro'yxatdan o'tkazish** — 3 qadam:
   - kompaniya: nomi, tashkiliy shakli, STIR, yuridik manzil, rahbar, telefon, email, davlat ro'yxati guvohnomasi;
   - qurilish ob'ekti: nomi, turi, viloyat/tuman/manzil, kadastr raqami va hujjati, qurilish ruxsatnomasi, koordinatalar, qavatlar, maydon, muddatlar, budjet;
   - kirish: foydalanuvchi nomi va parol.
2. **Kirish** — admin va kompaniya uchun JWT orqali.
3. **Admin tekshiruvi** — arizani tasdiqlash yoki sabab bilan rad etish.
4. **Sun'iy yo'ldosh tasviri** — hujjatdagi koordinatalar bo'yicha joyni ko'rish.

**Keyingi bosqichlar** (MVP'da bor, Django'ga ko'chiriladi):

- Delay-Cost hisoblash (Oltin uchburchak), tugash sanasi prognozi, qavatlar grafigi;
- AI tavsiyalar ("Zaxira ishchi yuboring", "Armatura buyurtma qiling");
- ishchilar davomati va charchoq, materiallar zaxirasi, moliya;
- IFC (BIM) faylni o'qish va 3D model;
- telefon kamerasi orqali AI bilan odamlarni sanash.

**Cheklov:** ruxsatnoma va kadastrni davlat reyestri bilan avtomatik solishtirish imkoni yo'q
(ochiq API mavjud emas). Hujjatlarni admin qo'lda tekshiradi.

## Texnologiyalar

| Qism | Texnologiya |
|---|---|
| Backend | Python, Django, Django REST Framework |
| Ma'lumotlar bazasi | PostgreSQL, Django ORM |
| Autentifikatsiya | JWT (djangorestframework-simplejwt) |
| Testlar | pytest, pytest-django |
| Frontend (MVP) | HTML, JavaScript, Three.js (3D), TensorFlow.js COCO-SSD (kamera) |

## Hozirgi holat

- **MVP** (hakaton uchun): FastAPI + SQLite, bitta `main.py` va `static/` — ishlaydi, namuna sifatida saqlanadi.
- **Asosiy backend**: Django + PostgreSQL'ga o'tish boshlandi. Batafsil — `docs/PROGRESS.md`.
