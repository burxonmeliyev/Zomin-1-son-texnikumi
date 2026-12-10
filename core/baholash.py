"""Indikatorning baholash jadvali: har bir baho uchun kriteriya va (ixtiyoriy) amaliy topshiriq."""

from courses.models import BaholashKriteriyasi

from .models import BahoTopshirigi

BAHOLAR = sorted(BaholashKriteriyasi.Baho, reverse=True)      # 5, 4, 3, 2


def jadval(fan_pk, kalit, kriteriyalar, topshiriqlar=None):
    """
    kriteriyalar — [(baho_nomi, baho, matn)]. Natija: {'qatorlar': [...], 'topshiriq_bor': bool, 'kalit': ...}.
    Kriteriyasi ham, topshirig'i ham yo'q baho qatori chiqarilmaydi.
    """
    if topshiriqlar is None:
        topshiriqlar = BahoTopshirigi.objects.filter(fan_id=fan_pk, indikator=kalit)
    top = {t.baho: t for t in topshiriqlar if t.indikator == kalit}
    matn = {b: m for _, b, m in kriteriyalar}
    qatorlar = [{'baho': b.value, 'nomi': b.label, 'matn': matn.get(b.value, ''), 'topshiriq': top.get(b.value)}
                for b in BAHOLAR if matn.get(b.value) or top.get(b.value)]
    return {'qatorlar': qatorlar, 'topshiriq_bor': bool(top), 'kalit': kalit}


def indikatorlarga_biriktir(fan_pk, indikatorlar):
    """Har bir indikatorga `.jadval` qo'yadi (bitta so'rov bilan)."""
    topshiriqlar = list(BahoTopshirigi.objects.filter(fan_id=fan_pk, indikator__in=[i.kalit for i in indikatorlar]))
    for i in indikatorlar:
        i.jadval = jadval(fan_pk, i.kalit, i.kriteriyalar, topshiriqlar)
