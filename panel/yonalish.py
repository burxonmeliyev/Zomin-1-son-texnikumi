"""
O'qituvchining yo'nalishlari. O'qituvchi faqat o'ziga biriktirilgan yo'nalishlarning fanlarini boshqaradi
(biriktirish: super admin → Yo'nalishlar → «O'qituvchilar»). Super admin hammasini boshqaradi.
"""

from django.shortcuts import get_object_or_404

from akademik.models import Yonalish
from core.models import KasbFani

SESSIYA_KALITI = 'oqituvchi_yonalish'
FAN_SESSIYA_KALITI = 'oqituvchi_fan'      # o'qituvchi hozir turgan fan (sahifa tepasida yoziladi)


def yonalishlari(user):
    if user.is_superuser:
        return Yonalish.objects.all()
    return Yonalish.objects.filter(oqituvchilar=user, faol=True)


def tanlangan(request):
    """Sessiyada tanlangan yo'nalish (hali ham biriktirilgan bo'lsa) yoki None."""
    pk = request.session.get(SESSIYA_KALITI)
    return yonalishlari(request.user).filter(pk=pk).first() if pk else None


def ruxsat_fanlar(user):
    """Foydalanuvchi boshqara oladigan fanlar. Yo'nalishi ko'rsatilmagan fanlar asosiy yo'nalishga tegishli."""
    if user.is_superuser:
        return KasbFani.objects.all()
    ozi = list(yonalishlari(user))
    qs = KasbFani.objects.filter(yonalish__in=ozi)
    from core.yonalish import asosiy_yonalish
    asosiy = asosiy_yonalish(list(Yonalish.objects.filter(faol=True)))
    if asosiy and any(y.pk == asosiy.pk for y in ozi):
        qs = qs | KasbFani.objects.filter(yonalish__isnull=True)
    return qs


def fan_yoki_404(request, pk):
    fan = get_object_or_404(ruxsat_fanlar(request.user), pk=pk)
    request.session[FAN_SESSIYA_KALITI] = fan.pk
    return fan


def joriy_fan(request):
    """Oxirgi kirilgan fan (hali ham ruxsat bor bo'lsa) yoki None."""
    pk = request.session.get(FAN_SESSIYA_KALITI)
    return ruxsat_fanlar(request.user).filter(pk=pk).first() if pk else None


def _yuklay_oladi(user, fan):
    from accounts.permissions import profil_olish
    if fan is None or not user.is_authenticated:
        return False
    if not user.is_superuser and not profil_olish(user).faol_oqituvchi:
        return False
    return ruxsat_fanlar(user).filter(pk=fan.pk).exists()


def _yuklash_manzili(fan, mavzu_kalit, bolim):
    from django.urls import reverse

    from core.resurs_xizmat import MAVZU_PREFIKSI
    if fan.modul_ulangan and str(mavzu_kalit).isdigit():
        return reverse('panel:resurs_bolim', args=[int(mavzu_kalit), 'baholash' if bolim == 'test' else bolim])
    return reverse('panel:resurs_indikator', args=[fan.pk, f'{MAVZU_PREFIKSI}{mavzu_kalit}']) + f'?bolim={bolim}'


def resurs_yuklash_url(user, fan, mavzu_kalit, bolim):
    """
    Dars sahifasidagi «Resurs yuklash» tugmasi uchun panel manzili (o'qituvchi shu fanni boshqara olsa),
    aks holda ''. `mavzu_kalit` — MavzuM.kalit. Modulli fanda — mavzuning o'z bo'lim sahifasi
    (Material sifatida saqlanadi), boshqa fanlarda — resurslar markazidagi shu dars.
    """
    return _yuklash_manzili(fan, mavzu_kalit, bolim) if _yuklay_oladi(user, fan) else ''


def bolimlarga_yuklash_url(user, fan, mavzu_kalit, bolimlar):
    """Har bir bo'limga `yuklash_url` qo'yadi (ruxsat bo'lmasa — hech narsa)."""
    if _yuklay_oladi(user, fan):
        for b in bolimlar:
            b['yuklash_url'] = _yuklash_manzili(fan, mavzu_kalit, b['slug'])
    return bolimlar
