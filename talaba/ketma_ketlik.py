"""
Fan mavzulari bo'yicha o'qish holati. Barcha mavzular talabaga ochiq; «O'rgandim» belgisi faqat
o'zlashtirishni hisoblash va navbatdagi darsni ko'rsatish uchun.

Modulli fanda belgi MavzuHolati da, qolgan fanlarda FanMavzuHolati da saqlanadi.
"""

from core.fan_xizmat import fan_malumoti

from .models import FanMavzuHolati, MavzuHolati


def tugallangan_kalitlar(user, fan):
    """Talaba tugatgan mavzularning kalitlari (MavzuM.kalit)."""
    if fan.modul_ulangan:
        return {str(pk) for pk in MavzuHolati.objects.filter(user=user, organilgan__isnull=False)
                .values_list('mavzu_id', flat=True)}
    return set(FanMavzuHolati.objects.filter(user=user, fan=fan).values_list('kalit', flat=True))


def qadamlar(user, fan, fm=None):
    """[{'mavzu': MavzuM, 'tugagan': bool}] — fan mavzulari tartibida."""
    fm = fm or fan_malumoti(fan)
    tugagan = tugallangan_kalitlar(user, fan)
    return [{'mavzu': m, 'tugagan': m.kalit in tugagan} for m in fm.mavzular]


def joriy_qadam(royxat):
    """Talaba hozir o'qishi kerak bo'lgan qadam (hammasi tugagan bo'lsa None)."""
    return next((q for q in royxat if not q['tugagan']), None)


def mavzu_qadami(user, fan, fm, tartib):
    """Mavzu sahifasi uchun: shu yo'nalish talabasi bo'lsa qadam ma'lumoti, aks holda None."""
    profil = getattr(user, 'profil', None) if user.is_authenticated else None
    if user.is_superuser or not profil or not profil.talabami:
        return None
    yonalish = profil.joriy_yonalish
    if yonalish is None or fan.yonalish_id != yonalish.pk:
        return None
    q = next((q for q in qadamlar(user, fan, fm) if q['mavzu'].tartib == tartib), None)
    return {**q, 'fan_pk': fan.pk} if q else None
