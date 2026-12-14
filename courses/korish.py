"""
Ofis fayllarini (PPTX, DOCX...) sayt ichida ko'rsatish: PDF ga aylantirib, <iframe> da ochiladi.

Aylantirish usullari (birinchi ishlagani olinadi, internet kerak emas):
  1. LibreOffice (soffice) — Linux serverda ham, Windows'da ham;
  2. Microsoft PowerPoint / Word (COM) — Windows'da, agar o'rnatilgan bo'lsa.
PDF media/korish/<material id>-<fayl o'zgargan vaqt>.pdf ga keshlanadi.
Hech biri bo'lmasa — None qaytadi va sahifada «Yuklab olish» tugmasi qoladi.
"""

import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from django.conf import settings

log = logging.getLogger(__name__)

TAQDIMOT_KENGAYTMALARI = {'ppt', 'pptx', 'pps', 'ppsx', 'odp'}
MATN_KENGAYTMALARI = {'doc', 'docx', 'odt', 'rtf'}
OFIS_KENGAYTMALARI = TAQDIMOT_KENGAYTMALARI | MATN_KENGAYTMALARI

_qulf = threading.Lock()
_ishlayapti = set()

_PS_TAQDIMOT = r'''
$ErrorActionPreference = 'Stop'
$app = New-Object -ComObject PowerPoint.Application
try {
  $app.AutomationSecurity = 3
  $d = $app.Presentations.Open($args[0], $true, $false, $false)
  $d.SaveAs($args[1], 32)
  $d.Close()
} finally { $app.Quit() }
'''
_PS_MATN = r'''
$ErrorActionPreference = 'Stop'
$app = New-Object -ComObject Word.Application
$app.Visible = $false
$app.AutomationSecurity = 3
$app.DisplayAlerts = 0
try {
  $d = $app.Documents.Open($args[0], $false, $true)
  $d.ExportAsFixedFormat($args[1], 17)
  $d.Close($false)
} finally { $app.Quit() }
'''


def _soffice():
    yol = shutil.which('soffice') or shutil.which('libreoffice')
    if yol:
        return yol
    for p in (r'C:\Program Files\LibreOffice\program\soffice.exe',
              r'C:\Program Files (x86)\LibreOffice\program\soffice.exe'):
        if os.path.exists(p):
            return p
    return None


def _aylantir(manba: Path, maqsad: Path):
    """manba -> maqsad (PDF). Muvaffaqiyatli bo'lsa True."""
    maqsad.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        chiqish = Path(tmp) / 'natija.pdf'
        soffice = _soffice()
        if soffice:
            profil = Path(tmp) / 'profil'
            r = subprocess.run(
                [soffice, f'-env:UserInstallation={profil.as_uri()}', '--headless', '--safe-mode', '--convert-to', 'pdf',
                 '--outdir', tmp, str(manba)],
                capture_output=True, timeout=240)
            tayyor = Path(tmp) / (manba.stem + '.pdf')
            if r.returncode == 0 and tayyor.exists():
                shutil.move(str(tayyor), maqsad)
                return True
        if sys.platform == 'win32':
            kengaytma = manba.suffix.lstrip('.').lower()
            skript = _PS_TAQDIMOT if kengaytma in TAQDIMOT_KENGAYTMALARI else _PS_MATN
            ps = Path(tmp) / 'a.ps1'
            ps.write_text(skript, encoding='utf-8')
            r = subprocess.run(
                ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ps), str(manba), str(chiqish)],
                capture_output=True, timeout=240)
            if r.returncode == 0 and chiqish.exists():
                shutil.move(str(chiqish), maqsad)
                return True
            log.warning("Office aylantirish xatosi: %s", r.stderr.decode('utf-8', 'ignore')[:300])
    return False


def _prefiks(obj):
    """Material — '', boshqa modellar (FanResursi) — o'z prefiksi: pk lar to'qnashmasin."""
    return getattr(obj, 'kesh_prefiksi', '')


def _kesh_yoli(material):
    try:
        vaqt = int(Path(material.fayl.path).stat().st_mtime)
    except (OSError, ValueError):
        return None
    return Path(settings.MEDIA_ROOT) / 'korish' / f'{_prefiks(material)}{material.pk}-{vaqt}.pdf'


def _url(yol: Path):
    return settings.MEDIA_URL + yol.relative_to(settings.MEDIA_ROOT).as_posix()


def tayyor_pdf_url(material):
    """Tayyor PDF bo'lsa URL, aks holda None (aylantirishni boshlamaydi)."""
    if not material.fayl or material.kengaytma not in OFIS_KENGAYTMALARI:
        return None
    yol = _kesh_yoli(material)
    return _url(yol) if yol and yol.exists() else None


def _xato_belgisi(yol: Path):
    return yol.with_suffix('.xato')


def pdf_url(material):
    """PDF URL; yo'q bo'lsa aylantiradi (tugaguncha kutadi)."""
    url = tayyor_pdf_url(material)
    if url or not material.fayl or material.kengaytma not in OFIS_KENGAYTMALARI:
        return url
    yol = _kesh_yoli(material)
    if yol is None:
        return None
    with _qulf:
        if yol.exists():
            return _url(yol)
        if _xato_belgisi(yol).exists():      # avval aylanmagan — qayta urinmaymiz (fayl almashsa, nomi o'zgaradi)
            return None
        # Eski versiyalarni tozalash
        nom = f'{_prefiks(material)}{material.pk}'
        for eski in [*yol.parent.glob(f'{nom}-*.pdf'), *yol.parent.glob(f'{nom}-*.xato')]:
            eski.unlink(missing_ok=True)
        try:
            ok = _aylantir(Path(material.fayl.path), yol)
        except Exception:   # noqa: BLE001 — aylantirib bo'lmasa sahifa baribir ochiladi
            log.exception("PDF ga aylantirib bo'lmadi: %s", material.pk)
            ok = False
        if not ok:
            _xato_belgisi(yol).parent.mkdir(parents=True, exist_ok=True)
            _xato_belgisi(yol).touch()
    return _url(yol) if ok and yol.exists() else None


def fonda_tayyorla(material):
    """Yuklangandan keyin PDF ni fonda tayyorlash (o'qituvchi kutib qolmaydi)."""
    kalit = (type(material), material.pk)
    if not material.fayl or material.kengaytma not in OFIS_KENGAYTMALARI or kalit in _ishlayapti:
        return
    if 'test' in sys.argv:       # testlarda fon oqimi kerak emas
        return
    _ishlayapti.add(kalit)

    def ish():
        try:
            m = kalit[0].objects.filter(pk=kalit[1]).first()
            if m:
                pdf_url(m)
        finally:
            _ishlayapti.discard(kalit)
            from django.db import connection
            connection.close()

    threading.Thread(target=ish, daemon=True).start()


def kesh_ochirish(pk, prefiks=''):
    for f in (Path(settings.MEDIA_ROOT) / 'korish').glob(f'{prefiks}{pk}-*.*'):
        f.unlink(missing_ok=True)


def joylash_havolasi(havola):
    """Google Drive / Docs, Vimeo, Rutube havolasini sahifaga joylash mumkin bo'lgan manzilga aylantiradi (aks holda '')."""
    import re
    m = re.match(r'https://drive\.google\.com/file/d/([\w-]+)', havola or '')
    if m:
        return f'https://drive.google.com/file/d/{m.group(1)}/preview'
    m = re.match(r'https://docs\.google\.com/(presentation|document|spreadsheets)/d/([\w-]+)', havola or '')
    if m:
        qism = 'embed' if m.group(1) == 'presentation' else 'preview'
        return f'https://docs.google.com/{m.group(1)}/d/{m.group(2)}/{qism}'
    m = re.match(r'https://(?:www\.)?vimeo\.com/(?:video/)?(\d+)', havola or '')
    if m:
        return f'https://player.vimeo.com/video/{m.group(1)}'
    m = re.match(r'https://(?:www\.)?rutube\.ru/video/([0-9a-f]{32})', havola or '')
    if m:
        return f'https://rutube.ru/play/embed/{m.group(1)}'
    return ''
