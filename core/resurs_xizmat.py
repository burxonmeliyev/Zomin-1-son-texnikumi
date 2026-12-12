"""
Resurslar markazi: yo'nalish → fan → natija → indikator → 7 bo'lim.

Ko'rish sahifalari (core/resurs_views.py) va o'qituvchi sahifalari (panel/resurs_markaz_views.py)
shu qatlamdan foydalanadi — tuzilma bir xil, farqi: kim qaysi yo'nalishni ko'radi va yuklay oladimi.
"""

from django.db.models import Count
from django.http import Http404
from django.utils.translation import gettext as _

from courses.bolimlar import BOLIMLAR

from .fan_xizmat import fan_malumoti, fan_slugi
from .models import FanResursi, KasbFani
from .yonalish import asosiy_yonalish

NATIJA_PREFIKSI = 'natija-'


def yonalish_fanlari_qs(yonalish, yonalishlar, qs=None):
    """Yo'nalishi ko'rsatilmagan fanlar asosiy yo'nalishda turadi (bosh sahifadagi kabi)."""
    qs = KasbFani.objects.all() if qs is None else qs
    asosiy = asosiy_yonalish([y for y in yonalishlar if y.faol])
    if asosiy and asosiy.pk == yonalish.pk:
        return qs.filter(yonalish=yonalish) | qs.filter(yonalish__isnull=True)
    return qs.filter(yonalish=yonalish)


def fan_malumoti_ol(fan):
    return fan_malumoti(fan, fan_slugi(fan))


# ---------------------------------------------------------------------------
# Sonlar
# ---------------------------------------------------------------------------
def resurs_sonlari(fan, fm):
    """{indikator_kaliti: resurslar soni} — markazga yuklanganlar + (modulli fanda) mavzu resurslari."""
    sonlar = dict(FanResursi.objects.filter(fan=fan).order_by().values_list('indikator').annotate(n=Count('id')))
    if fm.modul:
        from courses.models import AmaliyMashq, Atama, Material
        for model in (Material, Atama, AmaliyMashq):
            for pk, n in model.objects.order_by().values_list('mavzu__indikator_id').annotate(n=Count('id')):
                if pk:
                    sonlar[str(pk)] = sonlar.get(str(pk), 0) + n
    return sonlar


def natija_kalitlari(natija):
    """Natijaga tegishli barcha resurs kalitlari."""
    return [i.kalit for i in natija.indikatorlar] + [f'{NATIJA_PREFIKSI}{natija.raqami}']


def natija_yoki_404(fm, raqam):
    natija = fm.natija(raqam)
    if natija is None:
        raise Http404("Bunday natija yo'q")
    return natija


def indikator_topish(fm, kalit):
    """(natija, indikator|None). None — natijada indikator yo'q, resurslar natijaning o'ziga yuklanadi."""
    for natija in fm.natijalar:
        for ind in natija.indikatorlar:
            if ind.kalit == kalit:
                return natija, ind
        if not natija.indikatorlar and kalit == f'{NATIJA_PREFIKSI}{natija.raqami}':
            return natija, None
    raise Http404("Bunday indikator yo'q")


# ---------------------------------------------------------------------------
# Kartochkalar (bitta shablon: resurs/_royxat.html)
# ---------------------------------------------------------------------------
def yonalish_kartalari(yonalishlar, barcha_yonalishlar, fanlar_qs, url):
    kartalar = []
    for y in yonalishlar:
        n = yonalish_fanlari_qs(y, barcha_yonalishlar, fanlar_qs).count()
        kartalar.append({'url': url(y), 'belgi': '', 'ikonka': 'bi-signpost-split', 'nomi': y.nomi,
                         'izoh': _("%(n)s ta fan") % {'n': n}})
    return kartalar


def fan_kartalari(fanlar, url):
    kartalar = []
    for f in fanlar:
        fm = fan_malumoti_ol(f)
        kartalar.append({'url': url(f), 'belgi': f'{f.tartib:02d}', 'ikonka': 'bi-collection', 'nomi': fm.nom,
                         'izoh': _("%(n)s ta natija") % {'n': fm.natija_soni},
                         'soni': sum(resurs_sonlari(f, fm).values())})
    return kartalar


def natija_kartalari(fan, fm, url):
    sonlar = resurs_sonlari(fan, fm)
    return [{'url': url(n), 'belgi': str(n.raqami), 'ikonka': 'bi-bullseye', 'nomi': n.matni,
             'izoh': _("%(n)s ta indikator") % {'n': len(n.indikatorlar)},
             'soni': sum(sonlar.get(k, 0) for k in natija_kalitlari(n))} for n in fm.natijalar]


def indikator_kartalari(fan, fm, natija, url):
    sonlar = resurs_sonlari(fan, fm)
    if not natija.indikatorlar:
        kalit = f'{NATIJA_PREFIKSI}{natija.raqami}'
        return [{'url': url(kalit), 'belgi': '', 'ikonka': 'bi-folder2-open', 'nomi': _("Natija bo'yicha resurslar"),
                 'izoh': _("Bu natijada indikatorlar kiritilmagan."), 'soni': sonlar.get(kalit, 0)}]
    return [{'url': url(i.kalit), 'belgi': i.kodi, 'ikonka': 'bi-clipboard-check', 'nomi': i.matni,
             'izoh': _("Resurslar markazi"), 'soni': sonlar.get(i.kalit, 0)} for i in natija.indikatorlar]


# ---------------------------------------------------------------------------
# Resurslar markazi (bitta indikator)
# ---------------------------------------------------------------------------
def markaz(fan, fm, kalit, soralgan_bolim=''):
    """Indikatorning 7 bo'limi va tanlangan bo'limdagi hamma narsa."""
    from courses.models import AmaliyMashq, Atama, Material, Mavzu
    from courses.views import _korinishga_tayyorlash

    natija, indikator = indikator_topish(fm, kalit)
    yuklangan = list(FanResursi.objects.filter(fan=fan, indikator=kalit))
    mavzular, materiallar, atamalar, mashqlar = [], [], [], []
    if fm.modul and indikator:
        mavzular = list(Mavzu.objects.filter(indikator_id=int(kalit)).order_by('tartib'))
        materiallar = list(Material.objects.filter(mavzu__in=mavzular).select_related('mavzu'))
        atamalar = list(Atama.objects.filter(mavzu__in=mavzular).select_related('mavzu'))
        mashqlar = list(AmaliyMashq.objects.filter(mavzu__in=mavzular).select_related('mavzu'))

    bolimlar = []
    for b in BOLIMLAR:
        n = sum(1 for r in yuklangan if r.bolim == b['slug']) + sum(1 for m in materiallar if m.turi in b['turlar'])
        if b['slug'] == 'glossariy':
            n += len(atamalar)
        elif b['slug'] == 'baholash':
            n += len(mashqlar)
        bolimlar.append({**b, 'n': n})
    tanlangan = (next((b for b in bolimlar if b['slug'] == soralgan_bolim), None)
                 or next((b for b in bolimlar if b['n']), bolimlar[0]))

    slug = tanlangan['slug']
    resurslar = [r for r in yuklangan if r.bolim == slug]
    mavzu_materiallari = [m for m in materiallar if m.turi in tanlangan['turlar']]
    _korinishga_tayyorlash(resurslar)
    _korinishga_tayyorlash(mavzu_materiallari)
    if indikator and slug == 'baholash':
        from .baholash import indikatorlarga_biriktir
        indikatorlarga_biriktir(fan.pk, [indikator])
    return {
        'natija': natija, 'indikator': indikator, 'kalit': kalit,
        'bolimlar': bolimlar, 'bolim': tanlangan, 'mavzular': mavzular,
        'resurslar': resurslar, 'mavzu_materiallari': mavzu_materiallari,
        'atamalar': atamalar if slug == 'glossariy' else [],
        'mashqlar': mashqlar if slug == 'baholash' else [],
    }
