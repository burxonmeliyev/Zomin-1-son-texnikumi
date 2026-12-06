import json
from urllib.parse import urlparse
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from courses.models import BaholashIndikatori, Modul, OqitishNatijasi
from courses.statistika import oquv_yuklamasi, tayyorlik_hisoboti

from .blog import blog_boshqara_oladi
from .models import BlogPost, KasbFani, Oqituvchi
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


def _fanlar_hisobi(hisobot):
    """Har bir fan uchun o'z ko'rsatkichlari: mavzu, soat, natija soni.

    To'liq modul ulangan fan (Kompyuter tizimlari) — bazadagi modul ma'lumotidan,
    boshqalar — admin paneldagi fan paneli (yoki matn maydonlari) dan hisoblanadi.
    """
    chiqish = []
    for f in KasbFani.objects.filter(faol=True):
        if f.modul_ulangan:
            mavzu, natija, tayyor = hisobot['jami'], hisobot['natijalar'], hisobot['tayyor']
        else:
            p = f.panel if isinstance(f.panel, dict) else {}
            mavzu = len(p['mavzular']) if isinstance(p.get('mavzular'), list) and p.get('natijalar') else len(f.mavzular_royxati)
            natija = len(p['natijalar']) if isinstance(p.get('natijalar'), list) and p.get('natijalar') else len(f.natijalar_royxati)
            tayyor = sum(1 for m in p.get('mavzular') or [] if isinstance(m, dict) and m.get('holat') == 'tayyor')
        chiqish.append({'id': f.pk, 'nom': f.nom, 'soat': f.soat, 'modul': f.modul_ulangan,
                        'mavzu': mavzu, 'natija': natija, 'tayyor': min(tayyor, mavzu),
                        'bor': bool(f.modul_ulangan or f.tavsif or f.natijalar or f.mavzular or f.havolalar)})
    return chiqish


def home(request):
    hisobot = tayyorlik_hisoboti()
    modul = Modul.joriy()
    natijalar = (
        OqitishNatijasi.objects
        .annotate(mavzular_soni=Count('indikatorlar__mavzular', distinct=True))
        .prefetch_related(Prefetch('indikatorlar', queryset=BaholashIndikatori.objects.only('kodi', 'natija')))
    )
    fanlar_hisobi = _fanlar_hisobi(hisobot)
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
        'blog_postlar': BlogPost.objects.chop_etilgan().select_related('muallif')[:3],
        'blog_boshqaruv': blog_boshqara_oladi(request.user),
        'kasb_fanlari': list(KasbFani.objects.filter(faol=True)),
        'kasb_json': json.dumps(fanlar_hisobi, ensure_ascii=False),
        'fan_mavzu_jami': sum(f['mavzu'] for f in fanlar_hisobi),
        'fan_soat_jami': sum(f['soat'] for f in fanlar_hisobi),
        'fan_natija_jami': sum(f['natija'] for f in fanlar_hisobi),
        # Fan «tayyor» — uning barcha mavzulari tayyor bo'lsa
        'fan_tayyor_jami': sum(1 for f in fanlar_hisobi if f['mavzu'] and f['tayyor'] >= f['mavzu']),
        'fan_foiz': round(sum(1 for f in fanlar_hisobi if f['mavzu'] and f['tayyor'] >= f['mavzu']) * 100 / (len(fanlar_hisobi) or 1)),
        'kasb_boshqaruv': _fan_boshqara_oladi(request.user),
        'oqituvchilar': list(Oqituvchi.objects.korinadigan()),
        'oqituvchi_boshqaruv': _oqituvchi_boshqara_oladi(request.user),
    }
    return render(request, 'core/home.html', context)


PANEL_KALITLAR = {'natijalar', 'indikatorlar', 'mavzular', 'resurslar', 'javoblar', 'talabalar', 'pasport'}


def fan_panel_api(request, pk):
    """Fan admin paneli ma'lumotlari: GET — o'qish, POST — saqlash (JSON). Faqat ruxsati bor adminlar."""
    from django.http import JsonResponse
    from django.shortcuts import get_object_or_404
    if not _fan_boshqara_oladi(request.user):
        return JsonResponse({'xato': "Ruxsat yo'q"}, status=403)
    fan = get_object_or_404(KasbFani, pk=pk)
    if request.method == 'POST':
        if len(request.body) > 300_000:
            return JsonResponse({'xato': "Ma'lumot juda katta"}, status=413)
        try:
            data = json.loads(request.body)
        except ValueError:
            return JsonResponse({'xato': "Noto'g'ri JSON"}, status=400)
        if not isinstance(data, dict):
            return JsonResponse({'xato': "Noto'g'ri format"}, status=400)
        # Resurs havolalari: bo'sh yoki faqat http(s) (javascript: kabi sxemalar rad etiladi)
        for r in data.get('resurslar') or []:
            url = str(r.get('url', '')).strip() if isinstance(r, dict) else None
            if url is None or (url and urlparse(url).scheme.lower() not in ('http', 'https')):
                return JsonResponse({'xato': "Havola faqat http:// yoki https:// bo'lishi kerak"}, status=400)
        yangi = {k: v for k, v in data.items() if k in PANEL_KALITLAR and isinstance(v, (list, dict))}
        if (fan.panel or {}).get('soat'):
            yangi['soat'] = fan.panel['soat']      # soat bo'linishi panel orqali o'zgarmaydi
        fan.panel = yangi
        fan.save(update_fields=['panel'])
        from superadmin.models import jurnalga_yoz
        jurnalga_yoz(request, 'Fan paneli saqlandi', 'Fanlar', fan.nom)
        return JsonResponse({'ok': True})
    return JsonResponse({'id': fan.pk, 'nom': fan.nom, 'soat': fan.soat, 'tartib': fan.tartib,
                         'modul': fan.modul_ulangan, 'panel': fan.panel})


def _fan_boshqara_oladi(user):
    from superadmin.ruxsatlar import foydalanuvchi_ruxsatlari
    return bool(user.is_authenticated and (user.is_superuser or 'kasb_fanlari' in foydalanuvchi_ruxsatlari(user)))


def _oqituvchi_boshqara_oladi(user):
    from superadmin.ruxsatlar import foydalanuvchi_ruxsatlari
    return bool(user.is_authenticated and (user.is_superuser or 'oqituvchilar' in foydalanuvchi_ruxsatlari(user)))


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
