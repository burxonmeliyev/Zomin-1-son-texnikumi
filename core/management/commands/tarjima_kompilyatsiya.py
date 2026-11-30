"""
locale/<til>/LC_MESSAGES/django.po -> django.mo (GNU gettext'siz, sof Python).

    python manage.py tarjima_kompilyatsiya

Serverda gettext o'rnatilgan bo'lsa, `python manage.py compilemessages` ham ishlaydi.
"""

import ast
import struct
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand


def po_oqish(matn):
    """Oddiy .po tahlilchisi: {msgid: msgstr} (fuzzy va bo'sh tarjimalar o'tkazib yuboriladi)."""
    yozuvlar, joriy, maydon, fuzzy = {}, {}, None, False

    def saqla():
        nonlocal joriy, fuzzy
        if 'msgid' in joriy and not fuzzy and (joriy.get('msgstr') or joriy['msgid'] == ''):
            yozuvlar[joriy['msgid']] = joriy.get('msgstr', '')
        joriy, fuzzy = {}, False

    for qator in matn.splitlines():
        q = qator.strip()
        if not q:
            saqla()
            maydon = None
            continue
        if q.startswith('#,') and 'fuzzy' in q:
            fuzzy = True
            continue
        if q.startswith('#'):
            continue
        if q.startswith(('msgid ', 'msgstr ')):
            kalit, qiymat = q.split(' ', 1)
            if kalit == 'msgid' and 'msgid' in joriy:
                saqla()
            maydon = kalit
            joriy[maydon] = ast.literal_eval(qiymat)
        elif q.startswith('"') and maydon:
            joriy[maydon] += ast.literal_eval(q)
    saqla()
    return yozuvlar


def mo_yozish(yozuvlar, yol):
    """GNU .mo formatida yozish (little-endian)."""
    kalitlar = sorted(yozuvlar)
    ids = [k.encode('utf-8') for k in kalitlar]
    strs = [yozuvlar[k].encode('utf-8') for k in kalitlar]
    n = len(kalitlar)
    kids_off = 7 * 4
    vals_off = kids_off + n * 8
    data_off = vals_off + n * 8
    kid_tab, val_tab, data = [], [], b''
    for s in ids:
        kid_tab.append((len(s), data_off + len(data)))
        data += s + b'\0'
    for s in strs:
        val_tab.append((len(s), data_off + len(data)))
        data += s + b'\0'
    chiqish = struct.pack('<7I', 0x950412de, 0, n, kids_off, vals_off, 0, 0)
    for ln, off in kid_tab:
        chiqish += struct.pack('<2I', ln, off)
    for ln, off in val_tab:
        chiqish += struct.pack('<2I', ln, off)
    yol.write_bytes(chiqish + data)


class Command(BaseCommand):
    help = "locale/*/LC_MESSAGES/django.po fayllarini .mo ga kompilyatsiya qiladi (gettext'siz)."

    def handle(self, *args, **opts):
        topildi = False
        for papka in settings.LOCALE_PATHS:
            for po in sorted(Path(papka).glob('*/LC_MESSAGES/django.po')):
                topildi = True
                yozuvlar = po_oqish(po.read_text(encoding='utf-8'))
                mo_yozish(yozuvlar, po.with_suffix('.mo'))
                self.stdout.write(self.style.SUCCESS(
                    f"{po.parent.parent.name}: {len(yozuvlar) - ('' in yozuvlar)} ta tarjima -> {po.with_suffix('.mo').name}"))
        if not topildi:
            self.stdout.write(self.style.WARNING("Hech qanday .po fayl topilmadi."))
