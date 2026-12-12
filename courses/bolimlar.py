"""
Mavzu sahifasining 7 ta bo'limi (raqamli ta'lim resursi tarkibi).

Har bir bo'lim: slug (URL), nomi, ikonka, izoh va unga tegishli material turlari.
Talaba sahifasi ham, o'qituvchi paneli ham shu ro'yxatdan foydalanadi.
"""

from django.utils.html import strip_tags

from .models import Material, Modul
from django.utils.translation import gettext_lazy as _

T = Material.Turi

BOLIMLAR = [
    {
        'slug': 'talim-texnologiyalari', 'raqam': 1, 'ikonka': 'bi-diagram-3',
        'nomi': _("Fanning ta'lim texnologiyalari"),
        'izoh': _("Texnologik xarita, o'qitish texnologiyasi modeli, o'qitish shakl va usullari."),
        'turlar': [T.TEXNOLOGIK_XARITA, T.OQITISH_MODELI],
    },
    {
        'slug': 'mavzular-toplami', 'raqam': 2, 'ikonka': 'bi-journal-text',
        'nomi': _("Mavzular to'plami"),
        'izoh': _("Mashg'ulot maqsadi, reja, mavzu bayoni va qo'shimcha o'quv materiallari."),
        'turlar': [T.QOSHIMCHA],
    },
    {
        'slug': 'media', 'raqam': 3, 'ikonka': 'bi-play-btn',
        'nomi': _("Media materiallar"),
        'izoh': _("Video darslar, audio yozuvlar va animatsiyalar."),
        'turlar': [T.VIDEO, T.AUDIO, T.ANIMATSIYA],
    },
    {
        'slug': 'vizual-didaktik', 'raqam': 4, 'ikonka': 'bi-images',
        'nomi': _("Vizual-didaktik resurslar"),
        'izoh': _("Plakatlar, sxemalar, rasmlar va ko'rgazmali qurollar."),
        'turlar': [T.PLAKAT, T.RASM],
    },
    {
        'slug': 'taqdimot', 'raqam': 5, 'ikonka': 'bi-easel2',
        'nomi': _("Taqdimot materiallari"),
        'izoh': _("Mashg'ulot uchun elektron taqdimotlar (PPTX / PDF)."),
        'turlar': [T.TAQDIMOT],
    },
    {
        'slug': 'glossariy', 'raqam': 6, 'ikonka': 'bi-book-half',
        'nomi': _("Glossariy (atamalar lug'ati)"),
        'izoh': _("Mavzuga oid asosiy atamalar va ularning ta'riflari."),
        'turlar': [],
    },
    {
        'slug': 'baholash', 'raqam': 7, 'ikonka': 'bi-clipboard-check',
        'nomi': _("Baholash vositalari"),
        'izoh': _("Nazorat savollari, test va amaliy topshiriqlar, baholash kriteriyalari."),
        'turlar': [T.MASHQ, T.TEST],
    },
]

BOLIM_BY_SLUG = {b['slug']: b for b in BOLIMLAR}


def bolim_sonlari(mavzu_idlar=None):
    """{mavzu_id: {bolim_slug: soni}} — ko'p mavzu uchun 3 ta so'rovda (panel jadvali)."""
    from django.db.models import Count

    from .models import AmaliyMashq, Atama

    def _qs(model):
        qs = model.objects.all()
        return qs.filter(mavzu_id__in=mavzu_idlar) if mavzu_idlar is not None else qs

    turdan = {t: b['slug'] for b in BOLIMLAR for t in b['turlar']}
    natija = {}
    for r in _qs(Material).values('mavzu_id', 'turi').annotate(n=Count('id')):
        d = natija.setdefault(r['mavzu_id'], {})
        s = turdan.get(r['turi'], 'mavzular-toplami')
        d[s] = d.get(s, 0) + r['n']
    for r in _qs(Atama).values('mavzu_id').annotate(n=Count('id')):
        natija.setdefault(r['mavzu_id'], {})['glossariy'] = r['n']
    for r in _qs(AmaliyMashq).values('mavzu_id').annotate(n=Count('id')):
        d = natija.setdefault(r['mavzu_id'], {})
        d['baholash'] = d.get('baholash', 0) + r['n']
    return natija


def bolim_turi_uchun(turi):
    """Material turi qaysi bo'limga tushishini qaytaradi."""
    for b in BOLIMLAR:
        if turi in b['turlar']:
            return b
    return BOLIMLAR[1]


def bolimlar_holati(mavzu, materiallar=None, kriteriyalar_bor=False):
    """Har bo'lim uchun nusxa + 'soni' (nechta element bor)."""
    if materiallar is None:
        materiallar = list(mavzu.materiallar.all())
    atamalar_soni = mavzu.atamalar.count()
    natija = []
    for b in BOLIMLAR:
        soni = sum(1 for m in materiallar if m.turi in b['turlar'])
        if b['slug'] == 'talim-texnologiyalari':
            soni += 1 if mavzu.maqsad.strip() else 0
            modul = Modul.joriy()
            if modul and (modul.shakllar_royxati or modul.usullar_royxati):
                soni += 1
        elif b['slug'] == 'mavzular-toplami':
            soni += sum(1 for x in (mavzu.maqsad, mavzu.reja, strip_tags(mavzu.bayon or '')) if x and x.strip())
        elif b['slug'] == 'glossariy':
            soni = atamalar_soni
        elif b['slug'] == 'baholash':
            soni += len(mavzu.savollar_royxati) + (1 if kriteriyalar_bor else 0) + mavzu.mashqlar.filter(joylangan=True).count()
        natija.append({**b, 'soni': soni})
    return natija
