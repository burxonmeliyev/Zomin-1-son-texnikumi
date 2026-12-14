# Raqamli ta'lim resursi (LMS) — Zomin tumani 1-son texnikumi

«Eng yaxshi raqamli ta'lim resurslari» respublika ko'rik-tanlovi uchun tayyorlangan
LMS veb-sayt. Sayt **internetsiz** (fleshkadan) ishlashga mo'ljallangan: Bootstrap,
ikonkalar va shriftlar loyiha ichida lokal saqlanadi, hech qanday CDN ishlatilmaydi.

- **Muallif:** Ostonoqulov O'rol Alisher O'g'li — «Kompyuter tizimlari» moduli o'qituvchisi
- **Modul:** Kompyuter tizimlari (70 akademik soat), prerekvizit: UKM.2
- **Mutaxassislik:** 30610403 — Kompyuter tarmoqlari va IT-servis (kvalifikatsiya: Kompyuter tarmoqlari va IT-servis)
- **Muassasa:** Zomin tumani 1-son texnikumi, Jizzax viloyati
- **Texnologiyalar:** Python 3.12, Django 5.2, Pillow, Bootstrap 5.3.3, Bootstrap Icons 1.11.3
- **Holat:** 1-bosqich (karkas va bosh sahifa) va 2-bosqich (modulli ishchi dastur bazasi) tayyor

---

## Mundarija

1. [Talablar](#1-talablar)
2. [Birinchi marta o'rnatish](#2-birinchi-marta-ornatish)
3. [Har kuni ishga tushirish](#3-har-kuni-ishga-tushirish)
4. [PyCharm'da ishga tushirish](#4-pycharmda-ishga-tushirish)
5. [Admin panel](#5-admin-panel)
6. [Telefonda tekshirish](#6-telefonda-tekshirish)
7. [Loyiha tuzilishi](#7-loyiha-tuzilishi)
8. [Oflayn fayllar (vendor)](#8-oflayn-fayllar-vendor)
9. [Dizayn tizimi](#9-dizayn-tizimi)
10. [Tekshirish ro'yxati](#10-tekshirish-royxati)
11. [Git'ga saqlash](#11-gitga-saqlash)
12. [Ko'p uchraydigan muammolar](#12-kop-uchraydigan-muammolar)
13. [Bosqichlar rejasi](#13-bosqichlar-rejasi)

---

## 1. Talablar

| Dastur | Versiya | Izoh |
|---|---|---|
| Windows | 10 / 11 | |
| Python | 3.12 | python.org dan o'rnatishda **"Add Python to PATH"** belgilansin |
| Git | istalgan | [git-scm.com](https://git-scm.com) yoki GitHub Desktop |
| PyCharm | ixtiyoriy | Community versiyasi yetarli |

Kerakli Python paketlari `requirements.txt` faylida:

```
asgiref==3.13.0
Django==5.2.19
pillow==13.0.0
sqlparse==0.6.1
tzdata==2026.6
```

---

## 2. Birinchi marta o'rnatish

PowerShell'ni oching va quyidagilarni ketma-ket bajaring:

```powershell
# 1. Loyiha papkasiga o'tish
cd "C:\Users\O'rol\Documents\GitHub\Zomin-1-son-texnikumi"

# 2. Virtual muhit yaratish (agar .venv papkasi yo'q bo'lsa)
python -m venv .venv

# 3. Virtual muhitni faollashtirish
.\.venv\Scripts\Activate.ps1

# 4. Paketlarni o'rnatish
pip install -r requirements.txt

# 4a. Muhit sozlamalari (ishlab chiqish rejimi: DJANGO_DEBUG=1). Serverda — "Xavfsizlik" bo'limiga qarang
copy .env.example .env

# 5. Ma'lumotlar bazasini yaratish (boshlang'ich ma'lumotlar avtomatik kiritiladi)
python manage.py migrate

# 5a. To'liq ma'lumotni yuklash (9 ta fan, natija va mavzular, kriteriyalar, glossariy, testlar)
python manage.py loaddata data/boshlangich_malumot.json

# 5b. Ixtiyoriy: sinov uchun namuna guruh, talaba, o'qituvchi va yangiliklar
python manage.py namuna_malumot              # o'chirish: python manage.py namuna_malumot --ochirish

# 6. Admin foydalanuvchi yaratish (login va parolni o'zingiz o'ylab toping)
python manage.py createsuperuser

# 7. Serverni ishga tushirish
python manage.py runserver
```

Brauzerda oching: **http://127.0.0.1:8000**

> **Eslatma:** `migrate` buyrug'i `0002_boshlangich_malumot` data migratsiyasini ham
> bajaradi — muassasa, muallif, fan va tanlov haqidagi boshlang'ich ma'lumotlar
> bazaga o'zi yoziladi. Ularni keyin admin paneldan tahrirlaysiz.

### PowerShell "skript ishga tushirish taqiqlangan" desa

`Activate.ps1` xato bersa, bir marta quyidagini bajaring:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

yoki virtual muhitni faollashtirmasdan to'g'ridan-to'g'ri ishlating:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

---

## 3. Har kuni ishga tushirish

**Bitta harakat:** `ishga_tushirish.bat` ga ikki marta bosing. Sayt ochiladi, `.env` da token bo'lsa bot ham alohida oynada ishga tushadi.

**Boshqa kompyuterga olib borish:** avval shu kompyuterda `fleshkaga_tayyorlash.bat` ni ishga tushiring (`python\` papkasi yaratiladi), keyin loyiha papkasini ko'chiring. U yerda Python o'rnatish shart emas.
Diqqat: `db.sqlite3` va `.env` ham papka bilan ketadi. Bot bir vaqtda faqat bitta kompyuterda ishlasin.

**Eng oson yo'l:** loyiha papkasidagi `ishga_tushirish.bat` fayliga ikki marta bosing.
U bazani tekshiradi, serverni ishga tushiradi va brauzerda saytni ochadi. Fleshkadan ham ishlaydi.
Birinchi marta `.venv` bo'lmasa, uni o'zi yaratib paketlarni o'rnatadi (faqat shu safar internet kerak).

Qo'lda ishga tushirish:

```powershell
cd "C:\Users\O'rol\Documents\GitHub\Zomin-1-son-texnikumi"
.\.venv\Scripts\Activate.ps1
python manage.py runserver
```

Serverni to'xtatish: terminalda **Ctrl + C**.

Model o'zgargandan keyin (keyingi bosqichlarda):

```powershell
python manage.py makemigrations
python manage.py migrate
```

---

## 4. PyCharm'da ishga tushirish

1. **File → Open** → loyiha papkasini tanlang.
2. **File → Settings → Project → Python Interpreter** → ⚙ → **Add Interpreter →
   Existing** → `...\Zomin-1-son-texnikumi\.venv\Scripts\python.exe` ni tanlang.
3. Yuqori o'ngdagi **Add Configuration → + → Python**:
   - **Script path:** `manage.py`
   - **Parameters:** `runserver`
   - **Working directory:** loyiha papkasi
4. Yashil ▶ tugmasini bosing.

(PyCharm Professional bo'lsa, **Django Server** konfiguratsiyasini tanlash mumkin.)

---

## 5. Admin panel

Manzil: **http://127.0.0.1:8000/superadmin/** — `createsuperuser` da kiritilgan login va parol bilan kiring.

**Asosiy sozlamalar → Sayt ma'lumotlari** — bosganda to'g'ridan-to'g'ri tahrirlash
sahifasi ochiladi (bu yozuv yagona: qo'shish va o'chirish taqiqlangan).

| Bo'lim | Maydonlar |
|---|---|
| Ta'lim muassasasi | To'liq nomi, qisqa nomi, logotip, viloyat, tuman, manzil, telefon, email, veb-sayt, Telegram, Google Maps havolasi |
| Muallif | F.I.Sh, lavozimi, rasmi, ish tajribasi (yil), qisqacha ma'lumot |
| Raqamli ta'lim resursi | Fan nomi, ta'lim darajasi, fan turi, nominatsiya, soat hajmi, o'quv yili, qisqacha tavsif, bosh sahifa rasmi |
| Ko'rik-tanlov | Tanlov nomi, yili |

### Albatta to'ldirish kerak bo'lgan maydonlar

Boshlang'ich ma'lumotda quyidagilar bo'sh qoldirilgan — admin paneldan kiriting:

- [ ] Manzil
- [ ] Telefon (masalan: `+998 90 123 45 67`)
- [ ] Elektron pochta
- [ ] Telegram (`@username` yoki `https://t.me/...`)
- [ ] Google Maps havolasi (to'ldirilsa, "Xaritada ko'rish" tugmasi paydo bo'ladi)
- [ ] Ish tajribasi (yil)
- [ ] Nominatsiya
- [ ] Ta'lim yo'nalishi (nomi va kodi)
- [ ] Modul kodi
- [ ] Kredit
- [ ] Korekvizit (agar mavjud bo'lsa)
- [ ] Muallif haqida qisqacha ma'lumot (hozir umumiy matn turibdi)
- [ ] Fan turini tekshiring (hozir: *Maxsus fan*)
- [ ] Logotip va muallif rasmi (kvadrat shaklda)

Rasm yuklanmagan bo'lsa saytda chiroyli zaxira ko'rinadi: muassasa uchun ikonka,
muallif uchun ism bosh harflari (**OO**) yozilgan doira.

Yuklangan rasmlar `media/` papkasiga saqlanadi.

---

## 5a. Modulli ishchi dastur bazasi (2-bosqich)

Natijaga yo'naltirilgan modulli ta'lim dasturi tuzilmasi:

```
Modul (yagona) → O'qitish natijasi (1..5) → Baholash indikatori (1.1, 1.2 ...)
                                              ├── Baholash kriteriyasi (5 / 4 / 3 / 2 baho)
                                              └── Mavzu → Material
Imtihon talablari · Adabiyotlar
```

Admin panelda **"Fan dasturi: mavzular va materiallar"** bo'limi:

| Model | Vazifasi |
|---|---|
| **Modul** | Pasport, soatlar, mazmun va usullar, tuzuvchilar (yagona yozuv) |
| **O'qitish natijalari** | Ichida indikatorlar (inline); indikatorga bosib kriteriyalarga o'tiladi |
| **Baholash indikatorlari** | Ichida 4 ta kriteriya qatori (baho 5/4/3/2 avtomatik qo'yiladi) |
| **Mavzular** | Indikator, tartib, mashg'ulot turi, soat, maqsad, reja, bayon (rich text), nazorat savollari, holati |
| **Materiallar** | Mavzuga biriktirilgan fayl yoki havola: taqdimot, texnologik xarita, video ... |
| **Imtihon talablari, Adabiyotlar** | Modul bo'yicha umumiy ro'yxatlar |

- **Mavzular ro'yxati:** tepada hisobot (jami, tayyor, to'liqlik, materiallar) va turlar bo'yicha
  soatlar Modul pasportiga mosligi — mos kelmasa **qizil ogohlantirish**;
  to'liqlik belgisi: 🔴 <50%, 🟡 50–99%, 🟢 100%; holatni ro'yxatning o'zida o'zgartirish mumkin.
- **Mavzu sahifasi:** materiallar pastda jadval ko'rinishida qo'shiladi; "Tarkibiy qismlar"
  ro'yxati 7 ta qismdan qaysilari borligini ko'rsatadi.
- **To'liqlik 7 qismdan hisoblanadi:** bayon, taqdimot, texnologik xarita, video,
  ko'rgazmali material (plakat / rasm / animatsiya), nazorat savollari, qo'shimcha material.
- **Fayllar** `media/materiallar/<mavzu tartibi>/` ga saqlanadi. Ruxsat etilgan:
  ppt, pptx, pdf, doc, docx, jpg, jpeg, png, gif, svg, mp4, avi, mkv, flv, mov, webm, mp3, wav.
  Material o'chirilsa yoki fayli almashtirilsa, eski fayl diskdan ham o'chadi.
- **Bayon muharriri** oflayn ishlaydi: qalin/kursiv, sarlavhalar, ro'yxatlar, havola, jadval,
  HTML rejimi. Word'dan nusxalangan matn avtomatik tozalanadi.

### Excel'dan import

```powershell
python manage.py dastur_shablon                                                   # data/dastur_shablon.xlsx (bo'sh shablon)
python manage.py import_dastur data/kompyuter_tizimlari_dastur.xlsx --quruq       # tekshirish (bazaga yozmaydi)
python manage.py import_dastur data/kompyuter_tizimlari_dastur.xlsx               # import
```

| Varaq | Ustunlar |
|---|---|
| Modul | Maydon \| Qiymat (ro'yxatlar `;` bilan) |
| Natijalar | № \| O'qitish natijasi |
| Indikatorlar | Kod \| Natija № \| Baholash indikatori |
| Mavzular | Tartib № \| Indikator kodi \| Mashg'ulot turi \| Mavzu nomi \| Soat |
| Kriteriylar | Indikator kodi \| Baho \| Baholash kriteriyasi |
| Imtihon talablari | Turi \| Talab |
| Adabiyotlar | Turi \| Manba |

- Qayta ishga tushirilsa dublikat yaratmaydi: natija — raqam, indikator — kod, mavzu — tartib,
  kriteriya — indikator + baho bo'yicha yangilanadi.
- Mavzularning **bayoni, maqsadi, rejasi, materiallari va holatiga tegmaydi**.
- Imtihon talablari va adabiyotlar fayldagi tartib bo'yicha yangilanadi; faylda yo'qlari o'chiriladi.
- Hammasi bitta tranzaksiyada; oxirida varaqlar bo'yicha jadval va soatlar mosligi chiqadi.
- **Indikator kodi ustunini Excel'da "Matn" formatida saqlang**, aks holda `1.10` → `1.1` bo'lib qoladi.

### Testlar

```powershell
python manage.py test courses
```

---

## 5a-2. Talaba uchun o'quv sahifalari

| Manzil | Ko'rinishi |
|---|---|
| `/dastur/` | "O'qishni boshlash" tugmasi shu yerga olib keladi: 5 ta o'qitish natijasi kartochkada (indikator kodlari, mavzular soni, nazariy / amaliy / mustaqil soatlar) |
| `/dastur/natija/<raqam>/` | Natija: har bir baholash indikatori alohida blokda — nazariy, amaliy va mustaqil ta'lim mavzulari guruhlangan; baholash kriteriyalari (5/4/3/2) ochiladigan jadvalda; chapda natijalar menyusi |
| `/mavzu/<slug>/` | Mavzu: maqsad, reja, bayon, nazorat savollari, materiallar; oldingi / keyingi mavzu |
| `/qidiruv/?q=...` | Sayt bo'yicha qidiruv: mavzular (nomi, maqsad, reja, bayon), glossariy, materiallar, blog |
| `/sitemap.xml` | Qidiruv tizimlari uchun sayt xaritasi (`robots.txt` da ko'rsatilgan) |

### Test sozlamalari (Super admin → Sayt sozlamalari → «Testlar»)

| Sozlama | Standart | Izoh |
|---|---|---|
| Test urinishlari soni | 3 | Bitta mavzu testini necha marta topshirish mumkin; 0 — cheklanmagan |
| Test vaqti (daqiqa) | 0 | Taymer; vaqt tugasa test belgilangan javoblar bilan avtomatik topshiriladi; 0 — cheklanmagan |
| Savol va variantlarni aralashtirish | yoqilgan | Har urinishda tartib boshqacha; sahifa yangilansa tartib va taymer saqlanadi |
| To'g'ri javoblarni ko'rsatish | urinishlar tugagach | «darhol» / «urinishlar tugagach yoki 100%» / «hech qachon» |

To'g'ri javob sahifa kodiga hech qachon chiqarilmaydi: talaba variantining asl raqami yuboriladi va
server tomonida baholanadi. Mehmon mavzu sahifasida savollarni ko'radi, lekin javobsiz; o'qituvchi
va super admin esa to'g'ri variantni belgilangan holda ko'radi. Har urinishga sarflangan vaqt saqlanadi.

Haqiqiy ishchi dastur: `data/kompyuter_tizimlari_dastur.xlsx` (5 natija, 13 indikator, 48 mavzu,
52 kriteriya; nazariy 26, amaliy 44, mustaqil 25 soat). Qayta import:
`python manage.py import_dastur data/kompyuter_tizimlari_dastur.xlsx`.

Mavzu bayoni saqlanganda server tomonida tozalanadi (`courses/sanitize.py`): skriptlar,
`onclick` kabi atributlar va `javascript:` havolalar olib tashlanadi.

---

## 5a-5. Super admin panel (`/superadmin/`) — saytni to'liq boshqarish

**Django admin olib tashlangan** — `/admin/` (va `/admin/...`) manzillari shu panelga yo'naltiriladi.
Faqat super admin kiradi (`createsuperuser` bilan yaratilgan yoki panelda "Super admin" belgilangan);
kirgach avtomatik shu yerga o'tadi. Panel saytdan alohida: chap menyu (yig'iladi), yuqorida global
qidiruv (`/` tugmasi), yorug'/qorong'i rejim, telefonga moslashgan.

| Bo'lim | Imkoniyatlar |
|---|---|
| **Boshqaruv paneli** | Ko'rsatkichlar, dastur tayyorligi (halqalar, soatlar mosligi), tezkor amallar, 14 kunlik ro'yxatdan o'tish grafigi, tizim holati, yangi/oxirgi kirganlar, so'nggi amallar |
| **Foydalanuvchilar** | Rol tablari, qidiruv, filtr, tezkor tugmalar, **ommaviy amal**, qo'shish/tahrir, parolni tiklash, **CSV (Excel) eksport** |
| **Modul pasporti** | Pasport, soatlar, mazmun va usullar, tuzuvchilar |
| **O'quv kontenti** | O'qitish natijalari, baholash indikatorlari (2–5 kriteriyalar bilan), mavzular (boy matn muharriri), materiallar (fayl yuklash), glossariy, mashq va testlar, imtihon talablari, adabiyotlar — har birida **qidiruv, filtr, qo'shish, tahrir, o'chirish (birga o'chadiganlar ko'rsatiladi), ommaviy o'chirish** |
| **Amallar jurnali** | Panelda kim, qachon, nimani qo'shgani / o'zgartirgani / o'chirgani |
| **Qidiruv** | Foydalanuvchilar va butun kontent bo'yicha bitta joydan |
| **Sayt sozlamalari** | Muassasa, logotip, muallif, resurs, mutaxassislik, tanlov; tizim kalitlari |
| **Zaxira nusxa** | Bazani bitta fayl qilib yoki **to'liq zaxira** (baza + `media` papkasi, ZIP) ko'rinishida yuklab olish |

Yangi kontent bo'limi qo'shish: `superadmin/kontent.py` dagi `BOLIMLAR` ro'yxatiga bitta `Bolim(...)`.
Himoya: o'z hisobingizni bloklash/o'chirish va oxirgi super adminni olib tashlash mumkin emas.

---
## 5a-3. O'qituvchi paneli (`/oqituvchi/`)

Tasdiqlangan o'qituvchi (va administrator) dasturni **admin panelga kirmasdan**, sayt ichida boshqaradi.
Kirish: header'dagi ism → **O'qituvchi paneli** yoki kabinetdagi havola.

| Bo'lim | Nima qilinadi |
|---|---|
| **Dastur tuzilmasi** | Natija → indikatorlar daraxti; har birida «+ Indikator», «+ Mavzu» tugmalari; soatlar mosligi; kriteriyasi to'liq bo'lmagan indikatorlar qizil |
| **Modul pasporti** | Pasport, soatlar, mazmun va usullar, tuzuvchilar |
| **O'qitish natijasi** | Qo'shish / tahrirlash / o'chirish; «Saqlash va indikator qo'shish» |
| **Baholash indikatori** | Natija, kod (keyingi kod avtomatik taklif qilinadi), matn va **4 ta kriteriya (5/4/3/2) bitta formada**; «Saqlash va mavzu qo'shish» |
| **Mavzular** | Filtr (natija, tur, holat, qidiruv), to'liqlik ko'rsatkichi, holatni bir bosishda «Tayyor» qilish |
| **Mavzu sahifasi** | Asosiy ma'lumotlar, maqsad, reja, **bayon (rich text muharrir)**, nazorat savollari; **materiallarni yuklash** (fayl yoki havola) va o'chirish; 7 qismli tayyorlik ro'yxati |
| **Imtihon talablari, Adabiyotlar** | Qo'shish, tahrirlash, o'chirish |
| **Excel'dan import** | Faylni yuklash → avval **tekshiruv** (bazaga yozilmaydi) → «Tasdiqlash» → import; bo'sh shablonni yuklab olish |

O'chirishda nima o'chishi oldindan ko'rsatiladi (masalan natija o'chirilsa — indikator va
kriteriyalar o'chadi, mavzular esa saqlanib indikatorsiz qoladi).

---

## 5b. Kirish va ro'yxatdan o'tish (talaba / o'qituvchi)

| Manzil | Vazifasi |
|---|---|
| `/kirish/` | Rolni tanlab (Talaba / O'qituvchi) login va parol bilan kirish |
| `/royxatdan-otish/` | Ro'yxatdan o'tish (`?rol=oqituvchi` — o'qituvchi tanlangan holda ochiladi) |
| `/kabinet/` | Shaxsiy kabinet — rolga qarab talaba yoki o'qituvchi sahifasi |
| `/kabinet/profil/` | Profilni tahrirlash |
| `/kabinet/parol/` | Parolni almashtirish |
| `/chiqish/` | Chiqish (faqat POST, header menyusidagi tugma) |

- **Talaba:** familiya, ism, guruh va kurs majburiy; ro'yxatdan o'tgach darhol kabinetga kiradi.
- **O'qituvchi:** ro'yxatdan o'tishi bilan **avtomatik tasdiqlanadi** va darhol O'qituvchi paneliga
  o'tadi. O'zgartirish: **Super admin → Sayt sozlamalari → Tizim**. Qo'lda tasdiqlash rejimida
  o'qituvchilarni **Super admin → Foydalanuvchilar** da tasdiqlaysiz; huquqni istalgan payt
  "Tasdiqni bekor qilish" bilan yopish mumkin.
- Tasdiqlangan o'qituvchi avtomatik **"O'qituvchilar"** guruhiga qo'shiladi: mavzular, materiallar,
  natijalar, indikatorlar, kriteriyalar, imtihon talablari, adabiyotlar va modulni boshqara oladi;
  foydalanuvchilar va sayt sozlamalariga ruxsat yo'q.
- Noto'g'ri rol tanlansa (masalan talaba "O'qituvchi" bilan kirmoqchi bo'lsa) kirish rad etiladi.
- `createsuperuser` bilan yaratilgan admin "O'qituvchi" rolida kiradi.
- Parolni unutgan foydalanuvchi uchun (internetsiz rejimda pochta yo'q): administrator
  **Super admin → Foydalanuvchilar → Parolni tiklash** orqali yangilaydi yoki `python manage.py changepassword <login>`.

---

## 6. Telefonda tekshirish

### Kompyuter brauzerida (eng oson)

1. Saytni Chrome'da oching → **F12**.
2. **Ctrl + Shift + M** (qurilma rejimi).
3. Yuqoridan qurilmani tanlang: *iPhone SE* (375px), *iPad* (768px) va h.k.
4. Tekshiring: burger tugmasi menyuni ochadi, kartochkalar 1 ustunda, gorizontal skroll yo'q.

### Haqiqiy telefonda (bir Wi-Fi tarmog'ida)

```powershell
python manage.py runserver 0.0.0.0:8000
```

Kompyuter IP manzilini bilish: `ipconfig` → **IPv4 Address** (masalan `192.168.1.15`).
Telefonda oching: `http://192.168.1.15:8000`

> Windows Firewall so'rasa — **Private networks** uchun ruxsat bering.

---

## 7. Loyiha tuzilishi

```
Zomin-1-son-texnikumi/
├── config/                     # Django loyiha sozlamalari
│   ├── settings.py             # til (uz), vaqt (Asia/Tashkent), static, media
│   └── urls.py                 # URL'lar, media (DEBUG), 404 handler
├── core/                       # asosiy ilova
│   ├── models.py               # SaytMalumoti (singleton)
│   ├── admin.py                # admin panel sozlamalari
│   ├── views.py                # bosh sahifa, 404, resurs tarkibi ro'yxati
│   ├── urls.py
│   ├── context_processors.py   # `sayt` obyektini barcha sahifalarga uzatadi
│   └── migrations/
│       ├── 0001_boshlangich.py           # jadval
│       └── 0002_boshlangich_malumot.py   # boshlang'ich ma'lumotlar
├── courses/                    # 2-bosqich: fan dasturi
│   ├── models.py               # Modul, OqitishNatijasi, BaholashIndikatori, BaholashKriteriyasi,
│   │                           # Mavzu, Material, ImtihonTalabi, Adabiyot
│   ├── dastur_excel.py         # Excel varaqlari va maydon nomlari
│   ├── admin.py                # ro'yxat, inline, hisobot, rangli to'liqlik
│   ├── widgets.py              # rich text muharrir
│   ├── statistika.py           # tayyorlik hisoboti (admin + bosh sahifa)
│   ├── signals.py              # eski fayllarni o'chirish
│   ├── utils.py                # o'zbekcha slug, fayl hajmi
│   ├── tests.py
│   ├── static/courses/admin/   # boy_matn.js, boy_matn.css
│   └── management/commands/    # import_dastur.py, dastur_shablon.py
├── data/                       # ishchi dastur Excel fayllari
├── accounts/                   # kirish, ro'yxatdan o'tish, rollar
│   ├── models.py               # Profil (rol: talaba / o'qituvchi)
│   ├── forms.py                # RolliKirishForm, RoyxatForm, ProfilForm, ParolForm
│   ├── views.py, urls.py       # kirish, chiqish, royxat, kabinet, profil, parol
│   ├── permissions.py          # "O'qituvchilar" guruhi huquqlari, rol_kerak dekoratori
│   ├── signals.py              # tasdiqlanganda is_staff + guruh
│   └── tests.py
├── templates/
│   ├── accounts/               # kirish, royxat, kabinet (talaba/o'qituvchi), profil, parol
│   ├── admin/courses/mavzu/change_list.html   # admin hisobot bloki
│   ├── base.html               # umumiy shablon
│   ├── 404.html                # "Sahifa topilmadi"
│   ├── partials/
│   │   ├── header.html
│   │   ├── footer.html
│   │   └── hero_illustration.html   # SVG illyustratsiya
│   └── core/
│       └── home.html           # bosh sahifa
├── static/
│   ├── css/style.css           # dizayn tizimi va animatsiyalar
│   ├── js/main.js              # mavzu, skroll, counter, animatsiyalar
│   ├── img/favicon.svg
│   └── vendor/                 # oflayn kutubxonalar (8-bo'limga qarang)
├── media/                      # yuklangan rasmlar (git'ga kirmaydi)
├── db.sqlite3                  # ma'lumotlar bazasi (git'ga KIRMAYDI — shaxsiy ma'lumotlar)
├── manage.py
├── requirements.txt
├── .gitignore
└── README.md
```

### Muhim fayllar nima qiladi

- **`core/models.py`** — `SaytMalumoti` modeli. `save()` doim `pk=1` ga yozadi,
  `delete()` hech narsa o'chirmaydi, `load()` yagona yozuvni qaytaradi.
- **`core/context_processors.py`** — har bir shablonda `{{ sayt.fan_nomi }}`,
  `{{ sayt.muassasa_nomi }}` kabi o'zgaruvchilar ishlaydi. Shablonlarga hech qanday
  ma'lumot qattiq yozilmagan.
- **`core/views.py`** — statistika (`mavzular_soni`, `video_soni`, `test_soni`,
  `atama_soni`, hozircha `0`) va "Resurs tarkibi" bo'limlari (`RESURS_TARKIBI`).
  Keyingi bosqichlarda `url: '#'` qiymatlari haqiqiy sahifalarga almashtiriladi.
- **`/404/`** — DEBUG rejimida 404 sahifasini ko'rish uchun maxsus manzil.

---

## 8. Oflayn fayllar (vendor)

Barcha fayllar `static/vendor/` ichida allaqachon bor. Qayta yuklab olish kerak
bo'lsa — manbalar:

| Fayl | Manba (yuklab olish havolasi) | Qayerga qo'yiladi |
|---|---|---|
| bootstrap.min.css | https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css | `static/vendor/bootstrap/css/` |
| bootstrap.bundle.min.js | https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js | `static/vendor/bootstrap/js/` |
| bootstrap-icons.min.css | https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css | `static/vendor/bootstrap-icons/` |
| bootstrap-icons.woff2 | https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/fonts/bootstrap-icons.woff2 | `static/vendor/bootstrap-icons/fonts/` |
| bootstrap-icons.woff | https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/fonts/bootstrap-icons.woff | `static/vendor/bootstrap-icons/fonts/` |
| Inter (8 fayl) | `https://cdn.jsdelivr.net/npm/@fontsource/inter@5.1.0/files/inter-{latin\|latin-ext}-{400\|500\|600\|700}-normal.woff2` | `static/vendor/fonts/inter/inter-{latin\|latin-ext}-{vazn}.woff2` |
| Montserrat (8 fayl) | `https://cdn.jsdelivr.net/npm/@fontsource/montserrat@5.1.0/files/montserrat-{latin\|latin-ext}-{400\|500\|600\|700}-normal.woff2` | `static/vendor/fonts/montserrat/montserrat-{latin\|latin-ext}-{vazn}.woff2` |

Shriftlar `static/vendor/fonts/fonts.css` orqali ulanadi. **latin-ext** to'plami
o'zbek harflari (o', g', ʻ, ’) to'g'ri chiqishi uchun kerak.

### Hammasini bitta buyruq bilan qayta yuklash (PowerShell)

```powershell
$v='static\vendor'; $b='https://cdn.jsdelivr.net/npm'
New-Item -ItemType Directory -Force "$v\bootstrap\css","$v\bootstrap\js","$v\bootstrap-icons\fonts","$v\fonts\inter","$v\fonts\montserrat" | Out-Null
Invoke-WebRequest "$b/bootstrap@5.3.3/dist/css/bootstrap.min.css" -OutFile "$v\bootstrap\css\bootstrap.min.css"
Invoke-WebRequest "$b/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js" -OutFile "$v\bootstrap\js\bootstrap.bundle.min.js"
Invoke-WebRequest "$b/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css" -OutFile "$v\bootstrap-icons\bootstrap-icons.min.css"
Invoke-WebRequest "$b/bootstrap-icons@1.11.3/font/fonts/bootstrap-icons.woff2" -OutFile "$v\bootstrap-icons\fonts\bootstrap-icons.woff2"
Invoke-WebRequest "$b/bootstrap-icons@1.11.3/font/fonts/bootstrap-icons.woff" -OutFile "$v\bootstrap-icons\fonts\bootstrap-icons.woff"
foreach($f in 'inter','montserrat'){ foreach($s in 'latin','latin-ext'){ foreach($w in 400,500,600,700){
  Invoke-WebRequest "$b/@fontsource/$f@5.1.0/files/$f-$s-$w-normal.woff2" -OutFile "$v\fonts\$f\$f-$s-$w.woff2" }}}
```

---

## 9. Dizayn tizimi

Sayt **LMS platforma** ko'rinishida: chapda yon menyu (`templates/partials/sidebar.html`, katta ekranda
yig'iladi — tanlov `localStorage` dagi `rtr-rail` kalitida), tepada qidiruvli panel (`partials/header.html`,
`/` tugmasi qidiruvga o'tkazadi), bosh sahifa — kurs dashboard'i (kurs banneri, KPI kartochkalar,
o'qitish natijalari ro'yxati, o'ng ustunda vidjetlar).

Ranglar `static/css/style.css` dagi **32-bo'lim** (tokenlar va umumiy komponentlar) `:root` ichida CSS o'zgaruvchilari
sifatida; karkas va dashboard stillari **33-bo'lim (LMS platforma qatlami)** da.

| Nomi | Yorug' rejim | Qorong'i rejim |
|---|---|---|
| Asosiy (kobalt) | `#1E4BD2`, to'q `#1739A8` | `#7EA2FF` |
| Ink bloklar | `#0B1B34` | `#18264A` |
| Urg'u (quyosh) | `#FFC83D` (faqat to'q fonda va bezakda) | `#FFC83D` |
| Tasdiq (yashil) | `#1F9D6B` | `#4CC795` |
| Fon / ikkinchi fon | `#FFFFFF` / `#F3F6FB` | `#0A1120` / `#0F1729` |
| Kartochka | `#FFFFFF` | `#131D33` |
| Matn / ikkinchi matn | `#0B1B34` / `#52607A` | `#E8ECF5` / `#9BA7BF` |

- Burchaklar: bento plitka 24px, kartochka 18px, tugmalar to'liq yumaloq (pill)
- Yorliqlar oddiy yozuvda (katta harflarsiz); bo'lim yorlig'i oldida qisqa sariq chiziq
- Logotip: `static/img/logo.svg`; favicon: `favicon.svg`, `favicon-32.png`, `favicon.ico`, `apple-touch-icon.png`, katta nusxa `logo-512.png`
- Diagramma ranglari (`courses/statistika.py`): nazariy `#2F5D8C`, amaliy `#3E8063`, laboratoriya `#6C7A96`,
  ishlab chiqarish `#9E3B47`, mustaqil `#C29A45`
- Shriftlar: sarlavhalar **Montserrat 700**, matn **Inter 400–700** (lokal, `static/vendor/fonts/`)
- Breakpoint'lar: 576 / 768 / 992 / 1200 px (mobile-first)
- Yorug'/qorong'i rejim: header'dagi 🌙/☀ tugmasi, `[data-theme="dark"]`, tanlov
  `localStorage` (`rtr-theme` kaliti) da saqlanadi; birinchi kirishda tizim sozlamasi olinadi

### Animatsiyalar (`static/js/main.js`, tashqi kutubxonasiz)

| Animatsiya | Qanday ishlatiladi |
|---|---|
| Kurs banneri | gradient foni sekin harakatlanadi, ikonkalar (`.float-chip`) suzadi, tayyorlik halqasi to'ladi |
| Sahifa kirishi | `main` yumshoq paydo bo'ladi; banner elementlari `.enter` ichida `--d` tartibida chiqadi |
| Kursor yorug'ligi | `.spot` klassli kartochkalarda kursor ortidan yumshoq yorug'lik yuradi |
| Hero ketma-ket paydo bo'lishi | `.hero-anim` ichidagi elementlarga `style="--d:0"`, `--d:1` ... |
| Skroll animatsiyasi | `data-animate="fade-up"`, `"fade-left"` yoki `"zoom"` atributi; kechikish: `style="--delay:.2s"` |
| Hisoblagich (counter) | `<span data-count="25">25</span>` |
| Kartochka hover | `.rtr-card .rtr-card--hover` klasslari, ikonka uchun `.icon-box` |
| Progress va donut | `data-animate` ichidagi `.progress-rtr-fill`, `.donut-seg`, `.load-bar` ko'ringanda to'ladi |

`prefers-reduced-motion: reduce` yoqilgan qurilmalarda barcha animatsiyalar o'chadi.

---

## 10. Tekshirish ro'yxati

### http://127.0.0.1:8000

- [ ] Brauzer yorlig'ida: *Kompyuter tizimlari — Zomin 1-son texnikumi*
- [ ] Hero matni va tugmalari ketma-ket paydo bo'ladi, fonda rangli doiralar sekin suzadi
- [ ] O'ng tomonda SVG illyustratsiya (monitor, kitob, suzuvchi ikonkalar)
- [ ] "Resurs tarkibi" tugmasi sahifa ichida silliq pastga tushiradi
- [ ] 4 ta statistika kartochkasi (hozircha 0)
- [ ] "Resurs haqida", 7 ta tarkib kartochkasi, 3 qadam, muallif, muassasa bo'limlari
- [ ] Kartochka ustiga sichqoncha kelganda ko'tariladi, ikonka aylanadi
- [ ] Pastga tushganda header xiralashadi va kichrayadi, "Yuqoriga" tugmasi chiqadi
- [ ] 🌙 tugmasi qorong'i rejimni yoqadi; F5 bosilganda ham saqlanib qoladi
- [ ] Footer'da tanlov nomi va joriy yil (©)
- [ ] http://127.0.0.1:8000/404/ — 404 sahifasi shu dizaynda

### http://127.0.0.1:8000/superadmin/

- [ ] http://127.0.0.1:8000/admin/ ochilganda super admin paneliga o'tadi
- [ ] Chap menyuda barcha bo'limlar va sonlar; menyu yig'iladi, telefonda chetdan chiqadi
- [ ] Har bir kontent bo'limida qidiruv, filtr, qo'shish, tahrir va o'chirish ishlaydi
- [ ] "Sayt sozlamalari" da logotip yuklansa — header, footer, favicon va muassasa bo'limida ko'rinadi
- [ ] "Amallar jurnali" da qilingan o'zgarishlar ko'rinadi

### Oflayn tekshiruv

- [ ] Internetni o'chiring → sahifani yangilang → dizayn, ikonkalar va shriftlar joyida

---

## 11. Git'ga saqlash

```powershell
git add .
git commit -m "1-bosqich: loyiha karkasi va bosh sahifa"
git push
```

`.gitignore` bo'yicha git'ga **kirmaydi**: `.venv/`, `__pycache__/`, `media/`,
`staticfiles/`, `.idea/`, `.env`, `.secret_key`, `logs/` va **`db.sqlite3`** (unda foydalanuvchilar,
parol xeshlari, telefon va email bor). O'quv dasturi shaxsiy ma'lumotlarsiz `data/boshlangich_malumot.json`
faylida saqlanadi; yangi klonda `ishga_tushirish.bat` uni o'zi yuklaydi.

Dastur (mavzular, natijalar) o'zgargandan keyin bu faylni yangilash uchun **Zaxira nusxa** emas, quyidagi
buyruq ishlatiladi — u telefon, email va rasmlarni avtomatik bo'shatadi:

```powershell
python manage.py boshlangich_eksport
```

> Agar `git` buyrug'i topilmasa — Git for Windows'ni o'rnating yoki GitHub Desktop
> orqali commit qiling.

---

## 12. Ko'p uchraydigan muammolar

| Muammo | Yechim |
|---|---|
| `python` topilmadi | Python'ni qayta o'rnating, "Add Python to PATH" ni belgilang |
| `Activate.ps1` ishlamaydi | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `No module named django` | Virtual muhit faol emas: `.\.venv\Scripts\Activate.ps1` |
| `no such table: core_saytmalumoti` | `python manage.py migrate` |
| Port 8000 band | `python manage.py runserver 8001` |
| Rasmlar ko'rinmaydi | `DEBUG = True` ekanini va rasm `media/` da borligini tekshiring |
| Dizayn buzuq / ikonkalar yo'q | `static/vendor/` fayllarini tekshiring (8-bo'lim), brauzerda Ctrl+F5 |
| Telefondan ochilmaydi | `runserver 0.0.0.0:8000`, bir Wi-Fi, Firewall ruxsati |
| Admin parolni unutdim | `python manage.py changepassword <login>` |

---

## 13. Bosqichlar rejasi

| № | Bosqich | Holat |
|---|---|---|
| 1 | Loyiha karkasi va bosh sahifa | ✅ Tayyor |
| 2 | Modulli ishchi dastur bazasi (natijalar, indikatorlar, mavzular, Excel import) | ✅ Tayyor |
| 3 | Taqdimot materiallari (yuklash, mavzu sahifasida ko'rish) | ✅ Kod tayyor, kontent to'ldirilmoqda |
| 4 | Ta'lim texnologiyalari (texnologik xarita, o'qitish modeli) | ✅ Kod tayyor, kontent to'ldirilmoqda |
| 5 | Glossariy (mavzu bo'limi) | ✅ Kod tayyor, kontent to'ldirilmoqda |
| 6 | Media materiallar (mavzu bo'limi) | ✅ Kod tayyor, kontent to'ldirilmoqda |
| 7 | Baholash vositalari (testlar: urinish cheklovi, aralashtirish, taymer; topshiriqlar va baholash) | ✅ Tayyor |
| 8 | Vizual-didaktik resurslar va oflayn yig'ish (`ishga_tushirish.bat`) | ✅ Kod tayyor, kontent to'ldirilmoqda |

Menyu, footer va bosh sahifa kartochkalaridagi barcha havolalar tegishli sahifalarga ulangan.
Asosiy qolgan ish — **kontent**: 48 ta mavzuning bayoni, materiallari, glossariy atamalari va test savollari.

---

## 13a. Mualliflik huquqini himoya qilish

Loyiha boshqa kompyuterga lokal ko'chirilganda muallifni o'zgartirib, loyihani
o'zlashtirib olishning oldini olish uchun quyidagilar qo'yilgan:

| Chora | Qayerda | Nima beradi |
|---|---|---|
| **Koddan keladigan muallif** | `config/settings.py` → `MUALLIFLIK` | Footer va sayt muallif/dasturchi ismini admin paneldan EMAS, faqat shu koddan oladi. O'zgartirish uchun kodga kirish kerak |
| **LICENSE fayli** | `LICENSE` | Rasmiy foydalanish shartlari; sudda "bilmasdim" uzrini yo'q qiladi |
| **Mualliflik sarlavhasi** | muhim `.py` fayllar boshida | Har bir nusxada muallif ko'rinadi |
| **Yashirin belgi (watermark)** | `ZMN-1STX-LMS-OOA-MBI-2027` | O'zlashtirilgan nusxani isbotlash uchun noyob iz |
| **Butunlik nazorati** | `core/apps.py` → `ready()` | Muallif o'zgartirilsa `logs/` ga ogohlantirish yoziladi (dasturni to'xtatmaydi) |

> **Muhim:** to'liq manba kod birovning qo'lida bo'lsa, o'zgartirishni texnik jihatdan
> 100% to'sib bo'lmaydi. Eng kuchli himoya — **huquqiy**: dastur yaratilgan paytdan
> mualliflik huquqi avtomatik himoyalanadi (O'zR "Mualliflik huquqi..." qonuni), GitHub
> commit tarixi sana va muallifni muhrlaydi, qo'shimcha ravishda EHM dasturini Intellektual
> mulk agentligida ro'yxatdan o'tkazib guvohnoma olish mumkin.

### Kompilyatsiya qilingan (.pyc) nusxa — fleshka uchun

Boshqa kompyuterga kodni **o'qib/o'zgartirib bo'lmaydigan** holda berish uchun:

```
1. ishga_tushirish.bat        (bir marta — .venv va paketlar)
2. fleshkaga_tayyorlash.bat   (ko'chma python\ papkasi qo'shiladi)
3. pyc_tarqatish.bat          (_tarqatish\ papkasi tayyorlanadi)
```

`pyc_tarqatish.bat` (yoki `python\python.exe -s tarqatish_tayyorlash.py`) loyihaning
**asl kodiga tegmaydi**, alohida `_tarqatish\` papkasiga nusxa oladi va undagi barcha
Python kodini `.pyc` (bayt-kod) ga aylantirib, `.py` manbalarni o'chiradi. Shu `_tarqatish\`
papkasini fleshkaga ko'chiring — unda `ishga_tushirish.bat` odatdagidek ishlaydi.

- Nusxada **`config/settings.py`, modellar va butun loyiha mantig'i** faqat `.pyc` holida —
  matn muharririda ochib bo'lmaydi. Mualliflik ma'lumoti (`MUALLIFLIK`) ham shu yerda.
- `manage.py`, `config/wsgi.py`, `config/asgi.py` — standart ishga tushirish fayllari, manba
  qoladi (maxfiyligi yo'q).
- Shablon (`.html`), stil (`.css`), skript (`.js`) va data fayllari o'qiladigan qoladi —
  ularda loyiha mantig'i yo'q.
- Shaxsiy ma'lumotlar **ko'chirilmaydi**: `db.sqlite3` va `.env` nusxaga qo'shilmaydi; yangi
  kompyuterda birinchi ishga tushirishda yangi baza yaratiladi.
- **Muhim:** `.pyc` kompilyatsiya qilgan Python versiyasiga (3.12) bog'liq, shuning uchun skript
  loyiha ichidagi `python\` bilan ishlaydi — fleshkadagi Python bilan mos keladi. Tajribali odam
  `.pyc` ni qaytara oladi, lekin oddiy foydalanuvchi uchun bu jiddiy to'siq.

---

## 14. Xavfsizlik va serverga joylash

### Loyihadagi himoya choralari

| Xavf | Himoya | Qayerda |
|------|--------|---------|
| Maxfiy kalit oshkor bo'lishi | `SECRET_KEY` kodda emas: `DJANGO_SECRET_KEY` yoki avtomatik `.secret_key` (git'ga tushmaydi) | `config/settings.py` |
| DEBUG serverda yoqilib qolishi | Standart — **o'chiq**; faqat `.env` da `DJANGO_DEBUG=1` | `.env` |
| XSS (skript joylash) | Shablonlarda avtomatik ekranlash; HTML matnlar server tomonida tozalanadi; **Content-Security-Policy** — inline skript faqat har so'rovda yangi `nonce` bilan; `onclick=` kabi atributlar yo'q | `core/xavfsizlik.py`, `courses/sanitize.py`, `static/js/amallar.js` |
| Zararli fayl yuklash | Kengaytmalar ro'yxati (SVG taqiqlangan), hajm cheklovi; `/media/` fayllariga `sandbox` CSP va `nosniff`; talabalar javoblari faqat ruxsat tekshiradigan view orqali | `courses/models.py`, `talaba/models.py` |
| Parolni tanlash (brute-force) | 5 xato urinish (login + IP) yoki 20 xato (IP) → 15 daqiqa blok; ro'yxatdan o'tish — IP dan soatiga 5 ta | `core/xavfsizlik.py`, `accounts/forms.py` |
| CSRF | Barcha POST formalar tokenli; chiqish va holat o'zgartirish faqat POST; `SameSite=Lax` cookie | Django + `CSRF_FAILURE_VIEW` |
| Clickjacking | `X-Frame-Options: DENY`, `frame-ancestors 'none'` | `config/settings.py` |
| Open redirect | `?next=` / `?keyingi=` faqat sayt ichidagi manzil (`/\evil.com` kabi aylanmalar ham) | `core.xavfsizlik.xavfsiz_yol` |
| Trafik tinglash | HTTPS majburiy, HSTS (1 yil), `Secure` cookie'lar | `DJANGO_DEBUG=0` bo'lganda avtomatik |
| Ruxsatsiz kirish | Har bir panel view'i rol/ruxsat dekoratori bilan; admin — faqat berilgan ruxsatlar | `panel/decorators.py`, `superadmin/decorators.py` |
| Shaxsiy sahifalar keshlanishi | Kirgan foydalanuvchiga `Cache-Control: private, no-store` | `core/xavfsizlik.py` |
| Qidiruv tizimlari | `robots.txt` — panellar va kabinet indekslanmaydi | `/robots.txt` |
| Telegram bot maxfiyligi | Token, webhook secret va maxfiy yo'l faqat `.env` da; webhook `hmac.compare_digest` bilan tekshiriladi; chat identifikatori shaxsiy ma'lumot sifatida saqlanadi va foydalanuvchi uni kabinetdan o'chira oladi; token/chat_id jurnalga tushmaydi | `telegram_bot/` |

Muvaffaqiyatsiz kirishlar, bloklar va CSRF rad etishlari `logs/xavfsizlik.log` ga yoziladi.

Testlar: `python manage.py test core.tests_xavfsizlik`

### Serverga joylash (Ubuntu + nginx + gunicorn)

Tayyor fayllar `deploy/` papkasida: `nginx.conf.example`, `texnikum.service` (systemd), `gunicorn.conf.py`,
`env.production.example`, `deploy.sh` (o'rnatish/yangilash), `backup.sh` (zaxira).

1. Serverda: `sudo adduser --system --group texnikum`, loyihani `/srv/texnikum` ga `git clone` qiling,
   `sudo chown -R texnikum:texnikum /srv/texnikum`. `sudo apt install python3-venv nginx certbot python3-certbot-nginx`.
2. `cp deploy/env.production.example .env` va to'ldiring: `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`,
   `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_BEHIND_PROXY=1`, `DJANGO_DEBUG=0`. `chmod 600 .env`.
3. `bash deploy/deploy.sh` — paketlar, migratsiya, collectstatic, tarjimalar va `check --deploy` (faqat ixtiyoriy
   HSTS preload ogohlantirishi qolishi kerak).
4. `sudo cp deploy/texnikum.service /etc/systemd/system/ && sudo systemctl enable --now texnikum`.
5. nginx: `deploy/nginx.conf.example` ni `/etc/nginx/sites-available/` ga nusxalab, domen/yo'llarni almashtiring,
   `sudo certbot --nginx -d texnikum.uz -d www.texnikum.uz` (HTTPS sertifikat), `sudo nginx -t && sudo systemctl reload nginx`.
6. Firewall: `sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw enable` (8000-port tashqariga ochilmaydi).
7. Zaxira: `crontab -e` → `0 3 * * * /srv/texnikum/deploy/backup.sh` (baza + media, 7 kun). Nusxani serverdan
   tashqarida ham saqlang. Qo'shimcha: super admin → Zaxira nusxa.
8. Birinchi super admin: `python manage.py createsuperuser` (yoki saytdagi mavjud jarayon bo'yicha) va **parolni darhol almashtiring**.
9. Yangilash: `git pull && bash deploy/deploy.sh`.

### Telegram bot (ixtiyoriy)

`telegram_bot` ilovasi: ommaga ochiq ma'lumot beradi (`/fanlar`, `/oqituvchilar`, `/aloqa`) va ulangan foydalanuvchilarga
bildirishnoma yuboradi (yangi mavzu/material, topshiriq bahosi, test natijasi; o'qituvchiga — talaba topshiriq yuborgani).
**`TELEGRAM_BOT_TOKEN` bo'sh bo'lsa bot butunlay o'chiq** — sayt odatdagidek ishlaydi.

Sozlamalar (`.env`, namuna: `.env.example`, `deploy/env.production.example`):

| O'zgaruvchi | Ma'nosi |
|-------------|---------|
| `TELEGRAM_BOT_TOKEN` | @BotFather bergan token (maxfiy) |
| `TELEGRAM_WEBHOOK_SECRET` | Webhook sarlavhasi uchun maxfiy qator (`A-Z a-z 0-9 _ -`) |
| `TELEGRAM_WEBHOOK_PATH` | Webhook manzilidagi tasodifiy qism: `/telegram/webhook/<shu>/` (kamida 16 belgi) |
| `TELEGRAM_BOT_USERNAME` | Bot nomi (kabinetdagi `t.me` havolasi uchun) |
| `TELEGRAM_ADMIN_PAROL` | Botdagi `/burxon` admin paneli paroli (maxfiy) |
| `SAYT_URL` | Bildirishnoma havolalari va webhook uchun sayt manzili (`https://...`) |

Tasodifiy qiymat: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

**Maxfiylik haqida:**
- Token va secret kodda ham, jurnalda ham, xabarlarda ham chiqmaydi; webhook yo'li maxfiy, sarlavha `hmac.compare_digest` bilan tekshiriladi.
- Hisobni ulash bir martalik kod bilan (10 daqiqa; bazada faqat HMAC-hash). **Bot parol so'ramaydi.**
- `chat_id` shaxsiy ma'lumot sifatida ko'riladi: jurnalda va super admin ro'yxatida ko'rsatilmaydi; foydalanuvchi kabinetdagi
  «Telegramni ulash» → «Uzish» orqali (yoki botda `/uzish`) uni o'chiradi. Bot bloklangan bo'lsa hisob avtomatik uziladi.
- Bog'lanmagan foydalanuvchiga faqat saytda ommaga ochiq ma'lumot beriladi (baho va shaxsiy ma'lumotlar — yo'q).

Boshqaruv buyruqlari: `python manage.py telegram_webhook o'rnat|o'chir|holat`, `python manage.py telegram_sinov <chat_id>`.
Super admin → «Telegram bot»: holat, so'nggi xatolar va hammaga e'lon (tasdiq va 5 daqiqalik cheklov bilan).

**Tugmali menyu.** Bot pastda doimiy tugmalar ko'rsatadi; ulangan talabaga «Hisobim», «Baholarim», «Test natijalari»,
o'qituvchiga «Tekshiriladiganlar». Yangi ro'yxatdan o'tgan foydalanuvchi saytda darhol «Telegramni ulash» sahifasiga
yo'naltiriladi, ulanmaganlarga kabinetda eslatma chiqadi.

**Botdagi admin panel.** Botga `/burxon` yuboring va `.env` dagi `TELEGRAM_ADMIN_PAROL` ni kiriting (bo'sh bo'lsa panel
o'chiq). Imkoniyatlar: statistika, e'lon yuborish, foydalanuvchilar ro'yxati va qidiruv (shaxsiy xabar, bloklash,
hisobni uzish), bildirishnoma turlarini yoqish/o'chirish, salomlashuv matni, texnik ishlar rejimi, xatolar jurnali,
bot holati. Himoya: parol xabari darhol o'chiriladi, 5 xato urinish → 30 daqiqa blok (yangi chatlardan hammasi bo'lib
sutkasiga 30 ta), sessiya 2 soat harakatsizlikdan keyin (ko'pi bilan 12 soatda) va parol o'zgarganda tugaydi. Qisqa parol o'rniga uzunroq parol qo'yish tavsiya etiladi.
Testlar: `python manage.py test telegram_bot` (tarmoqqa chiqmaydi).

#### Botni serverga ulash (qadamlar)

1. Telegram'da **@BotFather** → `/newbot` → nom va `..._bot` username → **token** oling.
2. Serverdagi `.env` ga yozing: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `TELEGRAM_WEBHOOK_PATH`,
   `TELEGRAM_BOT_USERNAME`, `SAYT_URL=https://texnikum.uz`. `chmod 600 .env`.
3. `bash deploy/deploy.sh` (migratsiya va sozlamalar tekshiruvi), `sudo systemctl restart texnikum`.
4. `.venv/bin/python manage.py telegram_webhook o'rnat` — Telegram'ga manzil va secret yuboriladi;
   `telegram_webhook holat` bilan tekshiring (xato bo'lsa «So'nggi xato» chiqadi).
5. nginx: `deploy/nginx.conf.example` dagi `location /telegram/webhook/` va `geo`/`limit_req_zone zone=telegram`
   bloklarini qo'shing (Telegram IP diapazonlaridan cheklovsiz, boshqalardan 30 so'rov/daqiqa).
   Telegram faqat HTTPS (443) ga yuboradi va sertifikat ishonchli bo'lishi kerak; `DJANGO_BEHIND_PROXY=1` bo'lsa
   `SECURE_SSL_REDIRECT` webhookka halaqit bermaydi.
6. Botga `/start` yuboring; kabinetda «Telegramni ulash» orqali hisobni ulang. Sinov: `python manage.py telegram_sinov <chat_id>`.
7. «/» buyruqlar menyusi `telegram_webhook o'rnat` da avtomatik o'rnatiladi.

> **Diqqat:** `db.sqlite3` git'ga kirmaydi (`.gitignore`). Serverdagi bazani git'ga qo'shmang va zaxira
> nusxalarni (`rtr_zaxira_*.sqlite3`, `rtr_toliq_zaxira_*.zip`) faqat xavfsiz joyda saqlang.
