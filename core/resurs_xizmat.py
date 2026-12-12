"""
Resurslar markazi: yo'nalish → fan → natija → indikator → 7 bo'lim.

Ko'rish sahifalari (core/resurs_views.py) va o'qituvchi sahifalari (panel/resurs_markaz_views.py)
shu qatlamdan foydalanadi — tuzilma bir xil, farqi: kim qaysi yo'nalishni ko'radi va yuklay oladimi.
"""

from django.db.models import Count
from django.http import Http404
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from courses.bolimlar import BOLIM_BY_SLUG
from courses.models import Material

from .fan_xizmat import fan_malumoti, fan_slugi
from .models import FanResursi, KasbFani
from .yonalish import asosiy_yonalish

NATIJA_PREFIKSI = 'natija-'
MAVZU_PREFIKSI = 'mavzu-'        # bitta darsning o'z resurslari: «mavzu-<MavzuM.kalit>»


def _markaz_bolimlari():
    """Dars resurslarining 8 bo'limi. Saytdagi 7 bo'limdan farqi: ma'ruza matni birinchi, test alohida."""
    T = Material.Turi
    B = BOLIM_BY_SLUG
    royxat = [
        {**B['mavzular-toplami'], 'nomi': gettext_lazy("Ma'ruza matni"),
         'izoh': gettext_lazy("Mashg'ulot maqsadi, reja va mavzu bayoni.")},
        B['talim-texnologiyalari'], B['media'], B['vizual-didaktik'], B['taqdimot'], B['glossariy'],
        {**B['baholash'], 'turlar': [T.MASHQ],
         'izoh': gettext_lazy("Nazorat savollari, amaliy topshiriqlar va baholash kriteriyalari.")},
        {'slug': 'test', 'ikonka': 'bi-ui-checks', 'nomi': gettext_lazy("Test"),
         'izoh': gettext_lazy("Mavzu bo'yicha test savollari."), 'turlar': [T.TEST]},
    ]
    return [{**b, 'raqam': i} for i, b in enumerate(royxat, 1)]


MARKAZ_BOLIMLAR = _markaz_bolimlari()
MARKAZ_BOLIM_BY_SLUG = {b['slug']: b for b in MARKAZ_BOLIMLAR}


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


def mavzu_kalitlari(mavzular):
    return [f'{MAVZU_PREFIKSI}{m.kalit}' for m in mavzular]


def natija_kalitlari(natija):
    """Natijaga tegishli barcha resurs kalitlari."""
    return ([i.kalit for i in natija.indikatorlar] + [f'{NATIJA_PREFIKSI}{natija.raqami}']
            + mavzu_kalitlari(natija.mavzular))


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


def mavzu_joyi(fm, mavzu):
    """(natija|None, indikator|None) — mavzu qaysi natija va indikatorga tegishli."""
    natija = fm.natija(mavzu.natija_raqami) if mavzu.natija_raqami else None
    for n in ([natija] if natija else fm.natijalar):
        for ind in n.indikatorlar:
            if any(m.kalit == mavzu.kalit for m in ind.mavzular):
                return n, ind
    return natija, None


def kalit_joyi(fm, kalit):
    """(natija, indikator, mavzu) — kalit indikator, natija yoki bitta mavzuniki bo'lishi mumkin."""
    if kalit.startswith(MAVZU_PREFIKSI):
        mavzu = next((m for m in fm.mavzular if f'{MAVZU_PREFIKSI}{m.kalit}' == kalit), None)
        if mavzu is None:
            raise Http404("Bunday mavzu yo'q")
        return (*mavzu_joyi(fm, mavzu), mavzu)
    return (*indikator_topish(fm, kalit), None)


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
                 'izoh': _("Bu natijada indikatorlar kiritilmagan."),
                 'soni': sum(sonlar.get(k, 0) for k in natija_kalitlari(natija))}]
    return [{'url': url(i.kalit), 'belgi': i.kodi, 'ikonka': 'bi-clipboard-check', 'nomi': i.matni,
             'izoh': _("Resurslar markazi"),
             'soni': sum(sonlar.get(k, 0) for k in [i.kalit, *mavzu_kalitlari(i.mavzular)])}
            for i in natija.indikatorlar]


# ---------------------------------------------------------------------------
# Bo'limlar tarkibi (resurslar markazi va dars sahifasi)
# ---------------------------------------------------------------------------
def _bolimlar_tarkibi(fan, kalitlar, mavzular):
    """8 bo'lim: yuklangan resurslar (`kalitlar`) + modulli fan mavzulariga biriktirilganlar (`mavzular`)."""
    from courses.models import AmaliyMashq, Atama
    from courses.views import _korinishga_tayyorlash

    yuklangan = list(FanResursi.objects.filter(fan=fan, indikator__in=kalitlar))
    materiallar, atamalar, mashqlar = [], [], []
    if mavzular:
        materiallar = list(Material.objects.filter(mavzu__in=mavzular).select_related('mavzu'))
        atamalar = list(Atama.objects.filter(mavzu__in=mavzular).select_related('mavzu'))
        mashqlar = list(AmaliyMashq.objects.filter(mavzu__in=mavzular, joylangan=True).select_related('mavzu'))

    bolimlar = []
    for b in MARKAZ_BOLIMLAR:
        slug = b['slug']
        x = {**b,
             'resurslar': [r for r in yuklangan if r.bolim == slug],
             'mavzu_materiallari': [m for m in materiallar if m.turi in b['turlar']],
             'atamalar': atamalar if slug == 'glossariy' else [],
             'mashqlar': [m for m in mashqlar if (m.turi == AmaliyMashq.Turi.TEST) == (slug == 'test')]
                         if slug in ('baholash', 'test') else []}
        x['n'] = sum(len(x[k]) for k in ('resurslar', 'mavzu_materiallari', 'atamalar', 'mashqlar'))
        bolimlar.append(x)
    for x in bolimlar:
        _korinishga_tayyorlash(x['resurslar'])
        _korinishga_tayyorlash(x['mavzu_materiallari'])
    return bolimlar


def markaz(fan, fm, kalit, soralgan_bolim=''):
    """Indikator (yoki bitta mavzu) bo'limlari va tanlangan bo'limdagi hamma narsa."""
    from courses.models import Mavzu

    natija, indikator, mavzu = kalit_joyi(fm, kalit)
    mavzular = []
    if fm.modul and mavzu:
        mavzular = list(Mavzu.objects.filter(pk=int(mavzu.kalit)))
    elif fm.modul and indikator:
        mavzular = list(Mavzu.objects.filter(indikator_id=int(kalit)).order_by('tartib'))

    bolimlar = _bolimlar_tarkibi(fan, [kalit], mavzular)
    tanlangan = (next((b for b in bolimlar if b['slug'] == soralgan_bolim), None)
                 or next((b for b in bolimlar if b['n']), bolimlar[0]))
    if indikator and tanlangan['slug'] == 'baholash':
        from .baholash import indikatorlarga_biriktir
        indikatorlarga_biriktir(fan.pk, [indikator])
    dars_mavzulari = [] if mavzu else (indikator.mavzular if indikator else natija.mavzular)
    return {
        'natija': natija, 'indikator': indikator, 'kalit': kalit, 'mavzu_m': mavzu,
        'bolimlar': bolimlar, 'bolim': tanlangan, 'mavzular': mavzular,
        'jadval_bolimi': 'baholash' if tanlangan['slug'] == 'test' else tanlangan['slug'],
        'dars_mavzulari': [(f'{MAVZU_PREFIKSI}{m.kalit}', m) for m in dars_mavzulari],
        **{k: tanlangan[k] for k in ('resurslar', 'mavzu_materiallari', 'atamalar', 'mashqlar')},
    }


def dars_bolimlari(fan, fm, mavzu, bayon=None):
    """
    Dars sahifasining 8 bo'limi: shu mavzuga, uning indikatoriga (yoki natijasiga) yuklanganlar.
    `bayon` — modulli fanda courses.Mavzu obyekti (ma'ruza matni va nazorat savollari shundan olinadi).
    """
    natija, indikator = mavzu_joyi(fm, mavzu)
    kalitlar = [f'{MAVZU_PREFIKSI}{mavzu.kalit}']
    if indikator:
        kalitlar.append(indikator.kalit)
        from .baholash import indikatorlarga_biriktir
        indikatorlarga_biriktir(fan.pk, [indikator])
    elif natija and not natija.indikatorlar:
        kalitlar.append(f'{NATIJA_PREFIKSI}{natija.raqami}')

    bolimlar = _bolimlar_tarkibi(fan, kalitlar, [bayon] if bayon else [])
    for b in bolimlar:
        if b['slug'] == 'mavzular-toplami' and bayon and (bayon.maqsad or bayon.reja_bandlari or bayon.bayon):
            b['n'] += 1
        elif b['slug'] == 'baholash':
            jadval = indikator.jadval if indikator else {}
            if jadval.get('topshiriq_bor') or (indikator and indikator.kriteriyalar):
                b['jadval'] = jadval
                b['n'] += 1
            if bayon and bayon.savollar_royxati:
                b['n'] += 1
    birinchi = next((b for b in bolimlar if b['n']), bolimlar[0])
    birinchi['ochiq'] = True
    return bolimlar
