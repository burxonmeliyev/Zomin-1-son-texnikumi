"""Fan sahifalari: /fan/<slug>/, /fan/<slug>/natija/<n>/, /fan/<slug>/mavzu/<n>/ — barcha fanlar uchun bir xil."""

from django.http import Http404
from django.shortcuts import redirect, render

from .fan_xizmat import fan_malumoti, fan_topish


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


def fan_sahifa(request, slug):
    fm, fan = _fan_yoki_404(request, slug)
    return render(request, 'core/fan_sahifa.html', _umumiy(request, fm, fan))


def fan_natija(request, slug, raqam):
    fm, fan = _fan_yoki_404(request, slug)
    natija = fm.natija(raqam)
    if natija is None:
        raise Http404("Bunday natija yo'q")
    raqamlar = [n.raqami for n in fm.natijalar]
    i = raqamlar.index(raqam)
    ctx = _umumiy(request, fm, fan)
    ctx.update({
        'natija': natija,
        'oldingi': raqamlar[i - 1] if i > 0 else None,
        'keyingi': raqamlar[i + 1] if i + 1 < len(raqamlar) else None,
        # indikatorsiz mavzular (JSON fanlarda mavzu natijaga bog'lanadi) — natija darajasida ko'rsatiladi
        'natija_guruhlari': natija.guruhlar if not fm.modul else [],
    })
    return render(request, 'core/fan_natija.html', ctx)


def fan_mavzu(request, slug, tartib):
    fm, fan = _fan_yoki_404(request, slug)
    if fm.modul:       # to'liq modulli fanda mavzu sahifalari courses ilovasida
        from courses.models import Mavzu
        m = Mavzu.objects.filter(tartib=tartib).first()
        if m is None:
            raise Http404("Bunday mavzu yo'q")
        return redirect(m.get_absolute_url())
    mavzu = next((m for m in fm.mavzular if m.tartib == tartib), None)
    if mavzu is None:
        raise Http404("Bunday mavzu yo'q")
    i = fm.mavzular.index(mavzu)
    ctx = _umumiy(request, fm, fan)
    ctx.update({
        'mavzu': mavzu,
        'natija': fm.natija(mavzu.natija_raqami) if mavzu.natija_raqami else None,
        'oldingi': fm.mavzular[i - 1] if i > 0 else None,
        'keyingi': fm.mavzular[i + 1] if i + 1 < len(fm.mavzular) else None,
    })
    return render(request, 'core/fan_mavzu.html', ctx)
