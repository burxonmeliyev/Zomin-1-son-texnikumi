"""Fan sahifalari: /fan/<slug>/, /fan/<slug>/natija/<n>/, /fan/<slug>/mavzu/<n>/ — barcha fanlar uchun bir xil."""

from django.http import Http404
from django.shortcuts import redirect, render

from talaba.ketma_ketlik import mavzu_qadami

from .baholash import indikatorlarga_biriktir
from .fan_xizmat import fan_malumoti, fan_topish, mavzu_bolimlari, pasport_qatorlari
from .resurs_xizmat import dars_bolimlari


def _fan_yoki_404(request, slug):
    """Fan va uning ma'lumoti. Bosh sahifada yashirilgan fanni faqat boshqaruvchilar ko'radi."""
    from .views import _fan_boshqara_oladi
    fan = fan_topish(slug)
    if fan is None or (not fan.faol and not _fan_boshqara_oladi(request.user)):
        raise Http404("Bunday fan yo'q")
    return fan_malumoti(fan, slug), fan


def _umumiy(request, fm, fan):
    from .views import _fan_boshqara_oladi
    return {'fan': fm, 'fan_obj': fan, 'kasb_boshqaruv': _fan_boshqara_oladi(request.user)}


def _panel_konteksti(request, fm, fan):
    """Fan paneli (barcha fanlar uchun bir xil): pasport, resurs tarkibi, yangiliklar."""
    from .blog import blog_boshqara_oladi
    from .context_processors import sayt_malumoti
    from .models import BlogPost
    from .views import RESURS_TARKIBI
    ctx = _umumiy(request, fm, fan)
    ctx.update(sayt_malumoti(request))
    tarkib = [dict(b) for b in RESURS_TARKIBI]
    tarkib[0]['url'] = fm.url                    # «Mavzular to'plami» — shu fanning o'z sahifasi
    ctx.update({
        'pasport': pasport_qatorlari(fm, ctx['sayt'], ctx['modul']),
        'tarkib': tarkib,
        'blog_postlar': BlogPost.objects.chop_etilgan().select_related('muallif')[:3],
        'blog_boshqaruv': blog_boshqara_oladi(request.user),
    })
    return ctx


def fan_sahifa(request, slug):
    fm, fan = _fan_yoki_404(request, slug)
    ctx = _panel_konteksti(request, fm, fan)
    if request.GET.get('oyna'):          # bosh sahifadagi oyna faqat panelni so'raydi
        return render(request, 'core/_fan_dashboard.html', ctx)
    ctx['sahifada'] = True
    return render(request, 'core/fan_sahifa.html', ctx)


def fan_natija(request, slug, raqam):
    fm, fan = _fan_yoki_404(request, slug)
    natija = fm.natija(raqam)
    if natija is None:
        raise Http404("Bunday natija yo'q")
    raqamlar = [n.raqami for n in fm.natijalar]
    i = raqamlar.index(raqam)
    indikatorlarga_biriktir(fan.pk, natija.indikatorlar)
    ctx = _umumiy(request, fm, fan)
    ctx.update({
        'natija': natija,
        'oldingi': raqamlar[i - 1] if i > 0 else None,
        'keyingi': raqamlar[i + 1] if i + 1 < len(raqamlar) else None,
        # indikatorsiz mavzular (JSON fanlarda mavzu natijaga bog'lanadi) — natija darajasida ko'rsatiladi
        'natija_guruhlari': natija.guruhlar if not natija.indikatorlar else [],
        'taxminiy_taqsimot': not fm.modul and bool(natija.indikatorlar),
    })
    return render(request, 'core/fan_natija.html', ctx)


def _mavzu_konteksti(request, slug, tartib):
    """JSON fan mavzusi uchun umumiy kontekst. To'liq modulli fanda (None, redirect) qaytariladi."""
    fm, fan = _fan_yoki_404(request, slug)
    if fm.modul:       # to'liq modulli fanda mavzu sahifalari courses ilovasida
        from courses.models import Mavzu
        m = Mavzu.objects.filter(tartib=tartib).first()
        if m is None:
            raise Http404("Bunday mavzu yo'q")
        return None, m
    mavzu = next((m for m in fm.mavzular if m.tartib == tartib), None)
    if mavzu is None:
        raise Http404("Bunday mavzu yo'q")
    natija = fm.natija(mavzu.natija_raqami) if mavzu.natija_raqami else None
    indikator = next((i for i in natija.indikatorlar if i.kodi == mavzu.indikator_kodi), None) if natija else None
    i = fm.mavzular.index(mavzu)
    ctx = _umumiy(request, fm, fan)
    ctx.update({
        'mavzu': mavzu, 'natija': natija, 'indikator': indikator,
        'bolimlar': mavzu_bolimlari(fm, indikator),
        'qadam': mavzu_qadami(request.user, fan, fm, tartib),
        'oldingi': fm.mavzular[i - 1] if i > 0 else None,
        'keyingi': fm.mavzular[i + 1] if i + 1 < len(fm.mavzular) else None,
    })
    return ctx, None


def fan_mavzu(request, slug, tartib):
    ctx, modulli = _mavzu_konteksti(request, slug, tartib)
    if ctx is None:
        return redirect(modulli.get_absolute_url())
    from panel.yonalish import bolimlarga_yuklash_url
    ctx['dars_bolimlari'] = bolimlarga_yuklash_url(request.user, ctx['fan_obj'], ctx['mavzu'].kalit,
                                                   dars_bolimlari(ctx['fan_obj'], ctx['fan'], ctx['mavzu']))
    return render(request, 'core/fan_mavzu.html', ctx)


def fan_mavzu_bolim(request, slug, tartib, bolim):
    from courses.bolimlar import BOLIMLAR
    ctx, modulli = _mavzu_konteksti(request, slug, tartib)
    if ctx is None:
        from django.urls import reverse
        return redirect(reverse('courses:mavzu_bolim', args=[modulli.slug, bolim]))
    tanlangan = next((b for b in ctx['bolimlar'] if b['slug'] == bolim), None)
    if tanlangan is None:
        raise Http404("Bunday bo'lim yo'q")
    i = [b['slug'] for b in BOLIMLAR].index(bolim)
    if bolim == 'baholash' and ctx['indikator']:
        indikatorlarga_biriktir(ctx['fan_obj'].pk, [ctx['indikator']])
    from panel.yonalish import resurs_yuklash_url
    dars = next((b for b in dars_bolimlari(ctx['fan_obj'], ctx['fan'], ctx['mavzu']) if b['slug'] == bolim), None)
    ctx.update({
        'bolim': tanlangan,
        'yuklangan_resurslar': dars['resurslar'] if dars else [],
        'resurs_yuklash_url': resurs_yuklash_url(request.user, ctx['fan_obj'], ctx['mavzu'].kalit, bolim),
        'oldingi_bolim': ctx['bolimlar'][i - 1] if i > 0 else None,
        'keyingi_bolim': ctx['bolimlar'][i + 1] if i + 1 < len(ctx['bolimlar']) else None,
    })
    return render(request, 'core/fan_mavzu_bolim.html', ctx)
