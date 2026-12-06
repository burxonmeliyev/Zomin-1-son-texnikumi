"""
Kasb fanlari ishchi dasturlarini (core/fan_malumotlari.txt) KasbFani yozuvlariga aylantiradi.

Matn formati (har fan uchun):
    FAN: <saytdagi fan nomi>
    TURI/KOD/HAJM/PRE/SOAT: modul pasporti      MAZMUN: matn
    LO: o'qitish natijasi         AC: baholash indikatori
    N|A|I | mavzu | soat         (N — nazariy, A — amaliy, I — ishlab chiqarish amaliyoti)
    URL: nomi | havola
"""
import re
from pathlib import Path

from django.utils.html import escape

MANBA = Path(__file__).with_name('fan_malumotlari.txt')
TUR = {'M': "Mustaqil ta'lim", 'N': 'Nazariy', 'A': 'Amaliy', 'I': 'Ishlab chiqarish amaliyoti'}
PASPORT_NOM = {'TURI': 'Modul turi', 'KOD': 'Modul kodi va nomi', 'HAJM': 'Modul hajmi',
               'PRE': 'Prerekvizit', 'SOAT': "O'quv yuklamasi"}


def tahlil():
    fanlar, joriy, lo = {}, None, None
    for q in MANBA.read_text(encoding='utf-8').splitlines():
        q = q.strip()
        if not q:
            continue
        if q.startswith('FAN:'):
            joriy = fanlar.setdefault(q[4:].strip(), {'pasport': [], 'mazmun': '', 'lo': [], 'ind': [], 'mav': [], 'url': [], 'imt': [], 'adab': []})
            lo = None
        elif q.startswith(('TURI:', 'KOD:', 'HAJM:', 'PRE:', 'SOAT:')):
            k, v = q.split(':', 1)
            joriy['pasport'].append((k, v.strip()))
        elif q.startswith('MAZMUN:'):
            joriy['mazmun'] = q[7:].strip()
        elif q.startswith('LO:'):
            joriy['lo'].append(q[3:].strip())
            lo = len(joriy['lo'])
        elif q.startswith('AC:'):
            joriy['ind'].append((lo, q[3:].strip()))
        elif q.startswith('IMT:'):
            joriy['imt'].append(q[4:].strip())
        elif q.startswith('ADAB:'):
            joriy['adab'].append(q[5:].strip())
        elif q.startswith('URL:'):
            nom, _, url = q[4:].rpartition('|')
            joriy['url'].append((nom.strip(), url.strip()))
        elif q[:2] in ('N|', 'A|', 'I|', 'M|'):
            tur, nom, soat = q.split('|')
            joriy['mav'].append((tur, nom.strip(), int(soat), lo))
    return fanlar


def soat_bolinishi(d):
    """SOAT qatoridan {'nazariy': 24, ...}; asosiy soat = nazariy + amaliy + ishlab chiqarish."""
    kalit = {'nazariy': 'nazariy', 'amaliy': 'amaliy', 'ishlab': 'ishlab', "mustaqil": 'mustaqil'}
    t = {}
    for k, v in re.findall(r'(nazariy|amaliy|ishlab|mustaqil)\D*?(\d+)', dict(d['pasport']).get('SOAT', '')):
        t[kalit[k]] = int(v)
    return t


def fan_yozuvi(d):
    pasport = ''.join(f'<li><b>{escape(PASPORT_NOM[k])}:</b> {escape(v)}</li>' for k, v in d['pasport'])
    tavsif = f'<h3>Modul pasporti</h3><ul>{pasport}</ul><h3>Modul mazmuni</h3><p>{escape(d["mazmun"])}</p>'
    if d['imt']:
        guruh = {}
        for q in d['imt']:
            b, _, m = q.partition(': ')
            guruh.setdefault(b, []).append(m)
        tavsif += '<h3>Imtihon topshiruvchiga talablar</h3>' + ''.join(
            f'<h4>{escape(b)}</h4><ul>' + ''.join(f'<li>{escape(m)}</li>' for m in ms) + '</ul>' for b, ms in guruh.items())
    if d['adab']:
        tavsif += '<h3>Foydalanilgan adabiyotlar</h3><ol>' + ''.join(f'<li>{escape(a)}</li>' for a in d['adab']) + '</ol>'
    natijalar = [{'id': f'n{i}', 'raqam': i, 'nom': t, 'tavsif': ''} for i, t in enumerate(d['lo'], 1)]
    indikatorlar = [{'id': f'i{i}', 'natija': f'n{lo}', 'matn': t, 'ball': 5} for i, (lo, t) in enumerate(d['ind'], 1)]
    mavzular = [{'id': f'm{i}', 'nom': f'{TUR[tur]}: {t}', 'soat': s, 'natija': f'n{lo}', 'holat': 'qoralama'}
                for i, (tur, t, s, lo) in enumerate(d['mav'], 1)]
    resurslar = [{'id': f'r{i}', 'tur': 'havola', 'nom': n, 'url': u} for i, (n, u) in enumerate(d['url'], 1)]
    return {
        'tavsif': tavsif,
        'natijalar': '\n'.join(d['lo']),
        'mavzular': '\n'.join(f'{m["nom"]} ({m["soat"]} soat)' for m in mavzular),
        'havolalar': '\n'.join(f'{n} | {u}' for n, u in d['url']),
        'panel': {'soat': soat_bolinishi(d), 'natijalar': natijalar, 'indikatorlar': indikatorlar, 'mavzular': mavzular,
                  'resurslar': resurslar, 'talabalar': [], 'javoblar': [],
                  'pasport': {'bosqich': dict(d['pasport']).get('TURI', ''), 'tavsif': d['mazmun']}},
    }
