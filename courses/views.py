"""
Talaba uchun o'quv sahifalari:
  /dastur/                     — 5 ta o'qitish natijasi (kartochkalar)
  /dastur/natija/<raqam>/      — natija: indikatorlar, nazariy+amaliy va mustaqil ta'lim mavzulari, kriteriyalar
  /mavzu/<slug>/               — mavzu sahifasi
"""

from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q, Sum
from django.db.models.functions import Lower
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .bolimlar import BOLIM_BY_SLUG, BOLIMLAR, bolimlar_holati
from core.models import BlogPost

from . import korish
from .models import Atama, BaholashIndikatori, BaholashKriteriyasi, Material, Mavzu, OqitishNatijasi
from django.utils.translation import gettext_lazy as _

T = Mavzu.MashgulotTuri

# Natija sahifasida mavzular ikki guruhga ajratiladi:
#   1) auditoriya mashg'ulotlari — nazariy va amaliy (laboratoriya, ishlab chiqarish ham) birga;
#   2) mustaqil ta'lim — alohida.
GURUHLAR = [
    ('auditoriya', _("Nazariy va amaliy mashg'ulotlar"), 'bi-journal-bookmark'),
    ('mustaqil', _("Mustaqil ta'lim"), 'bi-person-workspace'),
]


def dastur(request):
    natijalar = (
        OqitishNatijasi.objects
        .annotate(
            ind_soni=Count('indikatorlar', distinct=True),
            mavzu_soni=Count('indikatorlar__mavzular', distinct=True),
            tayyor_soni=Count('indikatorlar__mavzular', distinct=True,
                              filter=Q(indikatorlar__mavzular__holati=Mavzu.Holat.TAYYOR)),
        )
        .prefetch_related(Prefetch('indikatorlar', queryset=BaholashIndikatori.objects.only('kodi', 'natija')))
    )
    # Soatlarni turlar bo'yicha alohida hisoblaymiz (bir so'rovda JOIN ko'payib ketmasligi uchun)
    soatlar = {}
    for qator in (Mavzu.objects.filter(indikator__isnull=False)
                  .values('indikator__natija_id', 'mashgulot_turi').annotate(s=Sum('soat'))):
        soatlar.setdefault(qator['indikator__natija_id'], {})[qator['mashgulot_turi']] = qator['s']
    for n in natijalar:
        s = soatlar.get(n.pk, {})
        n.nazariy_soat = s.get(T.NAZARIY, 0)
        n.amaliy_soat = s.get(T.AMALIY, 0) + s.get(T.LABORATORIYA, 0) + s.get(T.ISHLAB_CHIQARISH, 0)
        n.mustaqil_soat = s.get(T.MUSTAQIL, 0)
        n.auditoriya_soat = n.nazariy_soat + n.amaliy_soat
        n.jami_soat = n.auditoriya_soat + n.mustaqil_soat
    return render(request, 'courses/dastur.html', {'natijalar': natijalar})


def natija(request, raqami):
    """Eski manzil /dastur/natija/<n>/ — to'liq modulli fanning yangi sahifasiga doimiy yo'naltiriladi."""
    from core.fan_xizmat import fan_slugi, modul_fani
    fan = modul_fani()
    if fan is None or not OqitishNatijasi.objects.filter(raqami=raqami).exists():
        raise Http404(_("Bunday natija yo'q"))
    return redirect('core:fan_natija', slug=fan_slugi(fan), raqam=raqami, permanent=True)


def _mavzu_konteksti(slug):
    mavzu = get_object_or_404(
        Mavzu.objects.select_related('indikator__natija').prefetch_related('materiallar'), slug=slug,
    )
    materiallar = list(mavzu.materiallar.all())
    kriteriyalar = list(mavzu.indikator.kriteriyalar.order_by('-baho')) if mavzu.indikator else []
    return {
        'mavzu': mavzu,
        'materiallar': materiallar,
        'kriteriyalar': kriteriyalar,
        'bolimlar': bolimlar_holati(mavzu, materiallar, bool(kriteriyalar)),
        'oldingi': Mavzu.objects.filter(tartib__lt=mavzu.tartib).order_by('-tartib').only('slug', 'nomi', 'tartib').first(),
        'keyingi': Mavzu.objects.filter(tartib__gt=mavzu.tartib).order_by('tartib').only('slug', 'nomi', 'tartib').first(),
    }


def _talaba_konteksti(request, ctx, bolim_slug=None):
    """
    Kirgan talaba uchun: o'qish holatini yozib boradi va sahifaga
    «O'rgandim» tugmasi, test va topshiriqlar holatini qo'shadi.
    """
    from talaba import servis
    from talaba.decorators import talabami
    from talaba.models import TestUrinish, TopshiriqJavobi

    if not talabami(request.user):
        return ctx
    mavzu = ctx['mavzu']
    holat = servis.bolimni_belgilash(request.user, mavzu, bolim_slug)
    mashqlar = list(mavzu.mashqlar.all())
    javoblar = {j.mashq_id: j for j in TopshiriqJavobi.objects.filter(user=request.user, mashq__mavzu=mavzu)}
    for x in mashqlar:
        x.javob = javoblar.get(x.pk)
    eng = TestUrinish.objects.filter(user=request.user, mavzu=mavzu).order_by('-foiz').first()
    ctx.update({
        'talaba_rejimi': True,
        'oqish': holat,
        'oqish_bolimlar': len(holat.korilgan_bolimlar),
        'test_savol_soni': sum(1 for x in mashqlar if x.turi == 'test'),
        'test_eng_yaxshi': eng.foiz if eng else None,
        'mavzu_topshiriqlari': [x for x in mashqlar if x.turi in servis.TOPSHIRIQ_TURLARI],
        'mashq_javoblari': javoblar,
    })
    return ctx


def _korinishga_tayyorlash(royxat):
    """Har bir materialga sahifada qanday ko'rsatilishini belgilaydi (rasm, video, pdf...)."""
    for m in royxat:
        k = m.kengaytma
        m.korinish = ('rasm' if k in RASM_KENGAYTMALARI else
                      'video' if k in VIDEO_KENGAYTMALARI else
                      'audio' if k in AUDIO_KENGAYTMALARI else
                      'pdf' if k == 'pdf' else 'fayl')
        if k in korish.OFIS_KENGAYTMALARI:      # PPTX / DOCX — PDF ga aylantirilib, sayt ichida ochiladi
            m.pdf_url = korish.tayyor_pdf_url(m)     # so'rov ichida aylantirilmaydi
            if not m.pdf_url:
                korish.fonda_tayyorla(m)             # fonda tayyorlanadi, keyingi ochishda tayyor bo'ladi
            else:
                m.korinish = 'pdf'
        elif k == 'pdf':
            m.pdf_url = m.fayl.url
        if m.havola and not m.fayl:
            m.joylash_url = korish.joylash_havolasi(m.havola)


def _talaba_mavzusi(request, ctx):
    from core.models import KasbFani

    from core.fan_xizmat import fan_malumoti, modul_fani
    from core.resurs_xizmat import dars_bolimlari

    obj = ctx['mavzu']
    fan = modul_fani()
    if fan:
        fm = fan_malumoti(fan)
        dars = next((m for m in fm.mavzular if m.kalit == str(obj.pk)), None)
        if dars:
            ctx.update({'dars_bolimlari': dars_bolimlari(fan, fm, dars, obj), 'fan_pk': fan.pk})
    yonalish = request.user.profil.joriy_yonalish
    ctx.update({
        'talaba_fani': KasbFani.objects.filter(modul_ulangan=True, faol=True, yonalish=yonalish).first()
        if yonalish else None,
    })
    return render(request, 'talaba/mavzu.html', ctx)


def mavzu(request, slug):
    """Mavzu sahifasi: talabaga barcha resurslar shu yerda, boshqalarga 7 ta bo'lim kartochkasi."""
    ctx = _talaba_konteksti(request, _mavzu_konteksti(slug))
    if ctx.get('talaba_rejimi'):
        return _talaba_mavzusi(request, ctx)
    return render(request, 'courses/mavzu.html', ctx)


RASM_KENGAYTMALARI = {'jpg', 'jpeg', 'png', 'gif', 'webp', 'svg'}   # svg — avval yuklanganlar uchun
VIDEO_KENGAYTMALARI = {'mp4', 'webm', 'mov'}
AUDIO_KENGAYTMALARI = {'mp3', 'wav'}


def mavzu_bolim(request, slug, bolim):
    """Mavzuning bitta bo'limi alohida sahifada."""
    b = BOLIM_BY_SLUG.get(bolim)
    if b is None:
        raise Http404(_("Bunday bo'lim yo'q"))
    ctx = _talaba_konteksti(request, _mavzu_konteksti(slug), b['slug'])
    royxat = [m for m in ctx['materiallar'] if m.turi in b['turlar']]
    _korinishga_tayyorlash(royxat)
    i = BOLIMLAR.index(b)
    ctx.update({
        'bolim': next(x for x in ctx['bolimlar'] if x['slug'] == b['slug']),
        'bolim_materiallari': royxat,
        'oldingi_bolim': BOLIMLAR[i - 1] if i > 0 else None,
        'keyingi_bolim': BOLIMLAR[i + 1] if i + 1 < len(BOLIMLAR) else None,
        'atamalar': ctx['mavzu'].atamalar.all() if b['slug'] == 'glossariy' else [],
        'mashqlar': list(ctx['mavzu'].mashqlar.all()) if b['slug'] == 'baholash' else [],
    })
    ctx['test_bor'] = any(x.turi == 'test' for x in ctx['mashqlar'])
    indikator = ctx['mavzu'].indikator
    if b['slug'] == 'baholash' and indikator:
        from core.baholash import jadval
        from core.fan_xizmat import modul_fani
        fan = modul_fani()
        if fan:
            ctx['baho_fan_pk'] = fan.pk
            ctx['baho_jadvali'] = jadval(fan.pk, str(indikator.pk), [
                (k.get_baho_display(), k.baho, k.tavsifi) for k in ctx['kriteriyalar']])
    if ctx.get('talaba_rejimi'):
        for x in ctx['mashqlar']:
            x.javob = ctx['mashq_javoblari'].get(x.pk)
        korilgan = set(ctx['oqish'].korilgan_bolimlar)
        for x in ctx['bolimlar']:
            x['korilgan'] = x['slug'] in korilgan
    return render(request, 'courses/mavzu_bolim.html', ctx)


# ==========================================================================
# Ommaviy sahifalar: glossariy, media kutubxona, sayt bo'yicha qidiruv
# ==========================================================================
# Har doim ko'rinadigan tablar; qolgan turlar materiali bo'lsa qo'shiladi
ASOSIY_MEDIA_TURLARI = [
    Material.Turi.VIDEO, Material.Turi.AUDIO, Material.Turi.ANIMATSIYA,
    Material.Turi.TAQDIMOT, Material.Turi.PLAKAT, Material.Turi.RASM,
]


def _qidiruv_soz(request, nom='q'):
    return (request.GET.get(nom) or '').strip()[:100]


def glossariy(request):
    """Barcha mavzular atamalari — alifbo bo'yicha guruhlangan lug'at."""
    q = _qidiruv_soz(request)
    atamalar = Atama.objects.select_related('mavzu').order_by(Lower('atama'))
    if q:
        atamalar = atamalar.filter(Q(atama__icontains=q) | Q(tarifi__icontains=q) | Q(inglizcha__icontains=q))
    harflar = {}
    for a in atamalar:
        harflar.setdefault((a.atama[:1] or '#').upper(), []).append(a)
    return render(request, 'courses/glossariy.html', {
        'joriy': 'glossariy', 'q': q, 'harflar': sorted(harflar.items()),
        'jami': sum(len(v) for v in harflar.values()),
    })


def media_kutubxona(request):
    """Barcha mavzulardagi video, taqdimot, texnologik xarita, plakat va boshqa materiallar bitta joyda."""
    turi = request.GET.get('turi', '')
    q = _qidiruv_soz(request)
    qs = Material.objects.select_related('mavzu')
    soni = dict(qs.order_by().values_list('turi').annotate(n=Count('id')))
    if turi in Material.Turi.values:
        qs = qs.filter(turi=turi)
    else:
        turi = ''
    if q:
        qs = qs.filter(Q(sarlavha__icontains=q) | Q(izoh__icontains=q) | Q(mavzu__nomi__icontains=q))
    sahifa = Paginator(qs, 24).get_page(request.GET.get('sahifa'))
    for m in sahifa:
        k = m.kengaytma
        m.korinish = ('rasm' if k in RASM_KENGAYTMALARI else
                      'video' if k in VIDEO_KENGAYTMALARI else
                      'audio' if k in AUDIO_KENGAYTMALARI else
                      'pdf' if k == 'pdf' else
                      'youtube' if m.youtube_id else 'fayl')
    return render(request, 'courses/media.html', {
        'joriy': 'media', 'sahifa': sahifa, 'turi': turi, 'q': q,
        'turlar': [(t.value, t.label, soni.get(t.value, 0)) for t in Material.Turi
                   if t in ASOSIY_MEDIA_TURLARI or soni.get(t.value) or t.value == turi],
        'jami': sum(soni.values()),
    })


def qidiruv(request):
    """Sayt bo'yicha qidiruv: mavzular, atamalar, materiallar, blog."""
    q = _qidiruv_soz(request)
    natijalar = {}
    if len(q) >= 2:
        natijalar = {
            'mavzular': list(Mavzu.objects.filter(
                Q(nomi__icontains=q) | Q(maqsad__icontains=q) | Q(reja__icontains=q)
                | Q(bayon__icontains=q) | Q(nazorat_savollari__icontains=q)
            ).order_by('tartib')[:30]),
            'atamalar': list(Atama.objects.select_related('mavzu').filter(
                Q(atama__icontains=q) | Q(tarifi__icontains=q) | Q(inglizcha__icontains=q)
            ).order_by(Lower('atama'))[:30]),
            'materiallar': list(Material.objects.select_related('mavzu').filter(
                Q(sarlavha__icontains=q) | Q(izoh__icontains=q)
            )[:30]),
            'postlar': list(BlogPost.objects.chop_etilgan().filter(
                Q(sarlavha__icontains=q) | Q(qisqacha__icontains=q) | Q(matn__icontains=q)
            )[:10]),
        }
    return render(request, 'courses/qidiruv.html', {
        'joriy': 'qidiruv', 'q': q, 'natijalar': natijalar,
        'jami': sum(len(v) for v in natijalar.values()),
    })
