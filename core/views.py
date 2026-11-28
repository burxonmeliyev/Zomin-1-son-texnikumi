from django.db.models import Count, Prefetch
from django.shortcuts import render

from courses.models import BaholashIndikatori, Modul, OqitishNatijasi
from courses.statistika import oquv_yuklamasi, tayyorlik_hisoboti

# Resurs tarkibi (tanlov talabidagi 7 ta bo'lim).
# `url` hozircha '#' — keyingi bosqichlarda tegishli sahifalarga ulanadi.
RESURS_TARKIBI = [
    {'nomi': "Mavzular to'plami", 'izoh': "Modul bo'yicha barcha mavzular o'qitish natijalari asosida.",
     'ikonka': 'bi-journal-bookmark', 'url': '/dastur/'},
    {'nomi': "Taqdimot materiallari", 'izoh': "Har bir mashg'ulot uchun slayd-taqdimotlar.",
     'ikonka': 'bi-file-earmark-slides', 'url': '#'},
    {'nomi': "Ta'lim texnologiyalari", 'izoh': "Texnologik xaritalar va o'qitish texnologiyasi modellari.",
     'ikonka': 'bi-diagram-2', 'url': '#'},
    {'nomi': "Glossariy", 'izoh': "Modul atamalari va ularning izohlari.",
     'ikonka': 'bi-book', 'url': '#'},
    {'nomi': "Media materiallar", 'izoh': "Video darslar, audio va animatsiyalar.",
     'ikonka': 'bi-play-btn', 'url': '#'},
    {'nomi': "Baholash vositalari", 'izoh': "Testlar, topshiriqlar va baholash kriteriyalari.",
     'ikonka': 'bi-clipboard-check', 'url': '#'},
    {'nomi': "Vizual-didaktik resurslar", 'izoh': "Plakatlar, sxemalar, infografika va jadvallar.",
     'ikonka': 'bi-easel', 'url': '#'},
]


def _pasport(modul, sayt):
    """Modul pasporti qatorlari (Modul bo'lmasa — SaytMalumoti'dagi qiymatlar)."""
    def q(nomi, qiymat):
        return {'nomi': nomi, 'qiymat': qiymat or '—'}

    if modul:
        hajm = f"{modul.hajmi} akademik soat" if modul.hajmi else ''
        if modul.kredit is not None:
            hajm = f"{hajm} / {modul.kredit.normalize():f} kredit".strip(' /')
        return [
            q("Kasb / mutaxassislik", modul.mutaxassislik),
            q("Kvalifikatsiya", modul.kvalifikatsiya),
            q("Modul", ' — '.join(x for x in (modul.modul_kodi, modul.modul_nomi) if x)),
            q("Modul turi", modul.modul_turi),
            q("Modul hajmi", hajm),
            q("Prerekvizit", modul.prerekvizit),
            q("O'quv yili", sayt.oquv_yili),
        ]
    hajm = f"{sayt.soat_hajmi} akademik soat" if sayt.soat_hajmi else ''
    return [
        q("Kasb / mutaxassislik", sayt.mutaxassislik),
        q("Kvalifikatsiya", sayt.kvalifikatsiya),
        q("Modul", sayt.modul),
        q("Modul turi", sayt.get_fan_turi_display()),
        q("Modul hajmi", hajm),
        q("Prerekvizit", sayt.prerekvizit),
        q("O'quv yili", sayt.oquv_yili),
    ]


def home(request):
    hisobot = tayyorlik_hisoboti()
    modul = Modul.joriy()
    natijalar = (
        OqitishNatijasi.objects
        .annotate(mavzular_soni=Count('indikatorlar__mavzular', distinct=True))
        .prefetch_related(Prefetch('indikatorlar', queryset=BaholashIndikatori.objects.only('kodi', 'natija')))
    )
    context = {
        # Statistika — bazadan (testlar va atamalar keyingi bosqichlarda)
        'mavzular_soni': hisobot['jami'],
        'video_soni': hisobot['videolar'],
        'natija_soni': hisobot['natijalar'],
        'test_soni': 0,
        'atama_soni': 0,
        'tayyorlik': hisobot,
        'modul': modul,
        'pasport': _pasport(modul, request_sayt(request)),
        'yuklama': oquv_yuklamasi(modul),
        'natijalar': natijalar,
        'tarkib': RESURS_TARKIBI,
    }
    return render(request, 'core/home.html', context)


def request_sayt(request):
    from .context_processors import sayt_malumoti
    return sayt_malumoti(request)['sayt']


def sahifa_topilmadi(request, exception=None):
    return render(request, '404.html', status=404)
