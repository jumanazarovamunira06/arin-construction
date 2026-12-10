# O'zgarishlar jurnali (CHANGELOG)

Loyihadagi muhim o'zgarishlar: yangi imkoniyatlar, o'zgarishlar, olib tashlanganlar va xavfsizlik.
Har bir mayda tahrir yozilmaydi: fayllar darajasidagi tarix `docs/DEVELOPMENT_HISTORY.md` da, vazifalar va
testlar `docs/PROGRESS.md` da.

Format: [Keep a Changelog](https://keepachangelog.com/). Versiya raqamlari hali yo'q, shuning uchun yozuvlar sanaga
qarab guruhlanadi (eng yangisi tepada). Bo'limlar: **Added** (qo'shildi), **Changed** (o'zgardi), **Fixed** (tuzatildi),
**Removed** (olib tashlandi), **Security** (xavfsizlik).

## 2026-12-10

### Added (Faza 22 — Faoliyat jurnali)
- "Jurnal" sahifasi: kim (ismi va roli), qachon, qaysi ob'ektda nimani o'zgartirgani — davomat, qavatlar, materiallar, buyurtmalar, ishchilar va oylik, ish haqi, kurs, xarajatlar, kechikish narxlari, ta'minotchilar, jamoa.
- Filtrlar: ob'ekt, xodim, bo'lim, sana oralig'i; har ob'ekt menyusida o'z jurnali; tahrirlarda "Nima o'zgardi" (eski → yangi).
- Egasi va hisobchi butun kompaniyani, prorab faqat o'z ob'ektlarini ko'radi.

### Changed
- BIM tekshiruv muallifi (`BimInspection.author`) endi `RESTRICT`: butun kompaniyani o'chirish tarix sabab to'xtab qolmaydi.

### Security
- Jurnal yozuvi o'zgarish bilan bitta tranzaksiyada yoziladi, keyin o'zgartirilmaydi va o'chirilmaydi; vaqtinchalik parol jurnalga tushmaydi; boshqa kompaniya yozuvlari hech qachon ko'rinmaydi.

### Added (Faza 21 — BIM model versiyalari)
- Har yuklangan IFC fayl raqamli versiya bo'lib saqlanadi: kim yuklagan, qachon va "nima o'zgardi" izohi bilan; eski fayllar o'chirilmaydi.
- "Versiyalar" kartasi: ro'yxat, eski faylni yuklab olish, eski versiyani 3D da faqat ko'rish, ikki versiyani solishtirish (qo'shilgan / o'zgargan / olib tashlangan elementlar).
- 3D da "Rang: o'zgarishlar" rejimi va o'zgarishlar ro'yxati; tekshiruvdagi yoki qabul qilingan ish o'zgarsa — "E'tibor bering" belgisi (holat o'zi o'zgarmaydi).
- Egasi eski versiyani tiklay oladi (u yangi versiya bo'lib qayta yuklanadi).

### Changed
- Yangi modelni yuklashda endi "almashtirish" tasdig'i so'ralmaydi: eski versiya saqlanib qoladi.

### Added (Faza 20 — BIM elementlari: holat, tekshiruv, dalil)
- Model yuklanganda har bir element (GlobalId bilan) ro'yxatga yoziladi; yangi model yuklansa holat va tarix saqlanadi.
- Element holati: Boshlanmagan → Jarayonda → Tekshiruvda → Tugagan / Rad etilgan. Prorab ishni boshlaydi va tekshiruvga yuboradi; qabul qilish, rad etish (sabab bilan) va qayta ochish — faqat ob'ekt egasi.
- Inspektorda "Holat va tekshiruvlar": tarix (kim, qachon, izoh), dalil fayllari (JPG / PNG / PDF) yuklash va yuklab olish; daraxtdan bir qavatdagi bir turdagi elementlarga birdan holat berish.
- 3D da "Rang: element holati" rejimi va daraxtda holat belgisi.

### Security
- Holat o'tishlari va "faqat egasi" qoidasi serverda; dalil fayllari tur va mazmun bo'yicha tekshiriladi, tasodifiy nom bilan saqlanadi va faqat ruxsatli API orqali beriladi; tekshiruv yozuvlari o'chirilmaydi.

### Added (Faza 19 — BIM inspeksiya ko'ruvchisi)
- "Haqiqiy 3D model"da model daraxti: bino → qavatlar → element turlari → elementlar; daraxt va 3D dagi tanlash bir-biriga ulangan.
- Element inspektori: IFC turi, nomi, GlobalId, qavati va ARIN holati, IFC o'lchamlari, material, property set'lar; faylda yo'q qiymat — "Mavjud emas"; geometriyadan hisoblangan o'lcham alohida belgilangan.
- Elementni yashirish, "Faqat shu" (element, qavat yoki tur), "Hammasini ko'rsatish"; tashqi elementlar (IFC `IsExternal`) shaffof yoki yashirin.
- Qavatlarni (yoki qavat ichidagi turlarni) ajratish slayderi, gorizontal va vertikal kesim, ikki nuqta orasini o'lchash, ekranga sig'dirish va to'liq ekran.
- Namuna `geometriya_bino.ifc`da materiallar, property set'lar, o'lchamlar va m² / m³ birliklari (avvalgi yozuvlar o'zgarmadi).

### Changed
- 3D kartasi kompyuterda uch panelli: chapda daraxt, o'rtada 3D, o'ngda inspektor; torroq ekranda daraxt va inspektor 3D ostida.

### Added (Faza 18 — kompaniya jamoasi)
- "Jamoa" sahifasi (faqat egasi): prorab va hisobchi qo'shish, F.I.Sh. / rol / ob'ektlarni o'zgartirish, arxivlash va qaytarish, parolni tiklash; vaqtinchalik parol bir marta ko'rsatiladi.
- Rollar: prorab — faqat biriktirilgan ob'ektlarda qavatlar, davomat, materiallar va buyurtma kelganini belgilash; hisobchi — barcha ob'ektlarda ish haqi, budjet, buyurtmalar, yetkazib beruvchilar va ishchilar, qavat va davomatni faqat ko'radi.
- Menyu, sahifalar va tugmalar rolga qarab; yuqori panelda (telefonda menyu pastida) "Parol" — o'z parolini o'zgartirish.
- Xodim birinchi kirishda vaqtinchalik parolni almashtirmaguncha boshqa hech narsa qila olmaydi.

### Changed
- `/api/auth/me/` da `team_role` va `must_change_credentials`; ob'ektlar ro'yxati — faqat foydalanuvchi ochishi mumkin bo'lganlari.

### Security
- Har bir kompaniya API rol bo'yicha serverda tekshiriladi; ruxsati e'lon qilinmagan API — faqat egasiga. Biriktirilmagan ob'ekt 404 (borligi oshkor bo'lmaydi).
- Arxivlangan xodim darhol chiqariladi (access va refresh tokenlar); parol almashtirilsa yoki tiklansa boshqa sessiyalar yopiladi; parol almashtirish urinishlari cheklangan (5/daqiqa).

### Added (Faza 17 — haqiqiy IFC geometriyasi)
- "BIM" sahifasida "Haqiqiy 3D model": IFC fayldagi devor, ustun, plita va to'sinlar haqiqiy shaklda; rang — qavat holati (reja / jarayonda / to'xtatilgan / qabul qilingan).
- Aylantirish va yaqinlashtirish (sichqoncha yoki barmoq), qavat filtri (hammasi / N-qavatgacha / faqat N), elementni bosib turi, nomi va qavat holatini ko'rish, "Ko'rinishni tiklash".
- Kutubxonalar loyiha ichida (`three.js`, `web-ifc`; litsenziyalar `frontend/licenses/` da) va faqat "3D modelni ochish" bosilganda yuklanadi; sxematik 3D zaxira sifatida qoladi.
- Geometriyali namuna `samples/geometriya_bino.ifc` va uning generatori.

### Changed
- BIM model qavatlari STEP id'sini saqlaydi (migratsiya `0015` bor modellarni faylidan to'ldiradi).

### Security
- CSP: `script-src 'self' 'wasm-unsafe-eval'` — faqat WebAssembly ruxsat etildi, JS `eval` hamon taqiqlangan.

### Added (Faza 16 — material buyurtmalari va yetkazib beruvchilar)
- Yetkazib beruvchilar (kompaniya bo'yicha umumiy): qo'shish, tahrirlash, arxivlash; API `/api/suppliers/`.
- Material sahifasidan buyurtma berish (yetkazib beruvchi, miqdor, narx, kutilgan sana); "Buyurtmalar" bo'limi: ochiq / kelgan / bekor qilingan, kechikkanlari qizil.
- "Keldi" — buyurtma narxi bilan kirim avtomatik yoziladi, qoldiq oshadi; bunday kirim tarixda "Buyurtmadan" belgisi bilan va alohida o'chirilmaydi.
- Budjetda "kutilayotgan xarajat" (ochiq buyurtmalar, sarflanganga kirmaydi) va "buyurtmalar kelsa budjet oshadi" ogohlantirishi.
- Tavsiyalar: kechikkan buyurtma; kam qolgan materialga buyurtma berilgan bo'lsa — "buyurtma kutilmoqda (sana)".

### Changed
- Buyurtmasi bor materialni o'chirib bo'lmaydi; material tarixi javobida `from_order`.

## 2026-12-09

### Changed (Faza 15 — yangi dizayn, faqat ko'rinish)
- Dizayn tizimi: zumrad (#0F766E) asosiy rang, amber faqat ogohlantirishlar uchun, slate neytrallar; 4/8 oraliqlar, 12px radius, yumshoq soyalar; tizim sozlamasiga qarab avtomatik tungi mavzu.
- Inter shrifti va Lucide ikonkalari loyiha ichida (tashqi CDN yo'q, litsenziyalar `frontend/licenses/` da).
- Yon menyu: ikonkalar, faol bo'lim chizig'i, ochiq ob'ekt kartasi (holat va foiz), pastda kompaniya va "Chiqish"; yuqori panelda avatar; telefonda menyu ☰ bilan chapdan chiqadi.
- "Qavatlar": 4 ta asosiy ko'rsatkich (qurilgan % aylana bilan, qolgan kunlar, reja bo'yicha holat, sarflangan budjet), ikonkali tavsiyalar, qavatlar ichida bajarilish foizi bilan to'ldiriladi.
- Budjet: turlar bo'yicha bar va oylar bo'yicha ustunli diagramma (SVG, kutubxonasiz).
- Ishchilar, davomat, ish haqi: ism yonida avatar; kunlik davomatda holat rangi; haftalikda "keldi" kunlari yashil. Materiallar: kam qolganiga belgi, "necha kunga yetadi" chizig'i.
- Kirish va ro'yxatdan o'tish: chapda brend paneli; raqamli qadamlar, tugaganida belgi; fayllar uchun "tashlang yoki tanlang" zonasi.
- Yuklanishda skeleton, bo'sh ro'yxatlarda ikonka + birinchi amal tugmasi, muvaffaqiyat xabari burchakda 4 soniya.
- Mehmon sahifasi: hero, namuna bino rasmi, imkoniyatlar kartalari.

### Fixed (Faza 14 — brauzer testidan keyin)
- Qavatni 0% da qabul qilish mumkin edi va prognoz buzilardi: endi faqat bajarilish 100% bo'lganda (server 400, tugma ungacha o'chiq va izohli); foizni 100 gacha yozish mumkin.
- Davomatni ob'ekt boshlanishidan oldingi kunga yozib bo'lmaydi (server; sana maydonida `min`).
- Ishchi F.I.Sh.da `<` va `>` belgilari rad etiladi.
- Ro'yxatdan o'tish: 2-qadamda tugash muddati boshlanishdan oldin bo'lsa "Keyingi" o'tkazmaydi; 3-qadamda 8 belgidan qisqa parol yuborilmaydi; server bir nechta qadamda xato qaytarsa, hammasi qadam ko'rsatkichida qizil nuqta bilan belgilanadi.
- 404 javobida DRF'ning inglizcha matni o'rniga o'zbekcha xabar ("Ob'ekt topilmadi.").
- Ishchilar sahifasida yangi xato chiqqanda eski "Qo'shildi" xabari qolmaydi; qavat panelida eski xato boshqa amalda o'chadi.
- Brauzerning inglizcha validatsiya xabarlari ("Please fill out this field") o'zbekchaga almashtirildi (umumiy helper).

### Changed
- Testlar ~16 marta tezroq (to'liq to'plam 53 daq → 3 daq): testlarda tez parol hasheri; parol saqlanishini tekshiruvchi test haqiqiy PBKDF2 da qoladi. Production sozlamasi o'zgarmagan.

### Security
- Django admin manzili `DJANGO_ADMIN_URL` orqali o'zgartiriladi (standart `admin`); production'da kutilmagan manzil berish tavsiya etiladi. `DEBUG` standarti `False` — production `.env` da yoqilmasin.

### Added
- **Tasdiqlangan ob'ektni tahrirlash (Faza 13).**
  - Ob'ekt menyusida "Ma'lumotlar": nomi, budjet, boshlanish sanasi, tugash muddati, qavatlar soni va umumiy maydonni kompaniya o'zi o'zgartiradi; sabab majburiy, o'zgarish darhol kuchga kiradi.
  - Har saqlash tarixga yoziladi (`SiteChange`: eski → yangi, sabab, kim, qachon); tarixni kompaniya "Ma'lumotlar"da, admin ariza tafsilotida ko'radi.
  - Qavatlar ko'paytirilsa yangi qavatlar "Reja" holatida qo'shiladi; kamaytirishda boshlangan qavat olib tashlanmaydi; ish boshlangach boshlanish sanasi o'zgarmaydi — xato maydon ostida, hech narsa saqlanmaydi.
  - Budjet foizi, prognoz, kechikish narxi va tavsiyalar yangi qiymatlardan hisoblanadi.
  - BIM sahifasida ogohlantirish: model qavatlari soni ob'ektnikidan farq qilsa (model o'chmaydi).
  - API: `GET/PATCH /api/sites/{id}/details/`, `GET /api/sites/{id}/changes/`; admin javobida `changes`, BIM javobida `floors_match` (D26).

## 2026-12-08

### Added
- **Kompaniyaning keyingi arizalari (Faza 12).**
  - Kompaniya ro'yxatdan o'tgandan keyin yangi ob'ekt arizasini yuboradi ("Ariza holati" → "Yangi ob'ekt arizasi"); maydonlar va qoidalar ro'yxatdan o'tishdagi bilan bir xil, ariza adminga `pending` bo'lib boradi.
  - Rad etilgan ariza tuzatilib qayta yuboriladi: o'sha ariza `pending` ga qaytadi; hujjatni almashtirish ixtiyoriy (almashtirilsa eskisi o'chadi).
  - Qarorlar tarixi (`SiteReview`): kompaniya ariza sahifasida, admin ariza tafsilotida (admin nomi bilan) ko'radi; mavjud qarorlar tarixga ko'chirildi.
  - API: `POST /api/sites/`, `GET/PUT /api/sites/{id}/application/`; admin javobida `reviews` (D25).
- **Budjet nazorati (Faza 11).** 2026-12-07 da boshlangan.
  - Oy kursi (1 $ = N so'm) — kompaniya kiritadi; ish haqi yopilgan oyda o'zgarmaydi (409).
  - Material kirimida o'sha paytdagi narx saqlanadi (berilmasa — materialning joriy narxi); material narxi keyin o'zgarsa, o'tgan xarajat o'zgarmaydi.
  - Boshqa xarajatlar daftari: texnika, subpudrat, transport, boshqa (so'm); xato yozuvni o'chirish mumkin.
  - Ish haqining ob'ektlar ulushi: yopilgan oy — aniq (asosiy kunlar, ortiqcha soatlar bo'yicha), ochiq oy — taxmin, jamiga kirmaydi.
  - Budjet hisobi: sarflangan / qoldiq / foiz, turlar va oylar bo'yicha; kursi yo'q oy va narxsiz kirimlar alohida ko'rsatiladi (0 deb sanalmaydi).
  - Ogohlantirishlar: budjetning 80% va 100% i, xarajat qurilishdan 10 punktdan ko'p oldinda — "Budjet" sahifasida va "Bugun nima qilish kerak"da.
  - "Budjet" sahifasi (ob'ekt menyusida) va API: `/api/sites/{id}/budget/`, `/api/sites/{id}/expenses/`, `/api/rates/{YYYY-MM}/` (D24).

### Changed
- Ro'yxatdan o'tish formasining ob'ekt qismi umumiy modulga (`frontend/js/site-form.js`) ko'chirildi; ko'rinishi o'zgarmadi.
- Material tarixida kirim narxi ko'rinadi; kirim formasida narx maydoni ("Ishlatildi"da yashirin).

### Fixed
- Yashirin (`hidden`) forma maydoni CSS'dagi `display: flex` tufayli ko'rinib qolardi.

### Security
- Yangi ob'ekt arizasi va qayta yuborish: bitta foydalanuvchiga soatiga 20 ta so'rov (umumiy), keyin 429 — fayl yuklash orqali diskni to'ldirishning oldi olinadi.

## 2026-12-04

### Added
- **Ish haqi (Faza 10).** 2026-12-03 da boshlangan.
  - Ishchiga oylik (so'm) — qaysi oydan kuchga kirishi bilan, tarix saqlanadi.
  - Oy hisobi davomatdan: asosiy (kelgan kunlarga mutanosib) + ortiqcha ish (kuniga 8 soatdan oshgani × koeffitsient). Ish kunlari va koeffitsientni kompaniya kiritadi, tizim dushanba–shanba sonini taklif qiladi.
  - Oyni yopish: summalar saqlanadi, oy qulflanadi. Oy tugamaguncha, sozlamalar saqlanmaguncha yoki kelgan ishchining oyligi kiritilmaguncha yopilmaydi.
  - To'lovlar: yopilgan oyda ishchi bo'yicha, qoldiqdan ko'p emas; to'langan va qoldiq ko'rinadi.
  - "Ish haqi" sahifasi va API: `/api/payroll/{YYYY-MM}/`, `/close/`, `/api/payroll/lines/{id}/payments/`, `/api/workers/{id}/salary/` (D22).

### Changed
- Kompaniya bo'limlari tepadagi tablar o'rniga **chap menyuda**, doim ko'rinadi; "Ariza holati" va "Ish haqi" ham shu menyuda (D23). Ob'ekt sahifalaridagi "← Mening arizalarim" havolasi olib tashlandi.
- Yopilgan oyning davomatini o'zgartirib bo'lmaydi (409).

### Fixed
- Formalar server maydonsiz xato qaytarganda (masalan, 409) bo'sh xabar ko'rsatardi — endi sababi chiqadi (materiallar formalari ham).

### Security
- Ish haqi faqat o'z kompaniyasiga ko'rinadi: begona ishchi va qator — 404, admin — 403.
- Oyni yopish, oylik, sozlama, davomat va to'lov bir vaqtda kelsa, bazada qator qulfi bilan navbatma-navbat bajariladi — yopilgan oy summasi o'zgarmaydi, ortiqcha to'lov yozilmaydi.

## 2026-12-03

### Added
- **BIM (IFC) va 3D ko'rinish (Faza 9).** 2026-12-02 kechqurun boshlangan.
  - Ob'ektning "BIM" bo'limi: IFC modelni (IFC2X3 / IFC4, 50 MB gacha) yuklash, almashtirish va yuklab olish.
  - Server faylni o'zi o'qiydi (yangi kutubxona yo'q): binolar, qavatlar va har qavatdagi elementlar soni (devor, ustun, to'sin, plita, eshik, deraza va boshqalar).
  - Faylda bir nechta bino bo'lsa, foydalanuvchi binoni tanlaydi; qavatlari soni ob'ektnikiga teng bo'lmagan bino qabul qilinmaydi.
  - "Qavatlar va model" jadvali; "Qavatlar" sahifasidagi qavat panelida "Modelda" qatori.
  - 3D ko'rinish: izometrik bino, har qavat 4D holat rangida (reja / jarayonda / to'xtatilgan / qabul qilingan); qavatni bosish yoki klaviatura bilan tanlash — foiz, modeldagi nom, elementlar, to'xtatish sababi.
  - API: `GET`/`PUT /api/sites/{id}/bim/`, `GET /api/sites/{id}/bim/file/`; `/floors/` javobida qavat bo'yicha `bim` (D21).

### Fixed
- "Mening arizalarim" sahifasi yuklanayotganda boshqa sahifaga o'tilsa, kech kelgan javob yangi sahifani bosib qo'yardi — endi chizilmaydi.

### Security
- IFC fayl kengaytmasi, sarlavhasi va sxemasi tekshiriladi; buzilgan fayl chiziqli vaqtda rad etiladi (regex — possessive).
- Model faqat ob'ekt egasiga ko'rinadi (begona — 404); yuklab olish `nosniff` va `no-store` bilan; javobda fayl yo'li yo'q.
- 3D chizma ham inline style'siz — Content-Security-Policy o'zgarmadi.

## 2026-12-02

### Added
- **Qo'shimcha hujjatlar (Faza 8).**
  - Ro'yxatdan o'tishda ixtiyoriy litsenziya: raqami, hujjati (PDF/JPG/PNG ≤ 10 MB) va amal qilish muddati. Raqam va hujjat faqat birga; muddati o'tgan litsenziya qabul qilinmaydi; bir raqam ikki kompaniyada bo'lolmaydi.
  - Ob'ektning ixtiyoriy loyiha chizmalari: bitta PDF, 50 MB gacha.
  - Admin ariza sahifasida litsenziya va chizmalar; yuborilmagan hujjat "yuborilmagan" deb ko'rsatiladi (eski arizalar ham). Muddati o'tgan litsenziya belgilanadi.
  - API: `documents/{license|project}/` yuklab olish; ariza tafsilotida `license_number`, `license_valid_until`, yuborilmagan hujjat havolasi `null` (D20).
- **Kechikish narxi va tavsiyalar (7E).**
  - "Qavatlar" sahifasida kechikish zarari ko'rsatiladi: ishchi kuchi, texnika va jarima alohida, 1 kunga va jami.
  - Ob'ekt narxlari formasi orqali kiritiladi; kiritilmagan narx "noma'lum" deb ko'rsatiladi, $0 emas (D19).
  - "Bugun nima qilish kerak" ro'yxati — 7 ta qoida: kechikish, rejadan orqada qolish, to'xtatilgan qavat, kam material, haftasiga 40 soatdan ortiq ish, bugungi davomat yozilmagan, narxlar kiritilmagan.
  - API: `GET /api/sites/{id}/overview/`, `GET`/`PUT /api/sites/{id}/cost-rates/`.
- **Materiallar (7D).**
  - Ob'ekt materiallari ro'yxati va "keldi / ishlatildi" daftari.
  - Qoldiq daftardan hisoblanadi; "necha kunga yetadi" so'nggi 7 kunlik sarfdan; 3 kundan kam qolsa ogohlantirish.
  - Qoldiq hech bir kunda manfiy bo'lolmaydi, orqa sana bilan yozilganda ham (D18).
- **Ishchilar va davomat (7C).**
  - Kompaniya ishchilari: qo'shish, tahrirlash, arxivlash (o'chirish yo'q).
  - Kunlik davomat varag'i butunligicha saqlanadi; bir ishchi bir kunda faqat bitta ob'ektda belgilanadi.
  - Haftalik hisobot: kuniga 8 soatdan va haftasiga 40 soatdan ortiq ish ajratib ko'rsatiladi.
- **Jadval va prognoz (7B).** Reja muddat bo'yicha qavatlarga teng bo'linadi; birinchi qavat qabul qilingach tugash sanasi prognozi va kechikish kunlari hisoblanadi.
- **Qavatlar (7A).**
  - Ariza tasdiqlanganda ob'ekt qavatlari avtomatik yaratiladi.
  - Qavat holatlari 4D rangda: reja (kulrang), jarayonda (sariq), qabul qilingan (yashil), to'xtatilgan (qizil).
  - Amallar: boshlash, foiz, qabul qilish, to'xtatish, davom ettirish. Pastki qavat qabul qilinmaguncha keyingisi boshlanmaydi.
- **Frontend (Faza F).**
  - Oddiy HTML/CSS/JS, Django `/` manzilida beradi.
  - Sahifalar: kirish; ro'yxatdan o'tish (3 qadam, fayllar bilan); "Mening arizalarim".
  - Admin uchun: arizalar ro'yxati (filtr, qidiruv, sahifalash) va bitta ariza (hujjatlar, sun'iy yo'ldosh tasviri, tasdiqlash / rad etish).
  - Telefonda ishlaydi.
- **O'zbekcha xabarlar (F6.1).** Django, DRF va JWT xato xabarlari hamda model nomlari o'zbekchada.
- **Sun'iy yo'ldosh tasviri (Faza 6).** Admin ariza sahifasida ob'ekt koordinatasi atrofidagi 500 × 500 m hudud tasviri (Esri World Imagery).
- **Admin tekshiruvi (Faza 5).**
  - Arizalar ro'yxati va to'liq ariza.
  - Hujjatlarni yuklab olish.
  - Tasdiqlash yoki sabab bilan rad etish. Kim va qachon qaror qilgani saqlanadi.
- **Kirish (Faza 4).** JWT: login, token yangilash, chiqish, `GET /api/auth/me/`; rollar: platforma admini va kompaniya.
- **Ro'yxatdan o'tish (Faza 3).**
  - Bitta so'rovda kompaniya, birinchi ob'ekt, akkaunt va 3 ta hujjat yuboriladi: davlat ro'yxat guvohnomasi, qurilish ruxsatnomasi, kadastr hujjati.
  - Ariza "tekshiruvda" holatida tushadi.

### Removed
- `LOYIHA_XARITASI.md` — FastAPI'ni bo'lish rejasi eskirgan; o'rnini `docs/` hujjatlari egalladi (0.8).

### Changed
- Vaqt zonasi `Asia/Tashkent`; "bugun" O'zbekiston sanasi bo'yicha olinadi, server UTC'da ishlasa ham (7B.1, D15).

### Security
- **So'rov hajmi chegarasi.** 100 MB dan katta so'rov tanasi o'qilmasdan 413 bilan rad etiladi — katta fayl serverning diskini to'ldira olmaydi (`config/middleware.py`).
- Har kompaniya faqat o'z ma'lumotini ko'radi.
  - Boshqa kompaniya ob'ekti, ishchisi, materiali va narxi har qanday API'da 404 qaytaradi: hatto borligi ham bilinmaydi.
  - Tasdiqlanmagan o'z ob'ekti — 403.
  - Platforma admini kompaniya API'siga kira olmaydi.
- Login 5 ta / daqiqa, ro'yxatdan o'tish 10 ta / soat (IP bo'yicha).
- Chiqishda refresh token serverda bekor qilinadi.
- Ikki admin bir arizaga bir vaqtda qaror qila olmaydi (qator qulfi).
- Hujjatlar faqat admin uchun, tasodifiy nom bilan, ochiq internetdan yopiq saqlanadi.
  - Fayl turi kengaytmadan emas, mazmunidan tekshiriladi; hajmi 10 MB gacha.
- Frontend'da Content-Security-Policy: faqat o'z serverdan skript, inline kod yo'q. Foydalanuvchi matni har doim matn bo'lib chiqadi (XSS himoyasi).

## 2026-12-01

### Added
- Django loyihasi (`backend/`), PostgreSQL ulanishi, pytest-django (Faza 1).
- `accounts` ilovasi: o'z `User` modeli va rol (admin / company), Django admin paneli (Faza 2).
- Loyiha hujjatlari: `docs/PROJECT_OVERVIEW.md`, `ARCHITECTURE.md`, `PROGRESS.md` (Faza 0).

### Security
- Maxfiy kalit va baza paroli kodda emas, `.env` da; `.env` va yuklangan fayllar Git'ga tushmaydi.

## 2026-11-30

### Changed
- **Breaking:** backend FastAPI'da emas, Django + DRF + PostgreSQL'da qayta quriladi. FastAPI MVP (`main.py`, `static/`) namuna sifatida o'zgartirilmasdan saqlanadi.

### Removed
- FastAPI'ni bo'laklarga ajratish uchun boshlangan `backend/` va `frontend/` papkalari (vazifa 0.1).

## 2026-11-10 — 2026-11-24 — FastAPI MVP

Bu davr ishlari FastAPI MVP'ga tegishli; ular Django versiyasiga hali to'liq ko'chirilmagan.

### Added
- **Boshqaruv paneli.**
  - "Oltin uchburchak" formulasi: Δ$ = (Δt_active × C_labor) + (T_idle × R_machinery) + P_penalty.
  - Sahifalar: AI tavsiyalar, ish grafigi va prognoz, ishchilar va charchoq, materiallar, moliya, xavfsizlik va SOS, sozlamalar.
- **3D BIM.** `.ifc` fayldan qavat va elementlarni sanash, 4D rangli 3D model (Three.js), vaqt bo'yicha prognoz slayderi.
- **Qurilmalar.** Zonalar daraxti (`YUN-A-04-BETON`), kamera va BLE teg nomlari; telefon kamerasi sahifasi va QR kod.
- **Qo'shimchalar.** Qurilish maydoni simulyatori, namuna IFC fayllar va ularning generatori, `start.bat`.
- **Testlar.** MVP testlari (`tests/test_arin.py`, 25 ta): formula, chegaraviy qiymatlar, xavfsizlik.
- **Reja.** `LOYIHA_XARITASI.md`: MVP'ni modullarga ajratish rejasi (2026-11-30 da Django'ga o'tish qarori bilan almashtirildi).
