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
5. **Qavatlar (4D)** — har qavat holati (reja / jarayonda / to'xtatilgan / qabul qilingan), foiz, tugash prognozi.
6. **Ishchilar va davomat** — kompaniya ishchilari, kunlik davomat (soat bilan), haftalik ko'rinish.
7. **Materiallar** — kirim / sarf daftari, qoldiq, necha kunga yetishi.
8. **Kechikish narxi va tavsiyalar** — kunlik narxlar bo'yicha kechikish qiymati, qoidalarga asoslangan maslahatlar.
9. **BIM** — IFC modelni yuklash, qavatlar bilan bog'lash, haqiqiy geometriyali 3D (qavat holati ranglari, qavat filtri, element tafsiloti) va zaxira izometrik ko'rinish.
10. **Ish haqi** — oylik, davomatdan oy hisobi (ortiqcha ish bilan), oyni yopish, to'lovlar va qoldiq.
11. **Budjet nazorati** — materiallar (kirim narxi bilan), yopilgan ish haqi va boshqa xarajatlar (texnika, subpudrat, transport) ob'ekt budjeti bilan USD da solishtiriladi; oy kursini kompaniya kiritadi; 80% / 100% va "qurilishdan oldinda" ogohlantirishlari.
12. **Keyingi arizalar** — kompaniya yangi ob'ekt arizasini o'zi yuboradi, rad etilgan arizani tuzatib qayta yuboradi; qarorlar tarixi kompaniya va adminga ko'rinadi.
13. **Ob'ektni tahrirlash** — tasdiqlangan ob'ektning budjeti, muddati, qavatlar soni va boshqa ish maydonlari sabab bilan o'zgartiriladi, darhol kuchga kiradi; tarix kompaniya va adminga ko'rinadi.
14. **Material buyurtmalari** — kompaniyaning yetkazib beruvchilari, material sahifasidan buyurtma, "Keldi" bilan qoldiqqa avtomatik kirim, kechikkan buyurtmalar, budjetda kutilayotgan xarajat.
15. **Kompaniya jamoasi** — egasi prorab (faqat biriktirilgan ob'ektlar) va hisobchi (pul tomoni) uchun alohida login yaratadi; har biri faqat o'z ishini ko'radi, birinchi kirishda parolini o'zgartiradi; arxivlangan xodim darhol chiqariladi.
16. **BIM inspeksiya** — IFC modelni element darajasigacha ko'rish: model daraxti, element xossalari (IFC dagi qiymatlar, yo'g'i "Mavjud emas"), yashirish va izolyatsiya, tashqi devorlarni shaffof qilish, qavatlarni ajratish, kesim va o'lchash — hammasi brauzerda.
17. **BIM element nazorati** — prorab har bir element ustidagi ishni belgilaydi va rasm biriktiradi, egasi tekshirib qabul qiladi yoki sabab bilan rad etadi; har qadam kim / qachon bilan saqlanadi, 3D da element holati rangida.
18. **BIM model versiyalari** — har yuklangan model saqlanadi; ikki versiya solishtiriladi (qo'shilgan, o'zgargan, olib tashlangan elementlar), qabul qilingan ish yangi loyihada o'zgarsa ogohlantiriladi; eski versiya ko'riladi yoki tiklanadi.
19. **Faoliyat jurnali** — kim (ismi, roli), qachon, qaysi ob'ektda nimani o'zgartirgani: davomat, qavatlar, materiallar, buyurtmalar, ishchilar, ish haqi, xarajatlar, jamoa; filtrlar bilan; prorab faqat o'z ob'ektlarini ko'radi.

**Keyingi bosqichlar** (`docs/PROGRESS.md` yo'l xaritasi):

- MVP'dagi qolgan g'oyalar (kamera orqali odamlarni sanash va boshqalar) — hali rejaga kiritilmagan.

**Cheklov:** ruxsatnoma va kadastrni davlat reyestri bilan avtomatik solishtirish imkoni yo'q
(ochiq API mavjud emas). Hujjatlarni admin qo'lda tekshiradi.

## Texnologiyalar

| Qism | Texnologiya |
|---|---|
| Backend | Python, Django, Django REST Framework |
| Ma'lumotlar bazasi | PostgreSQL, Django ORM |
| Autentifikatsiya | JWT (djangorestframework-simplejwt) |
| Testlar | pytest, pytest-django |
| Frontend (Django ilovasi) | Oddiy HTML / CSS / JavaScript (build yo'q), Inter shrifti va Lucide ikonkalari loyiha ichida, SVG diagrammalar (kutubxonasiz) |
| Frontend (MVP) | HTML, JavaScript, Three.js (3D), TensorFlow.js COCO-SSD (kamera) |

## Hozirgi holat

- **MVP** (hakaton uchun): FastAPI + SQLite, bitta `main.py` va `static/` — ishlaydi, namuna sifatida saqlanadi.
- **Asosiy backend**: Django + PostgreSQL — yuqoridagi 1–10 funksiyalar ishlaydi (Faza 1–10). Batafsil — `docs/PROGRESS.md`.
