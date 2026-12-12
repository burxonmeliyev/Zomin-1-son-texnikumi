"""O'qituvchi paneli: baholash kriteriyalarini tahrirlash va har bir bahoga amaliy topshiriq yuklash."""

from django.contrib import messages
from django.db import transaction
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.baholash import BAHOLAR
from core.fan_xizmat import fan_malumoti
from core.models import BahoTopshirigi, KasbFani
from courses.models import AmaliyMashq, BaholashIndikatori, BaholashKriteriyasi, Mavzu
from superadmin.models import AmalJurnali, jurnalga_yoz

from .decorators import oqituvchi_kerak
from .forms import BahoTopshirigiForm, TopshiriqYuklashForm
from .yonalish import fan_yoki_404, ruxsat_fanlar, tanlangan

TOPSHIRIQ_TURLARI = (AmaliyMashq.Turi.AMALIY, AmaliyMashq.Turi.MUSTAQIL)


def topshiriq_daraxti(request):
    """Topshiriq yuklash sahifasi: fan → o'qitish natijasi → indikator (har birida topshiriqlar soni)."""
    qs = ruxsat_fanlar(request.user)
    joriy = tanlangan(request)
    if joriy:
        qs = qs.filter(yonalish=joriy)
    modulli = {}
    for kalit in AmaliyMashq.objects.filter(turi__in=TOPSHIRIQ_TURLARI).values_list('mavzu__indikator_id', flat=True):
        modulli[str(kalit)] = modulli.get(str(kalit), 0) + 1
    baho = {}
    for fan_pk, kalit in BahoTopshirigi.objects.values_list('fan_id', 'indikator'):
        baho[fan_pk, kalit] = baho.get((fan_pk, kalit), 0) + 1
    fanlar = []
    for fan in qs:
        fm = fan_malumoti(fan)
        for n in fm.natijalar:
            for i in n.indikatorlar:
                i.topshiriq_soni = modulli.get(i.kalit, 0) if fm.modul else baho.get((fan.pk, i.kalit), 0)
        fanlar.append({'fan': fan, 'natijalar': fm.natijalar})
    return render(request, 'panel/topshiriq_yuklash.html', {'fanlar': fanlar})


@oqituvchi_kerak
def baholash(request):
    return topshiriq_daraxti(request)


@oqituvchi_kerak
def topshiriq_indikator(request, fan_pk, kalit):
    """Indikatorga topshiriq yuklash. Talaba uni «Topshiriqlar» bo'limida ko'radi va javob yuboradi."""
    fan = fan_yoki_404(request, fan_pk)
    if not fan.modul_ulangan:      # bu fanlarda topshiriq baho jadvaliga yuklanadi
        return redirect('panel:baholash_indikator', fan.pk, kalit)
    if not kalit.isdigit():
        raise Http404("Bunday indikator yo'q")
    indikator = get_object_or_404(BaholashIndikatori, pk=kalit)
    mavzular = Mavzu.objects.filter(indikator=indikator).order_by('tartib')
    form = TopshiriqYuklashForm(request.POST or None, request.FILES or None, mavzular=mavzular)
    if request.method == 'POST':
        if form.is_valid():
            mashq = form.save(commit=False)
            mashq.turi = AmaliyMashq.Turi.AMALIY
            mashq.tartib = mashq.mavzu.mashqlar.count() + 1
            mashq.save()
            jurnalga_yoz(request, AmalJurnali.Amal.OZGARTIRISH, "Topshiriq", f"{indikator.kodi}: {mashq.sarlavha}")
            messages.success(request, "Topshiriq yuklandi — talabalar uni «Topshiriqlar» bo'limida ko'radi.")
            return redirect('panel:topshiriq_indikator', fan.pk, kalit)
        messages.error(request, "Yuklanmadi — qizil bilan belgilangan maydonlarni tuzating.")
    return render(request, 'panel/topshiriq_indikator.html', {
        'kurs_fani': fan, 'indikator': indikator, 'form': form, 'mavzu_bor': mavzular.exists(),
        'topshiriqlar': AmaliyMashq.objects.filter(mavzu__indikator=indikator, turi__in=TOPSHIRIQ_TURLARI)
        .select_related('mavzu').annotate(javob_soni=Count('javoblar')).order_by('mavzu__tartib', 'tartib', 'id'),
    })


@oqituvchi_kerak
@require_POST
def topshiriq_ochirish(request, fan_pk, pk):
    fan = fan_yoki_404(request, fan_pk)
    if not fan.modul_ulangan:
        raise Http404
    mashq = get_object_or_404(AmaliyMashq, pk=pk, turi__in=TOPSHIRIQ_TURLARI)
    kalit = str(mashq.mavzu.indikator_id)
    if mashq.javoblar.exists():
        messages.error(request, "Bu topshiriqqa talabalar javob yuborgan — o'chirib bo'lmaydi.")
    else:
        jurnalga_yoz(request, AmalJurnali.Amal.OCHIRISH, "Topshiriq", mashq.sarlavha)
        mashq.delete()
        messages.success(request, "Topshiriq o'chirildi.")
    return redirect('panel:topshiriq_indikator', fan.pk, kalit)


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
