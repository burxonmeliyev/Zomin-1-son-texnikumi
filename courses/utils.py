"""Yordamchi funksiyalar: o'zbekcha slug, fayl hajmi."""

from django.utils.text import slugify

# O'zbek lotin yozuvidagi barcha apostrof ko'rinishlari: o' g' ta'lim
APOSTROFLAR = "'’‘ʻʼ`´"

# Kirill yozuvidagi matnlar uchun transliteratsiya
KIRILL = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
    'ж': 'j', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'x', 'ц': 's', 'ч': 'ch', 'ш': 'sh', 'щ': 'sh', 'ъ': '',
    'ы': 'i', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
    'ў': 'o', 'қ': 'q', 'ғ': 'g', 'ҳ': 'h',
}


def uz_slugify(matn, max_uzunlik=200):
    """
    "O'zbekiston ta'lim tizimi"  -> "ozbekiston-talim-tizimi"
    "G'ildirak va shina"         -> "gildirak-va-shina"
    "Чизмачилик"                 -> "chizmachilik"
    sh / ch harf birikmalari o'z holicha saqlanadi.
    """
    s = (matn or '').strip().lower()
    for belgi in APOSTROFLAR:
        s = s.replace(belgi, '')
    s = ''.join(KIRILL.get(h, h) for h in s)
    s = slugify(s)
    return s[:max_uzunlik].strip('-')


def odam_oqiydigan_hajm(bayt):
    """2516582 -> '2.4 MB'"""
    if bayt is None:
        return ''
    hajm = float(bayt)
    for birlik in ('B', 'KB', 'MB', 'GB'):
        if hajm < 1024 or birlik == 'GB':
            if birlik == 'B':
                return f"{int(hajm)} {birlik}"
            return f"{hajm:.1f} {birlik}"
        hajm /= 1024
    return ''
