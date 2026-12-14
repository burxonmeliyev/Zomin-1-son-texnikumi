# =============================================================================
#  Raqamli ta'lim resursi — LMS platforma
#  © 2026-2027 Ostonoqulov O'rol Alisher o'g'li (muallif)
#  © 2026-2027 Meliyev Burxon Ilxomovich (dasturchi)
#  Zomin tumani 1-son texnikumi. Barcha huquqlar himoyalangan.
#  Watermark: ZMN-1STX-LMS-OOA-MBI-2027
# =============================================================================
"""
Tarqatish uchun kompilyatsiya qilingan nusxa tayyorlaydi.

Nima qiladi:
  * loyihani `_tarqatish/` papkasiga nusxalaydi (asl kodga TEGMAYDI);
  * barcha Python kodini `.pyc` (bayt-kod) ga aylantiradi va `.py` manbalarni o'chiradi;
  * natijada boshqa kompyuterda kodni oddiy matn muharririda ochib o'qib / o'zgartirib
    bo'lmaydi (shu jumladan mualliflik ma'lumoti, config/settings.py, modellar).

Nimalar TEGILMAYDI (o'qiladigan qoladi, chunki ularda loyiha mantig'i yo'q):
  * shablonlar (.html), stillar (.css), skriptlar (.js), rasmlar, data (.json/.xlsx);
  * ko'chma Python (python\\) va kutubxonalar (site-packages) — o'zgarmas holda ko'chiriladi;
  * manage.py, config/wsgi.py, config/asgi.py — standart ishga tushirish fayllari (maxfiylik yo'q).

DIQQAT:
  * `.pyc` fayllar KOMPILYATSIYA QILGAN Python versiyasiga bog'liq. Shuning uchun bu skript
    loyiha ichidagi ko'chma `python\\` (bo'lmasa `.venv`) bilan ishga tushirilishi SHART —
    shunda bayt-kod fleshkadagi Python bilan mos keladi.
  * `.pyc` ni tajribali odam qaytara oladi (dekompilyatsiya), lekin oddiy foydalanuvchi uchun
    bu jiddiy to'siq. To'liq himoya — huquqiy (LICENSE, mualliflik huquqi, GitHub tarixi).
  * Shaxsiy ma'lumotlar ko'chirilmaydi: `db.sqlite3` (foydalanuvchilar, parollar) va `.env`
    (bot tokeni) nusxaga QO'SHILMAYDI — yangi kompyuterda ishga_tushirish.bat yangi baza yaratadi.

Ishlatish:
    python\\python.exe -s tarqatish_tayyorlash.py
yoki qulayroq:  pyc_tarqatish.bat
"""

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

ILDIZ = Path(__file__).resolve().parent
CHIQISH = ILDIZ / '_tarqatish'

# Nusxaga QO'SHILMAYDIGAN yuqori darajadagi papka/fayllar
TASHLAB_KETILADI = {
    '.git', '.github', '.venv', '_tarqatish', '__pycache__', '.idea', '.vscode',
    'node_modules', 'logs', 'staticfiles', 'media',
    'db.sqlite3', '.env', '.secret_key',
    'tarqatish_tayyorlash.py', 'pyc_tarqatish.bat',
    'Taqdimot materiallari',
}
# Shu nomdagi fayllar har qanday papkada o'tkazib yuboriladi
TASHLAB_KETILADI_FAYL = {'.DS_Store', 'Thumbs.db'}

# .py bo'lsa ham MANBA holida qoldiriladigan fayllar (standart, maxfiyligi yo'q)
MANBA_QOLSIN = {
    ILDIZ / 'manage.py',
    ILDIZ / 'config' / 'wsgi.py',
    ILDIZ / 'config' / 'asgi.py',
}

# Kodi .pyc ga aylantirilmaydigan papkalar (loyiha mantig'i emas)
KOD_EMAS_PAPKA = {'python'}


def _nusxa_filtri(papka, nomlar):
    """shutil.copytree uchun: tashlab ketiladigan nomlar."""
    tashla = []
    p = Path(papka)
    for nom in nomlar:
        if nom in TASHLAB_KETILADI_FAYL:
            tashla.append(nom)
            continue
        # faqat yuqori daraja (ildiz) uchun TASHLAB_KETILADI ro'yxati
        if p == ILDIZ and nom in TASHLAB_KETILADI:
            tashla.append(nom)
            continue
        if nom == '__pycache__':
            tashla.append(nom)
    return tashla


def nusxala():
    if CHIQISH.exists():
        print('Eski _tarqatish papkasi o\'chirilmoqda...')
        shutil.rmtree(CHIQISH)
    print('Loyiha _tarqatish papkasiga nusxalanmoqda...')
    shutil.copytree(ILDIZ, CHIQISH, ignore=_nusxa_filtri)


def kompilyatsiya():
    """Chiqishdagi .py fayllarni .pyc ga aylantiradi va manbalarni o'chiradi."""
    print('Python kodi .pyc ga aylantirilmoqda...')
    # python\\ (interpretator) ichidagi kodga tegmaymiz
    kod_emas = [str(CHIQISH / p) for p in KOD_EMAS_PAPKA]

    def kod_papkami(yol):
        return not any(str(yol).startswith(k) for k in kod_emas)

    xato = []
    for py in CHIQISH.rglob('*.py'):
        if not kod_papkami(py):
            continue
        # manage.py / wsgi.py / asgi.py — manba qoladi (nusbasidagi mos yo'l)
        nisbiy = py.relative_to(CHIQISH)
        if (ILDIZ / nisbiy) in MANBA_QOLSIN:
            continue
        pyc = py.with_suffix('.pyc')
        try:
            # -b uslub: .pyc faylni .py yonida (module.pyc) yozadi, __pycache__ ga emas
            py_compile.compile(str(py), cfile=str(pyc), doraise=True, optimize=0)
        except py_compile.PyCompileError as e:
            xato.append(str(nisbiy))
            print('  XATO:', nisbiy, e)
            continue
        py.unlink()  # manbani o'chiramiz — endi .pyc dan yuklanadi

    # qolib ketgan __pycache__ larni tozalaymiz
    for p in CHIQISH.rglob('__pycache__'):
        if kod_papkami(p):
            shutil.rmtree(p, ignore_errors=True)

    if xato:
        print('\nBa\'zi fayllar kompilyatsiya qilinmadi:', ', '.join(xato))
        return False
    return True


def tekshir():
    """Kompilyatsiyadan keyin nusxa ishlashini tekshiradi."""
    py = CHIQISH / 'python' / 'python.exe'
    if not py.exists():
        print('\nOGOHLANTIRISH: _tarqatish\\python\\ topilmadi. Avval fleshkaga_tayyorlash.bat ni\n'
              'ishga tushiring (ko\'chma Python qo\'shiladi), keyin shu skriptni qayta bajaring.')
        return False
    print('Nusxa tekshirilmoqda (manage.py check)...')
    natija = subprocess.run([str(py), '-s', 'manage.py', 'check'], cwd=str(CHIQISH))
    return natija.returncode == 0


def tozala():
    """Tekshiruv paytida avtomatik yaratilgan vaqtinchalik fayllarni o'chiradi."""
    for nom in ('.secret_key', 'db.sqlite3'):
        (CHIQISH / nom).unlink(missing_ok=True)
    for papka in ('logs', 'staticfiles'):
        shutil.rmtree(CHIQISH / papka, ignore_errors=True)
    for p in CHIQISH.rglob('__pycache__'):
        if not str(p).startswith(str(CHIQISH / 'python')):
            shutil.rmtree(p, ignore_errors=True)


def main():
    if not (sys.version_info.major == 3 and sys.version_info.minor == 12):
        print(f'OGOHLANTIRISH: joriy Python {sys.version_info.major}.{sys.version_info.minor}. '
              'Fleshkadagi ko\'chma Python 3.12 bo\'lsa, bu skriptni ham python\\python.exe bilan '
              'ishga tushiring, aks holda .pyc mos kelmaydi.')
    nusxala()
    ok = kompilyatsiya()
    print('\nKompilyatsiya tugadi.' if ok else '\nKompilyatsiya qisman bajarildi (yuqoridagi xatolar).')
    tekshir()
    tozala()
    print('\nTayyor. Tarqatiladigan papka:', CHIQISH)
    print('Endi shu _tarqatish papkasini butunligicha fleshkaga ko\'chiring.')
    print('Unda .py manbalar yo\'q — foydalanuvchi kodni o\'qiy/o\'zgartira olmaydi.')
    print('Ishga tushirish: _tarqatish ichidagi ishga_tushirish.bat')


if __name__ == '__main__':
    main()
