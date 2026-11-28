"""
Ishchi dastur Excel faylining tuzilishi (import va shablon uchun umumiy).
"""

import re

from .utils import APOSTROFLAR


def normallash(qiymat):
    """Solishtirish uchun: kichik harf, apostroflarsiz, ortiqcha bo'shliqsiz."""
    s = str(qiymat if qiymat is not None else '').strip().lower()
    for belgi in APOSTROFLAR:
        s = s.replace(belgi, '')
    s = re.sub(r'\s*/\s*', '/', s)
    return re.sub(r'\s+', ' ', s)


# "Modul" varag'i: Maydon nomi -> model maydoni
MODUL_MAYDONLARI = [
    ("Kasb / mutaxassislik kodi", 'mutaxassislik_kodi'),
    ("Kasb / mutaxassislik nomi", 'mutaxassislik_nomi'),
    ("Kvalifikatsiya", 'kvalifikatsiya'),
    ("Modul turi", 'modul_turi'),
    ("Modul kodi", 'modul_kodi'),
    ("Modul nomi", 'modul_nomi'),
    ("Modul hajmi (akademik soat)", 'hajmi'),
    ("Kredit", 'kredit'),
    ("Nazariy mashg'ulotlar (soat)", 'nazariy_soat'),
    ("Amaliy mashg'ulotlar (soat)", 'amaliy_soat'),
    ("Laboratoriya mashg'ulotlari (soat)", 'laboratoriya_soat'),
    ("Ishlab chiqarish amaliyoti (soat)", 'ishlab_chiqarish_soat'),
    ("Mustaqil ta'lim (soat)", 'mustaqil_soat'),
    ("Davomiyligi (pasport bo'yicha, soat)", 'davomiyligi'),
    ("Prerekvizit", 'prerekvizit'),
    ("Korekvizit", 'korekvizit'),
    ("Modul mazmuni", 'mazmuni'),
    ("O'qitish shakllari", 'oqitish_shakllari'),
    ("O'qitish usullari", 'oqitish_usullari'),
    ("Tuzuvchi", 'tuzuvchi'),
    ("Taqrizchi", 'taqrizchi'),
    ("Namunaviy dastur asosi", 'namunaviy_dastur_asosi'),
    ("Tasdiqlagan", 'tasdiqlagan'),
]
MODUL_XARITA = {normallash(nomi): maydon for nomi, maydon in MODUL_MAYDONLARI}

BUTUN_MAYDONLAR = {'hajmi', 'davomiyligi', 'nazariy_soat', 'amaliy_soat', 'laboratoriya_soat',
                   'ishlab_chiqarish_soat', 'mustaqil_soat'}
SOAT_MAYDONLARI = {'nazariy_soat', 'amaliy_soat', 'laboratoriya_soat',
                   'ishlab_chiqarish_soat', 'mustaqil_soat'}     # bo'sh bo'lsa 0
ROYXAT_MAYDONLARI = {'oqitish_shakllari', 'oqitish_usullari'}    # ";" -> yangi qator

# Varaqlar: kalit, nom, sarlavhalar
VARAQLAR = [
    ('modul', "Modul", ["Maydon", "Qiymat"]),
    ('natija', "Natijalar", ["№", "O'qitish natijasi (Learning Outcome)"]),
    ('indikator', "Indikatorlar", ["Kod", "Natija №", "Baholash indikatori (Assessment Criteria)"]),
    ('mavzu', "Mavzular", ["Tartib №", "Indikator kodi", "Mashg'ulot turi", "Mavzu nomi", "Soat"]),
    ('kriter', "Kriteriylar", ["Indikator kodi", "Baho", "Baholash kriteriyasi"]),
    ('imtihon', "Imtihon talablari", ["Turi", "Talab"]),
    ('adabiyot', "Adabiyotlar", ["Turi", "Manba"]),
]


def varaqni_topish(wb, kalit):
    """Varaq nomini katta-kichik harf va apostrofga qaramay topish."""
    for nom in wb.sheetnames:
        if normallash(nom).startswith(kalit):
            return wb[nom]
    return None
