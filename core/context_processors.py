from django.conf import settings
from django.db import DatabaseError

from .models import SaytMalumoti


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
        'sayt': sayt,
        'modul': modul,
        'oqituvchi_avto_tasdiq': sayt.oqituvchi_avto_tasdiq,
        'dasturchi': settings.DASTURCHI,
        'sayt_tillari': settings.LANGUAGES,      # til tanlagich: har bir til o'z nomi bilan
        'dasturchi_seo': settings.DASTURCHI_SEO,
    }
