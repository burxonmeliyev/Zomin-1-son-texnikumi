"""
Darslar ketma-ket ochiladi: har bir fanda talaba mavzuni «O'rgandim» deb belgilagandan keyingina
keyingi mavzu (va uning test, topshiriqlari) ochiladi. O'rganilgan mavzular doim ochiq qoladi.

Modulli fanda belgi MavzuHolati da, qolgan fanlarda FanMavzuHolati da saqlanadi.
"""

from core.fan_xizmat import fan_malumoti
from courses.models import Mavzu

from .models import FanMavzuHolati, MavzuHolati


def tugallangan_kalitlar(user, fan):
    """Talaba tugatgan mavzularning kalitlari (MavzuM.kalit)."""
    if fan.modul_ulangan:
        return {str(pk) for pk in MavzuHolati.objects.filter(user=user, organilgan__isnull=False)
                .values_list('mavzu_id', flat=True)}
    return set(FanMavzuHolati.objects.filter(user=user, fan=fan).values_list('kalit', flat=True))


def qadamlar(user, fan, fm=None):
    """[{'mavzu': MavzuM, 'tugagan': bool, 'ochiq': bool}] — fan mavzulari tartibida."""
    fm = fm or fan_malumoti(fan)
    tugagan = tugallangan_kalitlar(user, fan)
    royxat, oldingilari_tugagan = [], True
    for m in fm.mavzular:
        t = m.kalit in tugagan
        royxat.append({'mavzu': m, 'tugagan': t, 'ochiq': t or oldingilari_tugagan})
        oldingilari_tugagan = oldingilari_tugagan and t
    return royxat


def joriy_qadam(royxat):
    """Talaba hozir o'qishi kerak bo'lgan qadam (hammasi tugagan bo'lsa None)."""
    return next((q for q in royxat if not q['tugagan']), None)


def ochiq_modul_mavzulari(user):
    """Modulli fanda talabaga ochiq mavzular: o'rganilganlari va birinchi o'rganilmagani."""
    tugagan = set(MavzuHolati.objects.filter(user=user, organilgan__isnull=False)
                  .values_list('mavzu_id', flat=True))
    ochiq = set(tugagan)
    birinchi = Mavzu.objects.exclude(pk__in=tugagan).order_by('tartib').values_list('pk', flat=True).first()
    if birinchi:
        ochiq.add(birinchi)
    return ochiq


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
