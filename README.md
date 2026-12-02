# ARIN Construction — Smart Construction & BIM Platform (MVP)

Qurilish maydonidagi har bir uzilishni (ishchi kelmasligi, xavfsizlik buzilishi, ob-havo, material tanqisligi) loyihaning **muddati va puliga** zanjirli bog'laydigan, **AI tavsiyalar** beradigan va natijani **3D BIM modelda** jonli ko'rsatadigan platforma.

## Ishga tushirish

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Brauzerda: **http://127.0.0.1:8000** · API hujjati: http://127.0.0.1:8000/docs

**Demo akkaunt:** STIR `305123456`, parol `demo123` (Golden House → Yunusobod Siti, Blok A)
**SMS-kod (demo):** `1234`

## Foydalanuvchi yo'li

1. **Ro'yxatdan o'tish:** kompaniya nomi, STIR (9 raqam), rahbar, telefon va SMS-kod, parol
2. **Yangi ob'ekt:** nom, hudud, qavatlar, muddat, budjet. Hudud tanlanganda AI seysmik va logistika tahlilini ko'rsatadi
3. **3D BIM yuklash:** `.ifc` fayldagi qavat, ustun, plita, devor va to'sinlar haqiqatan sanaladi (yoki namuna model tanlanadi)
4. **Zonalar va qurilmalar:** zonalar daraxti (`YUN-A-04-BETON`), kameralar (`YUN-A-04-CV-01`), BLE teglar avtomatik yaratiladi
5. **Boshqaruv paneli:**

| Sahifa | Rahbar/prorab nima oladi |
|---|---|
| 🏠 Bosh sahifa | **AI tavsiyalar: bugun nima qilish kerak** (amal tugmalari bilan), KPI, bino holati, Delay-Cost |
| 🏢 3D BIM | 4D model: rang statuslari, kran, ishchilar, vaqt sayohati prognozi |
| 📅 Ish grafigi | Har qavat: reja va prognoz sanasi, farq; aktiv qavat bosqichlari; muhandis qabuli |
| 👷 Ishchilar | Davomat, zona, ish soati, charchoq darajasi, "Dam berish" |
| 📷 Zonalar va kameralar | Ierarxik daraxt, kamerani boshqa qavatga ko'chirish |
| 🧱 Materiallar | Zaxira necha kunga yetadi, buyurtma (logistika koeffitsienti bilan) |
| 💰 Moliya | Budjet sarfi, hodisalar zarari, jarima xavfi |
| ⛑ Xavfsizlik | Buzilishlar, SOS, charchoq, ob-havo jurnali |
| ⚙ Sozlamalar | Barcha koeffitsient va narxlarni o'zgartirish |

## Oltin uchburchak formulasi

```
Δ$ = (Δt_active × C_labor) + (T_idle × R_machinery) + P_penalty
```

**Misol:** 4 ta ustadan 2 tasi kelmadi → unumdorlik 50% → beton quyish 3 soatga kechikadi → loyiha +1.5 kun → (3 × $15) + (3 × $165) = **$540**

Barcha koeffitsientlar hozircha taxminiy (`main.py` → `CONFIG`, `MACHINERY`, `REGIONS`, yoki Sozlamalar sahifasi).

## Demo ssenariysi (hakamlar uchun, ~4 daqiqa)

1. **Ro'yxatdan o'tish** (jonli) yoki demo akkaunt bilan kirish
2. **Bosh sahifa:** AI tavsiyalar ro'yxati, masalan "Armatura 2 kunga yetadi → Buyurtma berish"
3. Pastdagi **🎬 Demo boshqaruvi → "👷 2 usta kelmadi"** → qizil xabar ($540, +1.5 kun) va tavsiya "Chilonzordan zaxira ishchi ko'chiring" → **tugmani bosish** → muammo hal bo'ladi
4. **🏢 3D BIM:** qavatlar ranglari, vaqt sayohati slayderi
5. **👷 Ishchilar:** charchagan ishchiga dam berish
6. **🚨 SOS:** sirena, joylashuv, kran to'xtaydi (istalgan sahifada chiqadi)
7. **📅 Ish grafigi:** "⏩ Qavatni tugatish" → "✅ Muhandis: qabul qilish" → keyingi qavat boshlanadi

## Testlar

```bash
pip install -r requirements-dev.txt
python -m pytest -v          # 25 ta test: formula, chegaraviy qiymatlar, xavfsizlik
```

Testlar vaqtinchalik bazada ishlaydi va `arin.db` ga tegmaydi.

## Fayllar

| Fayl | Vazifasi |
|---|---|
| `main.py` | FastAPI backend: auth, loyihalar, Delay-Cost, prognoz, tavsiyalar, ssenariylar, SQLite |
| `static/app.html` | Asosiy ilova: kirish, onboarding, barcha sahifalar |
| `static/bim.html` | 3D BIM ko'rinishi (Three.js), ilova ichida ochiladi |
| `simulator.py` | AI kamera va BLE datchiklar o'rniga telemetriya yuboradi |
| `database.sql` | To'liq versiya uchun PostgreSQL sxemasi (reja) |
