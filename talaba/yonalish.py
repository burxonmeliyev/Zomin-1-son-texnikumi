"""
Talaba faqat o'ziga biriktirilgan yo'nalishning o'quv dasturiga kira oladi.

Bog'lanish zanjiri:

    Talaba (Profil) ──oquv_guruhi──> Guruh ──yonalish──> Yo'nalish <──yonalishlar── Modul (o'quv dasturi)
    Guruhga hali biriktirilmagan talabada: Profil.yonalish (ro'yxatdan o'tishda tanlagani).

Talabaga dastur (mundarija, mavzular, testlar, topshiriqlar, baholar) faqat quyidagi
shartlarning HAMMASI bajarilganda ochiladi:

    1. talabaning yo'nalishi ma'lum (guruhi orqali yoki o'zi tanlagan);
    2. shu yo'nalish faol;
    3. o'quv dasturi (Modul) shu yo'nalishga biriktirilgan
       (super admin → «Modul pasporti» → «Yo'nalishlar»).

Aks holda talaba tushunarli izohli «Kirish yopiq» sahifasini ko'radi (YonalishNazoratiMiddleware).
O'qituvchi, super admin va mehmonlarga bu cheklov tegishli emas.
"""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

# Sabab kodlari
OCHIQ = 'ochiq'
GURUH_YOQ = 'guruh_yoq'
YONALISH_FAOL_EMAS = 'yonalish_faol_emas'
DASTUR_YOQ = 'dastur_yoq'
BOSHQA_YONALISH = 'boshqa_yonalish'

SARLAVHALAR = {
    GURUH_YOQ: _("Yo'nalishingiz belgilanmagan"),
    YONALISH_FAOL_EMAS: _("Yo'nalishingiz vaqtincha yopiq"),
    DASTUR_YOQ: _("O'quv dasturi hali tayyor emas"),
    BOSHQA_YONALISH: _("Bu dastur sizning yo'nalishingiz uchun emas"),
}


@dataclass
class YonalishHolati:
    sabab: str
    yonalish: object = None          # akademik.Yonalish yoki None
    guruh: object = None             # akademik.Guruh yoki None
    dastur_yonalishlari: tuple = ()  # Modul biriktirilgan yo'nalishlar

    @property
    def ruxsat(self):
        return self.sabab == OCHIQ

    @property
    def sarlavha(self):
        return SARLAVHALAR.get(self.sabab, '')


def talaba_holati(profil):
    """Talaba (profil.talabami bo'lishi kerak) uchun yo'nalish bo'yicha kirish holati."""
    from courses.models import Modul

    guruh = profil.oquv_guruhi
    yonalish = profil.joriy_yonalish
    if yonalish is None:
        return YonalishHolati(GURUH_YOQ)
    if not yonalish.faol:
        return YonalishHolati(YONALISH_FAOL_EMAS, yonalish, guruh)

    modul = Modul.joriy()
    dastur_yonalishlari = tuple(modul.yonalishlar.all()) if modul else ()
    if not dastur_yonalishlari:
        return YonalishHolati(DASTUR_YOQ, yonalish, guruh)
    if yonalish.pk not in {y.pk for y in dastur_yonalishlari}:
        return YonalishHolati(BOSHQA_YONALISH, yonalish, guruh, dastur_yonalishlari)
    return YonalishHolati(OCHIQ, yonalish, guruh, dastur_yonalishlari)


def faol_yonalishlar():
    """Talaba tanlashi mumkin bo'lgan yo'nalishlar (fanlari soni bilan)."""
    from django.db.models import Count, Q

    from akademik.models import Yonalish
    return (Yonalish.objects.filter(faol=True)
            .annotate(fan_soni=Count('kasb_fanlari', filter=Q(kasb_fanlari__faol=True))).order_by('kodi', 'nomi'))


def request_holati(request):
    """
    So'rov uchun holat (bir so'rovda bir marta hisoblanadi).
    Talaba bo'lmasa (mehmon, o'qituvchi, super admin) — None: cheklov yo'q.
    """
    if hasattr(request, '_yonalish_holati'):
        return request._yonalish_holati
    holat = None
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated and not user.is_superuser:
        profil = getattr(user, 'profil', None)
        if profil is not None and profil.talabami:
            holat = talaba_holati(profil)
    request._yonalish_holati = holat
    return holat
