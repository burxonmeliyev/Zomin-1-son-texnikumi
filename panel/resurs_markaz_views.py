"""
O'qituvchining resurslar markazi: yo'nalish → fan → natija → indikator → yuklash.

  /oqituvchi/resurslar/                                  — yo'nalish tanlash
  /oqituvchi/resurslar/yonalish/<pk>/                    — yo'nalish fanlari
  /oqituvchi/resurslar/fan/<pk>/                         — o'qitish natijalari
  /oqituvchi/resurslar/fan/<pk>/natija/<n>/              — indikatorlar
  /oqituvchi/resurslar/fan/<pk>/indikator/<kalit>/       — 7 bo'lim: yuklash va o'chirish

O'qituvchi faqat o'ziga biriktirilgan yo'nalish fanlarini boshqaradi (panel/yonalish.py).
"""

from pathlib import Path

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from akademik.models import Yonalish
from core import resurs_xizmat as xizmat
from core.models import FanResursi
from courses.models import RUXSAT_ETILGAN_KENGAYTMALAR

from .decorators import oqituvchi_kerak
from .forms import MAX_FAYL_MB, HavolalarForm
from .yonalish import fan_yoki_404, ruxsat_fanlar, yonalishlari


def _yonalishlar(user):
    """(hamma yo'nalishlar, o'qituvchiga biriktirilganlari)."""
    return list(Yonalish.objects.all()), list(yonalishlari(user).order_by('yaratilgan', 'pk'))


def _yol(user, fan=None, fm=None, natija=None):
    yol = [("Resurslar markazi", reverse('panel:resurslar'))]
    if fan:
        barcha, ozi = _yonalishlar(user)
        y = next((y for y in ozi if xizmat.yonalish_fanlari_qs(y, barcha).filter(pk=fan.pk).exists()), None)
        if y:
            yol.append((y.nomi, reverse('panel:resurs_yonalish', args=[y.pk])))
        yol.append((fm.nom, reverse('panel:resurs_fan', args=[fan.pk])))
    if natija:
        yol.append((f"{natija.raqami}-natija", reverse('panel:resurs_natija', args=[fan.pk, natija.raqami])))
    return yol


def _sahifa(request, sarlavha, yol, **ctx):
    ctx.update({'sarlavha': sarlavha, 'yol': yol[:-1], 'joriy_nom': yol[-1][0]})
    return render(request, 'panel/resurs_markaz.html', ctx)


@oqituvchi_kerak
def yonalishlar_sahifasi(request):
    barcha, ozi = _yonalishlar(request.user)
    return _sahifa(request, "Yo'nalishni tanlang", _yol(request.user),
                   kartalar=xizmat.yonalish_kartalari(
                       ozi, barcha, ruxsat_fanlar(request.user),
                       lambda y: reverse('panel:resurs_yonalish', args=[y.pk])),
                   bosh_matn="Sizga hali yo'nalish biriktirilmagan. Administratorga murojaat qiling.")


@oqituvchi_kerak
def yonalish(request, pk):
    barcha, ozi = _yonalishlar(request.user)
    y = next((y for y in ozi if y.pk == pk), None)
    if y is None:
        raise Http404
    fanlar = xizmat.yonalish_fanlari_qs(y, barcha, ruxsat_fanlar(request.user)).order_by('tartib', 'pk')
    return _sahifa(request, "Fanni tanlang", _yol(request.user) + [(y.nomi, None)],
                   kartalar=xizmat.fan_kartalari(fanlar, lambda f: reverse('panel:resurs_fan', args=[f.pk])),
                   bosh_matn="Bu yo'nalishda hali fanlar yo'q.")


@oqituvchi_kerak
def fan(request, pk):
    obj = fan_yoki_404(request, pk)
    fm = xizmat.fan_malumoti_ol(obj)
    return _sahifa(request, "O'qitish natijasini tanlang", _yol(request.user, obj, fm),
                   kartalar=xizmat.natija_kartalari(
                       obj, fm, lambda n: reverse('panel:resurs_natija', args=[obj.pk, n.raqami])),
                   tarkib_url=reverse('panel:dastur') if fm.modul else reverse('panel:tarkib', args=[obj.pk]),
                   bosh_matn="Bu fanda o'qitish natijalari hali kiritilmagan. Avval natija va indikator qo'shing.")


@oqituvchi_kerak
def natija(request, pk, raqam):
    obj = fan_yoki_404(request, pk)
    fm = xizmat.fan_malumoti_ol(obj)
    n = xizmat.natija_yoki_404(fm, raqam)
    return _sahifa(request, "Baholash indikatorini tanlang", _yol(request.user, obj, fm, n), matn=n.matni,
                   kartalar=xizmat.indikator_kartalari(
                       obj, fm, n, lambda k: reverse('panel:resurs_indikator', args=[obj.pk, k])))


def _yuklash(request, fan, kalit, bolim):
    """Fayllar va URL havolalar (ikkalasi birga ham mumkin)."""
    forma = HavolalarForm(request.POST)
    if not forma.is_valid():
        messages.error(request, " ".join(forma.errors.get('havolalar', [])))
        return
    fayllar, havolalar = request.FILES.getlist('fayllar'), forma.cleaned_data['havolalar']
    if not fayllar and not havolalar:
        messages.error(request, "Fayl tanlang yoki URL havola yozing.")
        return
    qoshildi, rad = 0, []
    for f in fayllar:
        if Path(f.name).suffix.lstrip('.').lower() not in RUXSAT_ETILGAN_KENGAYTMALAR:
            rad.append(f"{f.name} (ruxsat etilmagan tur)")
        elif f.size > MAX_FAYL_MB * 1024 * 1024:
            rad.append(f"{f.name} ({MAX_FAYL_MB} MB dan katta)")
        else:
            FanResursi.objects.create(fan=fan, indikator=kalit, bolim=bolim, fayl=f,
                                          sarlavha=Path(f.name).stem.replace('_', ' ')[:255])
            qoshildi += 1
    for sarlavha, url in havolalar:
        FanResursi.objects.create(fan=fan, indikator=kalit, bolim=bolim, sarlavha=sarlavha, havola=url)
        qoshildi += 1
    if qoshildi:
        messages.success(request, f"{qoshildi} ta resurs qo'shildi.")
    if rad:
        messages.error(request, "Yuklanmadi: " + "; ".join(rad))


@oqituvchi_kerak
def indikator(request, pk, kalit):
    obj = fan_yoki_404(request, pk)
    fm = xizmat.fan_malumoti_ol(obj)
    if request.method == 'POST':
        xizmat.kalit_joyi(fm, kalit)              # noto'g'ri kalitga yozilmaydi
        bolim = request.POST.get('bolim', '')
        if bolim not in xizmat.MARKAZ_BOLIM_BY_SLUG:
            raise Http404("Bunday bo'lim yo'q")
        if request.POST.get('amal') == 'ochirish':
            qiymat = request.POST.get('obyekt', '')
            r = get_object_or_404(FanResursi, pk=int(qiymat) if qiymat.isdigit() else 0, fan=obj, indikator=kalit)
            nom = r.sarlavha
            r.delete()
            messages.success(request, f"«{nom}» o'chirildi.")
        else:
            _yuklash(request, obj, kalit, bolim)
        return redirect(f"{request.path}?bolim={bolim}")
    ctx = xizmat.markaz(obj, fm, kalit, request.GET.get('bolim', ''))
    ind, mavzu = ctx['indikator'], ctx['mavzu_m']
    yol = _yol(request.user, obj, fm, ctx['natija'])
    if mavzu:
        if ind:
            yol.append((ind.kodi, reverse('panel:resurs_indikator', args=[obj.pk, ind.kalit])))
        yol.append((f"{mavzu.tartib}-mavzu", None))
    else:
        yol.append((ind.kodi if ind else "Resurslar", None))
    sayt_url = reverse('core:fan_mavzu', args=[fm.slug, mavzu.tartib]) if mavzu else ''
    return _sahifa(request, "Resurslarni yuklash", yol, markaz=True, fan_pk=obj.pk, boshqaruv=True, sayt_url=sayt_url,
                   matn=mavzu.nomi if mavzu else ind.matni if ind else ctx['natija'].matni,
                   ruxsat=', '.join(RUXSAT_ETILGAN_KENGAYTMALAR), max_mb=MAX_FAYL_MB, **ctx)
