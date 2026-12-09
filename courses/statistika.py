"""Bosh sahifa va admin panel uchun umumiy hisobotlar."""

from django.db.models import Sum

from .models import Material, Mavzu, Modul, OqitishNatijasi
from django.utils.translation import gettext_lazy as _

T = Mavzu.MashgulotTuri

# (mashg'ulot turi, Modul'dagi maydon, nomi, rangi)
YUKLAMA_TURLARI = [
    (T.NAZARIY, 'nazariy_soat', _("Nazariy"), '#2F5D8C'),
    (T.AMALIY, 'amaliy_soat', _("Amaliy"), '#3E8063'),
    (T.LABORATORIYA, 'laboratoriya_soat', _("Laboratoriya"), '#6C7A96'),
    (T.ISHLAB_CHIQARISH, 'ishlab_chiqarish_soat', _("Ishlab chiqarish amaliyoti"), '#9E3B47'),
    (T.MUSTAQIL, 'mustaqil_soat', _("Mustaqil ta'lim"), '#C29A45'),
]


def mavzu_soatlari():
    """Mavzular bo'yicha turlarga ko'ra jami soat: {'nazariy': 26, ...}"""
    natija = {t: 0 for t, *_ in YUKLAMA_TURLARI}
    for qator in Mavzu.objects.values('mashgulot_turi').annotate(s=Sum('soat')):
        natija[qator['mashgulot_turi']] = qator['s'] or 0
    return natija


def soatlar_solishtirmasi(modul=None):
    """
    Mavzulardagi soatlar Modul pasportidagi soatlarga mosligi.
    Faqat kamida bittasi 0 dan katta bo'lgan turlar qaytariladi.
    """
    modul = modul if modul is not None else Modul.joriy()
    mavzu = mavzu_soatlari()
    qatorlar = []
    for turi, maydon, nomi, rang in YUKLAMA_TURLARI:
        rejada = getattr(modul, maydon) if modul else 0
        amalda = mavzu.get(turi, 0)
        if rejada or amalda:
            qatorlar.append({
                'turi': turi, 'nomi': nomi, 'rang': rang,
                'rejada': rejada, 'amalda': amalda, 'mos': rejada == amalda,
            })
    return qatorlar


def tayyorlik_hisoboti():
    mavzular = list(Mavzu.objects.prefetch_related('materiallar'))
    jami = len(mavzular)
    tayyor = sum(1 for m in mavzular if m.holati == Mavzu.Holat.TAYYOR)
    solishtirma = soatlar_solishtirmasi()
    return {
        'jami': jami,
        'tayyor': tayyor,
        'qoralama': jami - tayyor,
        'tayyorlik_foizi': round(tayyor * 100 / jami) if jami else 0,
        'umumiy_toliqlik': round(sum(m.toliqlik_foizi for m in mavzular) / jami) if jami else 0,
        'jami_soat': sum(m.soat for m in mavzular),
        'materiallar': Material.objects.count(),
        'videolar': Material.objects.filter(turi=Material.Turi.VIDEO).count(),
        'natijalar': OqitishNatijasi.objects.count(),
        'soatlar': solishtirma,
        'soatlar_mos': all(q['mos'] for q in solishtirma),
    }


def yuklama_segmentlari(qismlar):
    """
    Donut diagramma segmentlari. `qismlar` — [{'nomi', 'rang', 'soat'}, ...] (soati 0 bo'lganlari tashlanadi).
    SVG doira uzunligi 100 deb olinadi (pathLength="100"). Modul va har bir fan uchun umumiy.
    """
    qismlar = [dict(q) for q in qismlar if q['soat']]
    jami = sum(q['soat'] for q in qismlar)
    oraliq = 0.8 if len(qismlar) > 1 else 0   # segmentlar orasidagi bo'shliq
    siljish = 0.0
    for q in qismlar:
        ulush = q['soat'] * 100 / jami
        q['foiz'] = round(ulush)
        uzunlik = max(ulush - oraliq, 0.5)
        q['dash'] = f"{uzunlik:.2f} {100 - uzunlik:.2f}"
        q['offset'] = f"{-siljish:.2f}"
        siljish += ulush
    return {'jami': jami, 'qismlar': qismlar}


def oquv_yuklamasi(modul):
    """Donut diagramma uchun segmentlar (Modul pasportidagi soatlar)."""
    if modul is None:
        return {'jami': 0, 'qismlar': []}
    return yuklama_segmentlari(
        {'nomi': nomi, 'rang': rang, 'soat': getattr(modul, maydon)}
        for _, maydon, nomi, rang in YUKLAMA_TURLARI
    )
