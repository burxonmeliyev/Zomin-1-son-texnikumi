"""O'qituvchi paneli: baholash kriteriyalarini tahrirlash va har bir bahoga amaliy topshiriq yuklash."""

from django.contrib import messages
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from core.baholash import BAHOLAR
from core.fan_xizmat import fan_malumoti
from core.models import BahoTopshirigi, KasbFani
from courses.models import BaholashIndikatori, BaholashKriteriyasi
from superadmin.models import AmalJurnali, jurnalga_yoz

from .decorators import oqituvchi_kerak
from .forms import BahoTopshirigiForm
from .yonalish import fan_yoki_404, ruxsat_fanlar, tanlangan


@oqituvchi_kerak
def baholash(request):
    qs = ruxsat_fanlar(request.user)
    joriy = tanlangan(request)
    if joriy:
        qs = qs.filter(yonalish=joriy)
    return render(request, 'panel/baholash.html', {'fanlar': qs})


@oqituvchi_kerak
def baholash_fan(request, fan_pk):
    fan = fan_yoki_404(request, fan_pk)
    fm = fan_malumoti(fan)
    soni = {}
    for kalit in BahoTopshirigi.objects.filter(fan=fan).values_list('indikator', flat=True):
        soni[kalit] = soni.get(kalit, 0) + 1
    for n in fm.natijalar:
        for i in n.indikatorlar:
            i.topshiriq_soni = soni.get(i.kalit, 0)
    return render(request, 'panel/baholash_fan.html', {'kurs_fani': fan, 'fm': fm})


def _kriteriyalarni_saqlash(fan, modulli, kalit, matnlar):
    """matnlar — {baho: matn}. Bo'sh matn kriteriyani o'chiradi."""
    if modulli:
        indikator = get_object_or_404(BaholashIndikatori, pk=kalit)
        for baho, matn in matnlar.items():
            if matn:
                BaholashKriteriyasi.objects.update_or_create(indikator=indikator, baho=baho, defaults={'tavsifi': matn})
            else:
                BaholashKriteriyasi.objects.filter(indikator=indikator, baho=baho).delete()
        return
    fan = KasbFani.objects.select_for_update().get(pk=fan.pk)
    for ind in fan.panel.get('indikatorlar') or []:
        if str(ind.get('id')) == kalit:
            ind['kriteriyalar'] = {str(b): m for b, m in matnlar.items() if m}
    fan.save(update_fields=['panel'])


@oqituvchi_kerak
def baholash_indikator(request, fan_pk, kalit):
    fan = fan_yoki_404(request, fan_pk)
    fm = fan_malumoti(fan)
    indikator = next((i for n in fm.natijalar for i in n.indikatorlar if i.kalit == kalit), None)
    if indikator is None:
        raise Http404("Bunday indikator yo'q")

    kriteriyalar = {b: m for _, b, m in indikator.kriteriyalar}
    mavjud = {t.baho: t for t in BahoTopshirigi.objects.filter(fan=fan, indikator=kalit)}
    formalar = [
        BahoTopshirigiForm(
            request.POST or None, request.FILES or None, prefix=f'b{b.value}',
            instance=mavjud.get(b.value) or BahoTopshirigi(fan=fan, indikator=kalit, baho=b.value),
            initial={'kriteriya': kriteriyalar.get(b.value, '')},
        )
        for b in BAHOLAR
    ]
    if request.method == 'POST':
        if all([f.is_valid() for f in formalar]):
            with transaction.atomic():
                _kriteriyalarni_saqlash(fan, fm.modul, kalit,
                                        {f.instance.baho: f.cleaned_data['kriteriya'].strip() for f in formalar})
                for f in formalar:
                    if not f.bosh:
                        f.save()
                    elif f.instance.pk:
                        f.instance.delete()
            jurnalga_yoz(request, AmalJurnali.Amal.OZGARTIRISH, "Baholash", f"{fan.nom}: {indikator.kodi}")
            messages.success(request, f"{indikator.kodi} indikatori bo'yicha baholash saqlandi.")
            return redirect('panel:baholash_fan', fan.pk)
        messages.error(request, "Saqlanmadi — qizil bilan belgilangan maydonlarni tuzating.")
    return render(request, 'panel/baholash_indikator.html', {
        'kurs_fani': fan, 'indikator': indikator, 'bloklar': list(zip(BAHOLAR, formalar)),
    })
