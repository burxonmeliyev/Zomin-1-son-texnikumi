"""Bosh sahifadagi yo'nalishlar menyusi: qaysi yo'nalish tanlangan va unga qaysi fanlar kiradi."""
from akademik.models import MAKS_YONALISH, Yonalish

from .models import KasbFani, SaytMalumoti


def asosiy_yonalish(yonalishlar):
    """Sayt sozlamalaridagi mutaxassislik kodiga mos yo'nalish, bo'lmasa — eng birinchi qo'shilgani."""
    royxat = sorted(yonalishlar, key=lambda y: (y.yaratilgan, y.pk))
    kod = SaytMalumoti.load().mutaxassislik_kodi
    return next((y for y in royxat if kod and y.kodi == kod), royxat[0] if royxat else None)


def menyu_yonalishlari():
    """Faol yo'nalishlar (qo'shilgan tartibda), har birida fan_soni va soat_jami."""
    royxat = list(Yonalish.objects.filter(faol=True).order_by('yaratilgan', 'pk')[:MAKS_YONALISH])
    if not royxat:
        return royxat
    asosiy = asosiy_yonalish(royxat)
    fanlar = list(KasbFani.objects.filter(faol=True).values_list('yonalish_id', 'soat'))
    for y in royxat:
        # Yo'nalishi ko'rsatilmagan fanlar yo'qolib qolmasin: ular asosiy yo'nalishda turadi
        soatlar = [s for yid, s in fanlar if yid == y.pk or (yid is None and y.pk == asosiy.pk)]
        y.fan_soni, y.soat_jami = len(soatlar), sum(soatlar)
    return royxat


def tanlangan_yonalish(request, yonalishlar):
    """?yonalish=<id>; noto'g'ri yoki berilmagan bo'lsa — asosiy yo'nalish."""
    soralgan = request.GET.get('yonalish', '')
    return next((y for y in yonalishlar if str(y.pk) == soralgan), None) or asosiy_yonalish(yonalishlar)


def yonalish_fanlari(fanlar, tanlangan, yonalishlar):
    """barcha_fanlar() natijasidan tanlangan yo'nalishnikini ajratadi (yo'nalish bo'lmasa — hammasi)."""
    if tanlangan is None:
        return fanlar
    idlar = set(KasbFani.objects.filter(yonalish=tanlangan).values_list('pk', flat=True))
    if tanlangan.pk == asosiy_yonalish(yonalishlar).pk:
        idlar |= set(KasbFani.objects.filter(yonalish__isnull=True).values_list('pk', flat=True))
    return [f for f in fanlar if f.pk in idlar]
