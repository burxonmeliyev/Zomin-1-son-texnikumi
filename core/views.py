from django.core.paginator import Paginator
from django.db.models import Count, Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from akademik.models import Fan
from courses.models import AmaliyMashq, Atama, BaholashIndikatori, Modul, OqitishNatijasi
from courses.statistika import oquv_yuklamasi, tayyorlik_hisoboti

from .blog import blog_boshqara_oladi
from .rasm_manbalari import MANBALAR
from .qabul import QABUL, YONALISH_BY_SLUG
from .models import BlogPost, Oqituvchi
from django.utils.translation import gettext_lazy as _

# Resurs tarkibi (tanlov talabidagi 7 ta bo'lim).
RESURS_TARKIBI = [
    {'nomi': _("Mavzular to'plami"), 'izoh': _("Modul bo'yicha barcha mavzular o'qitish natijalari asosida."),
     'ikonka': 'bi-journal-bookmark', 'url': '/dastur/'},
    {'nomi': _("Taqdimot materiallari"), 'izoh': _("Har bir mashg'ulot uchun slayd-taqdimotlar."),
     'ikonka': 'bi-file-earmark-slides', 'url': '/media-kutubxona/?turi=taqdimot'},
    {'nomi': _("Ta'lim texnologiyalari"), 'izoh': _("Texnologik xaritalar va o'qitish texnologiyasi modellari."),
     'ikonka': 'bi-diagram-2', 'url': '/media-kutubxona/?turi=texnologik_xarita'},
    {'nomi': _("Glossariy"), 'izoh': _("Modul atamalari va ularning izohlari."),
     'ikonka': 'bi-book', 'url': '/glossariy/'},
    {'nomi': _("Media materiallar"), 'izoh': _("Video darslar, audio va animatsiyalar."),
     'ikonka': 'bi-play-btn', 'url': '/media-kutubxona/'},
    {'nomi': _("Baholash vositalari"), 'izoh': _("Testlar, topshiriqlar va baholash kriteriyalari."),
     'ikonka': 'bi-clipboard-check', 'url': '/talaba/testlar/'},
    {'nomi': _("Vizual-didaktik resurslar"), 'izoh': _("Plakatlar, sxemalar, infografika va jadvallar."),
     'ikonka': 'bi-easel', 'url': '/media-kutubxona/?turi=plakat'},
]


def _pasport(modul, sayt):
    """Modul pasporti qatorlari (Modul bo'lmasa — SaytMalumoti'dagi qiymatlar)."""
    def q(nomi, qiymat):
        return {'nomi': nomi, 'qiymat': qiymat or '—'}

    if modul:
        hajm = _("%(n)s akademik soat") % {'n': modul.hajmi} if modul.hajmi else ''
        if modul.kredit is not None:
            kredit = _("%(n)s kredit") % {'n': f"{modul.kredit.normalize():f}"}
            hajm = f"{hajm} / {kredit}".strip(' /')
        return [
            q(_("Kasb / mutaxassislik"), modul.mutaxassislik),
            q(_("Kvalifikatsiya"), modul.kvalifikatsiya),
            q(_("Modul"), ' — '.join(x for x in (modul.modul_kodi, modul.modul_nomi) if x)),
            q(_("Modul turi"), modul.modul_turi),
            q(_("Modul hajmi"), hajm),
            q(_("Prerekvizit"), modul.prerekvizit),
            q(_("O'quv yili"), sayt.oquv_yili),
        ]
    hajm = _("%(n)s akademik soat") % {'n': sayt.soat_hajmi} if sayt.soat_hajmi else ''
    return [
        q(_("Kasb / mutaxassislik"), sayt.mutaxassislik),
        q(_("Kvalifikatsiya"), sayt.kvalifikatsiya),
        q(_("Modul"), sayt.modul),
        q(_("Modul turi"), sayt.get_fan_turi_display()),
        q(_("Modul hajmi"), hajm),
        q(_("Prerekvizit"), sayt.prerekvizit),
        q(_("O'quv yili"), sayt.oquv_yili),
    ]


def home(request):
    hisobot = tayyorlik_hisoboti()
    modul = Modul.joriy()
    sayt = request_sayt(request)
    context = {
        # «1-son» sarlavhada ikki qatorga bo'linmasin (U+2011 — uzilmas chiziqcha)
        'qabul': QABUL,
        'hero_nomi': sayt.muassasa_nomi.replace('-', '‑'),
        # Statistika — bazadan
        'mavzular_soni': hisobot['jami'],
        'video_soni': hisobot['videolar'],
        'natija_soni': hisobot['natijalar'],
        'test_soni': AmaliyMashq.objects.filter(turi=AmaliyMashq.Turi.TEST).count(),
        'atama_soni': Atama.objects.count(),
        'tayyorlik': hisobot,
        'modul': modul,
        'pasport': _pasport(modul, sayt),
        'yuklama': oquv_yuklamasi(modul),
        'blog_postlar': BlogPost.objects.chop_etilgan().select_related('muallif')[:3],
        'blog_boshqaruv': blog_boshqara_oladi(request.user),
        'oqituvchilar': list(Oqituvchi.objects.korinadigan()),
        'oqituvchi_boshqaruv': _oqituvchi_boshqara_oladi(request.user),
    }
    return render(request, 'core/home.html', context)


def _oqituvchi_boshqara_oladi(user):
    from superadmin.ruxsatlar import foydalanuvchi_ruxsatlari
    return bool(user.is_authenticated and (user.is_superuser or 'oqituvchilar' in foydalanuvchi_ruxsatlari(user)))


def _yonalish_yoki_404(slug):
    y = YONALISH_BY_SLUG.get(slug)
    if y is None:
        raise Http404
    return y


def yonalish(request, slug):
    """Yo'nalish sahifasi: shu yo'nalish fanlari."""
    y = _yonalish_yoki_404(slug)
    return render(request, 'core/yonalish.html', {
        'y': y,
        'dastur': Modul.joriy() if y['dastur'] else None,
        # Super admin panelida shu nomli yo'nalishga qo'shilgan fanlar
        'fanlar': Fan.objects.filter(yonalish__nomi__iexact=y['nomi']),
    })


def yonalish_fani(request, slug):
    """Fan sahifasi: o'qitish natijalari va resurs tarkibi."""
    y = _yonalish_yoki_404(slug)
    modul = Modul.joriy() if y['dastur'] else None
    if modul is None:
        raise Http404
    natijalar = (
        OqitishNatijasi.objects
        .annotate(mavzular_soni=Count('indikatorlar__mavzular', distinct=True))
        .prefetch_related(Prefetch('indikatorlar', queryset=BaholashIndikatori.objects.only('kodi', 'natija')))
    )
    return render(request, 'core/fan.html', {'y': y, 'fan': modul, 'natijalar': natijalar, 'tarkib': RESURS_TARKIBI})


def rasm_manbalari(request):
    """Saytdagi suratlarning mualliflari va litsenziyalari (CC BY talabi)."""
    return render(request, 'core/rasm_manbalari.html', {'manbalar': MANBALAR})


def blog_royxat(request):
    qs = BlogPost.objects.chop_etilgan().select_related('muallif')
    q = request.GET.get('q', '').strip()
    if q:
        from django.db.models import Q
        qs = qs.filter(Q(sarlavha__icontains=q) | Q(qisqacha__icontains=q) | Q(matn__icontains=q))
    sahifa = Paginator(qs, 9).get_page(request.GET.get('sahifa'))
    return render(request, 'core/blog_royxat.html', {
        'sahifa': sahifa, 'q': q, 'blog_boshqaruv': blog_boshqara_oladi(request.user),
    })


def blog_post(request, slug):
    post = get_object_or_404(BlogPost.objects.select_related('muallif'), slug=slug)
    boshqaruv = blog_boshqara_oladi(request.user)
    if not post.korinadimi and not boshqaruv:      # qoralamani faqat boshqaruvchilar ko'radi
        raise Http404
    boshqalar = BlogPost.objects.chop_etilgan().exclude(pk=post.pk)[:3]
    return render(request, 'core/blog_post.html', {
        'post': post, 'boshqalar': boshqalar, 'blog_boshqaruv': boshqaruv,
    })


def request_sayt(request):
    from .context_processors import sayt_malumoti
    return sayt_malumoti(request)['sayt']


def sahifa_topilmadi(request, exception=None):
    return render(request, '404.html', status=404)


# --- Xavfsizlik bilan bog'liq xato sahifalari --------------------------------
def _xato(request, kod, sarlavha, matn):
    return render(request, 'xato.html', {'kod': kod, 'sarlavha': sarlavha, 'matn': matn}, status=kod)


def notogri_sorov(request, exception=None):
    return _xato(request, 400, _("Noto'g'ri so'rov"),
                 _("So'rov noto'g'ri yoki buzilgan. Sahifani yangilab, qayta urinib ko'ring."))


def ruxsat_yoq(request, exception=None):
    return _xato(request, 403, _("Ruxsat yo'q"),
                 _("Bu sahifani ko'rish uchun sizda ruxsat yo'q. Kerakli hisob bilan tizimga kiring."))


def csrf_xato(request, reason=''):
    import logging
    from .xavfsizlik import mijoz_ip
    logging.getLogger('xavfsizlik').warning("CSRF rad etildi: %s ip=%s sabab=%s", request.path, mijoz_ip(request), reason)
    return _xato(request, 403, _("Sahifa muddati tugadi"),
                 _("Xavfsizlik maqsadida forma rad etildi. Sahifani yangilang va qayta yuboring."))


def server_xatosi(request):
    return render(request, '500.html', status=500)


ROBOTS = """User-agent: *
Disallow: /superadmin/
Disallow: /oqituvchi/
Disallow: /talaba/
Disallow: /kabinet/
Disallow: /til/
Disallow: /media/topshiriqlar/
Allow: /
"""


def robots_txt(request):
    from django.http import HttpResponse
    matn = ROBOTS + f"\nSitemap: {request.build_absolute_uri('/sitemap.xml')}\n"
    return HttpResponse(matn, content_type='text/plain; charset=utf-8')
