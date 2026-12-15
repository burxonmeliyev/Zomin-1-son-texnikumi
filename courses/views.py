"""
Talaba uchun o'quv sahifalari:
  /dastur/                     — yo'nalishlar
  /dastur/yonalish/<pk>/       — yo'nalish fanlari
  /dastur/fan/<pk>/            — fan natijalari va tanlangan natijaning mavzulari
  /dastur/natija/<raqam>/      — natija: indikatorlar, nazariy+amaliy va mustaqil ta'lim mavzulari, kriteriyalar
  /mavzu/<slug>/               — mavzu sahifasi
"""

from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.db.models.functions import Lower
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext

from .bolimlar import BOLIM_BY_SLUG, BOLIMLAR, bolimlar_holati
from core.models import BlogPost

from . import korish
from .models import (HTML_KENGAYTMALARI, Atama, BaholashIndikatori, BaholashKriteriyasi, Material, Mavzu,
                     OqitishNatijasi)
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
    """O'quv dasturi: faqat yo'nalishlar. Keyingi bosqichlar — fanlar, so'ng natija va mavzular."""
    from core.models import KasbFani
    from core.resurs_views import _yonalishlar
    from core.resurs_xizmat import yonalish_kartalari

    barcha, ruxsat = _yonalishlar(request)
    kartalar = yonalish_kartalari(ruxsat, barcha, KasbFani.objects.filter(faol=True),
                                  lambda y: reverse('courses:dastur_yonalish', args=[y.pk]))
    return render(request, 'courses/dastur.html', {
        'sarlavha': gettext("Yo'nalishni tanlang"), 'kartalar': kartalar,
        'bosh_matn': gettext("Hozircha yo'nalishlar yo'q."),
    })


def dastur_yonalish(request, pk):
    from core.models import KasbFani
    from core.resurs_views import _yonalishlar
    from core.resurs_xizmat import fan_kartalari, yonalish_fanlari_qs

    barcha, ruxsat = _yonalishlar(request)
    y = next((y for y in ruxsat if y.pk == pk), None)
    if y is None:
        raise Http404
    fanlar = yonalish_fanlari_qs(y, barcha, KasbFani.objects.filter(faol=True)).order_by('tartib', 'pk')
    return render(request, 'courses/dastur.html', {
        'sarlavha': gettext("Fanni tanlang"), 'yonalish': y,
        'kartalar': fan_kartalari(fanlar, lambda f: reverse('courses:dastur_fan', args=[f.pk])),
        'bosh_matn': gettext("Bu yo'nalishda hali fanlar yo'q."),
    })


def dastur_fan(request, pk):
    """Fanning natijalari; tanlangan natijaning (?natija=n) mavzulari yon tomonda."""
    from core.resurs_views import _fan
    from core.resurs_xizmat import fan_malumoti_ol

    obj, y = _fan(request, pk)
    fm = fan_malumoti_ol(obj)
    tanlangan = next((n for n in fm.natijalar if str(n.raqami) == request.GET.get('natija')),
                     fm.natijalar[0] if fm.natijalar else None)
    return render(request, 'courses/dastur.html', {
        'sarlavha': fm.nom, 'yonalish': y, 'fan': fm, 'tanlangan': tanlangan,
    })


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
    mashqlar = list(mavzu.mashqlar.filter(joylangan=True))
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


def _havola_kengaytmasi(havola):
    """URL manzilidagi fayl kengaytmasi (https://.../video.mp4?x=1 -> 'mp4') yoki ''."""
    from urllib.parse import urlparse
    yol = urlparse(havola or '').path.rsplit('/', 1)[-1]
    return yol.rsplit('.', 1)[-1].lower() if '.' in yol else ''


def _oz_saytimiz(havola):
    """Saytning o'z manzili: bunday sahifa sandbox'li oynada ochilmaydi (sandbox'dan chiqib ketish xavfi)."""
    from urllib.parse import urlparse

    from django.conf import settings
    host = (urlparse(havola).hostname or '').lower()
    hostlar = {h.lower().lstrip('.') for h in settings.ALLOWED_HOSTS if h != '*'} | {'localhost', '127.0.0.1'}
    return any(host == h or host.endswith('.' + h) for h in hostlar)


def _korinishga_tayyorlash(royxat):
    """
    Har bir materialga sahifada qanday ko'rsatilishini belgilaydi (rasm, video, pdf...).
    Fayl ham, URL havola ham sayt ichida ochiladi: `manba_url` — ko'rsatiladigan manzil.
    """
    for m in royxat:
        havola = bool(m.havola and not m.fayl)
        k = _havola_kengaytmasi(m.havola) if havola else m.kengaytma
        m.manba_url = m.havola if havola else (m.fayl.url if m.fayl else '')
        m.korinish = ('rasm' if k in RASM_KENGAYTMALARI - {'svg'} or (not havola and k == 'svg') else
                      'video' if k in VIDEO_KENGAYTMALARI else
                      'audio' if k in AUDIO_KENGAYTMALARI else
                      'pdf' if k == 'pdf' else
                      'html' if not havola and k in HTML_KENGAYTMALARI else 'fayl')
        if not havola and k in korish.OFIS_KENGAYTMALARI:      # PPTX / DOCX — PDF ga aylantirilib, sayt ichida ochiladi
            m.pdf_url = korish.tayyor_pdf_url(m)     # so'rov ichida aylantirilmaydi
            if not m.pdf_url:
                korish.fonda_tayyorla(m)             # fonda tayyorlanadi, keyingi ochishda tayyor bo'ladi
            else:
                m.korinish = 'pdf'
        elif k == 'pdf':
            m.pdf_url = m.manba_url
        if havola:
            m.joylash_url = korish.joylash_havolasi(m.havola)
            # Oddiy veb-sahifa ham sayt ichidagi oynada ochiladi (sayt ruxsat bersa)
            m.sahifa_url = (m.havola if m.korinish == 'fayl' and not m.joylash_url
                            and m.havola.startswith('https://') and not _oz_saytimiz(m.havola) else '')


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
            from panel.yonalish import bolimlarga_yuklash_url
            ctx.update({'dars_bolimlari': bolimlarga_yuklash_url(request.user, fan, dars.kalit,
                                                                 dars_bolimlari(fan, fm, dars, obj)),
                        'fan_pk': fan.pk})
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
    from core.fan_xizmat import modul_fani
    from panel.yonalish import bolimlarga_yuklash_url
    bolimlarga_yuklash_url(request.user, modul_fani(), ctx['mavzu'].pk, ctx['bolimlar'])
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
        'mashqlar': list(ctx['mavzu'].mashqlar.filter(joylangan=True)) if b['slug'] == 'baholash' else [],
    })
    ctx['test_bor'] = any(x.turi == 'test' for x in ctx['mashqlar'])
    from core.fan_xizmat import modul_fani
    from panel.yonalish import resurs_yuklash_url
    ctx['resurs_yuklash_url'] = resurs_yuklash_url(request.user, modul_fani(), ctx['mavzu'].pk, b['slug'])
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
# Ommaviy sahifa: sayt bo'yicha qidiruv
# ==========================================================================
def _qidiruv_soz(request, nom='q'):
    return (request.GET.get(nom) or '').strip()[:100]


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
