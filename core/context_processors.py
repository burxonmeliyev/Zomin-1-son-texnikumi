from django.db import DatabaseError

from .models import SaytMalumoti


def sayt_malumoti(request):
    """
    Sayt ma'lumotlarini barcha shablonlarga `sayt` nomi bilan uzatadi.
    Baza hali migratsiya qilinmagan bo'lsa ham sahifa yiqilmaydi.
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
    return {'sayt': sayt}
