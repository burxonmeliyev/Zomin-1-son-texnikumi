from django.conf import settings
from django.db import DatabaseError

from .models import SaytMalumoti


def _statik_versiya():
    """Saytning o'z CSS/JS fayllari eng oxirgi o'zgargan vaqti — brauzer eski nusxani keshdan olmasligi uchun."""
    ildizlar = [settings.BASE_DIR / 'static' / 'css', settings.BASE_DIR / 'static' / 'js']
    vaqt = 0
    for papka in ildizlar:
        try:
            vaqt = max([vaqt] + [int(f.stat().st_mtime) for f in papka.glob('*.*')])
        except OSError:
            pass
    return vaqt or 1


def sayt_malumoti(request):
    """
    Sayt ma'lumotlari (`sayt`) va ishchi dastur moduli (`modul`)
    barcha shablonlarga uzatiladi. Baza tayyor bo'lmasa ham sahifa yiqilmaydi.
    """
    try:
        sayt = SaytMalumoti.load()
    except DatabaseError:
        sayt = SaytMalumoti(
            muassasa_nomi="Ta'lim muassasasi",
            muassasa_qisqa_nomi="Muassasa",
            muallif_fish="Muallif",
            fan_nomi="Fan nomi",
        )
    try:
        from courses.models import Modul
        modul = Modul.joriy()
    except DatabaseError:
        modul = None
    return {
        'static_ver': _statik_versiya(),
        'sayt': sayt,
        'modul': modul,
        'oqituvchi_avto_tasdiq': sayt.oqituvchi_avto_tasdiq,
        'dasturchi': settings.DASTURCHI,
        'sayt_tillari': settings.LANGUAGES,      # til tanlagich: har bir til o'z nomi bilan
        'dasturchi_seo': settings.DASTURCHI_SEO,
        # Mualliflik huquqi: admin paneldan EMAS, faqat koddan (config/settings.py)
        'mualliflik': settings.MUALLIFLIK,
    }
