"""
Resurslarni ko'rish bo'limi:

  /resurslar/                                  — yo'nalish tanlash
  /resurslar/yonalish/<pk>/                    — yo'nalish fanlari
  /resurslar/fan/<pk>/                         — fanning o'qitish natijalari
  /resurslar/fan/<pk>/natija/<n>/              — natija indikatorlari
  /resurslar/fan/<pk>/indikator/<kalit>/       — resurslar markazi (7 bo'lim)

Kirgan talaba faqat o'z yo'nalishini ko'radi (talaba/yonalish.py qoidasi bilan bir xil).
"""

from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _

from akademik.models import Yonalish
from talaba.yonalish import request_holati

from . import resurs_xizmat as xizmat
from .models import KasbFani


def _yonalishlar(request):
    """(hamma faol yo'nalishlar, shu foydalanuvchiga ko'rinadiganlari)."""
    barcha = list(Yonalish.objects.filter(faol=True).order_by('yaratilgan', 'pk'))
    holat = request_holati(request)
    if holat is None:
        return barcha, barcha
    return barcha, [y for y in barcha if holat.yonalish and y.pk == holat.yonalish.pk]


def _fan(request, pk):
    """Faqat faol va shu foydalanuvchiga ko'rinadigan yo'nalishdagi fan; aks holda 404."""
    fan = get_object_or_404(KasbFani, pk=pk, faol=True)
    barcha, ruxsat = _yonalishlar(request)
    yonalish = next((y for y in ruxsat
                     if xizmat.yonalish_fanlari_qs(y, barcha).filter(pk=fan.pk).exists()), None)
    if yonalish is None and (request_holati(request) is not None or fan.yonalish_id):
        raise Http404
    return fan, yonalish


def _yol(yonalish=None, fan=None, natija=None):
    """Joylashuv zanjiri: [(nomi, url)]."""
    yol = [(_("Resurslar"), reverse('core:resurslar'))]
    if yonalish:
        yol.append((yonalish.nomi, reverse('core:resurs_yonalish', args=[yonalish.pk])))
    if fan:
        yol.append((fan.nom, reverse('core:resurs_fan', args=[fan.pk])))
    if natija:
        yol.append((_("%(n)s-natija") % {'n': natija.raqami},
                    reverse('core:resurs_natija', args=[fan.pk, natija.raqami])))
    return yol


def _sahifa(request, sarlavha, yol, **ctx):
    ctx.update({'sarlavha': sarlavha, 'yol': yol[:-1], 'joriy_nom': yol[-1][0]})
    return render(request, 'resurs/sahifa.html', ctx)


def resurslar(request):
    barcha, ruxsat = _yonalishlar(request)
    if request_holati(request) is not None and len(ruxsat) == 1:     # talabada bitta yo'nalish — darhol fanlari
        return redirect('core:resurs_yonalish', ruxsat[0].pk)
    return _sahifa(request, _("Yo'nalishni tanlang"), _yol(),
                   kartalar=xizmat.yonalish_kartalari(
                       ruxsat, barcha, KasbFani.objects.filter(faol=True),
                       lambda y: reverse('core:resurs_yonalish', args=[y.pk])),
                   bosh_matn=_("Hozircha yo'nalishlar yo'q."))


def yonalish(request, pk):
    barcha, ruxsat = _yonalishlar(request)
    y = next((y for y in ruxsat if y.pk == pk), None)
    if y is None:
        raise Http404
    fanlar = xizmat.yonalish_fanlari_qs(y, barcha, KasbFani.objects.filter(faol=True)).order_by('tartib', 'pk')
    return _sahifa(request, _("Fanni tanlang"), _yol(y),
                   kartalar=xizmat.fan_kartalari(fanlar, lambda f: reverse('core:resurs_fan', args=[f.pk])),
                   bosh_matn=_("Bu yo'nalishda hali fanlar yo'q."))


def fan(request, pk):
    obj, y = _fan(request, pk)
    fm = xizmat.fan_malumoti_ol(obj)
    return _sahifa(request, _("O'qitish natijasini tanlang"), _yol(y, fm),
                   kartalar=xizmat.natija_kartalari(
                       obj, fm, lambda n: reverse('core:resurs_natija', args=[obj.pk, n.raqami])),
                   havolalar=fm.resurslar, bosh_matn=_("Bu fanda o'qitish natijalari hali kiritilmagan."))


def natija(request, pk, raqam):
    obj, y = _fan(request, pk)
    fm = xizmat.fan_malumoti_ol(obj)
    n = xizmat.natija_yoki_404(fm, raqam)
    return _sahifa(request, _("Baholash indikatorini tanlang"), _yol(y, fm, n), matn=n.matni,
                   kartalar=xizmat.indikator_kartalari(
                       obj, fm, n, lambda k: reverse('core:resurs_indikator', args=[obj.pk, k])))


def indikator(request, pk, kalit):
    obj, y = _fan(request, pk)
    fm = xizmat.fan_malumoti_ol(obj)
    ctx = xizmat.markaz(obj, fm, kalit, request.GET.get('bolim', ''))
    ind, mavzu = ctx['indikator'], ctx['mavzu_m']
    yol = _yol(y, fm, ctx['natija'])
    if mavzu:
        yol.append((_("%(n)s-mavzu") % {'n': mavzu.tartib}, None))
    else:
        yol.append((ind.kodi if ind else _("Resurslar"), None))
    return _sahifa(request, _("Resurslar markazi"), yol, markaz=True, fan_pk=obj.pk,
                   matn=mavzu.nomi if mavzu else ind.matni if ind else ctx['natija'].matni, **ctx)
