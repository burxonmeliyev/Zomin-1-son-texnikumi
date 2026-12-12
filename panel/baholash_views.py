"""O'qituvchi paneli: baholash kriteriyalarini tahrirlash va har bir bahoga amaliy topshiriq yuklash."""

from django.contrib import messages
from django.db import transaction
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.baholash import BAHOLAR
from core.fan_xizmat import fan_malumoti
from core.models import BahoTopshirigi, FanResursi, KasbFani
from core.resurs_xizmat import MAVZU_PREFIKSI, mavzu_joyi
from courses.models import AmaliyMashq, BaholashIndikatori, BaholashKriteriyasi
from superadmin.models import AmalJurnali, jurnalga_yoz

from .decorators import oqituvchi_kerak
from .forms import BahoTopshirigiForm, MavzuTopshirigiForm
from .yonalish import FAN_SESSIYA_KALITI, fan_yoki_404, ruxsat_fanlar, tanlangan

TOPSHIRIQ_TURLARI = (AmaliyMashq.Turi.AMALIY, AmaliyMashq.Turi.MUSTAQIL)
TOPSHIRIQ_PREFIKSI = 'Topshiriq: '      # mavzuga o'qituvchi yuklaydigan bitta topshiriq


def _mavzu_resurslari(fan, kalit):
    """Modulsiz fanda mavzu topshirig'i: dars sahifasining «Baholash» bo'limidagi fayl va havola."""
    return FanResursi.objects.filter(fan=fan, indikator=f'{MAVZU_PREFIKSI}{kalit}', bolim='baholash',
                                     sarlavha__startswith=TOPSHIRIQ_PREFIKSI)


def _topshiriqli_mavzular(fan, modulli):
    """Topshiriq yuklangan mavzularning kalitlari."""
    if modulli:
        return {str(pk) for pk in AmaliyMashq.objects.filter(
            turi=AmaliyMashq.Turi.AMALIY, sarlavha__startswith=TOPSHIRIQ_PREFIKSI).values_list('mavzu_id', flat=True)}
    return {k.removeprefix(MAVZU_PREFIKSI) for k in FanResursi.objects.filter(
        fan=fan, bolim='baholash', sarlavha__startswith=TOPSHIRIQ_PREFIKSI).values_list('indikator', flat=True)}


def topshiriq_daraxti(request):
    """Topshiriq yuklash sahifasi: fan → o'qitish natijasi → indikator va uning mavzulari."""
    qs = ruxsat_fanlar(request.user)
    joriy = tanlangan(request)
    if joriy:
        qs = qs.filter(yonalish=joriy)
    ochiq_fan, ochiq_natija = request.GET.get('fan', ''), request.GET.get('natija', '')
    fanlar, tanlangan_fan = [], None
    for fan in qs:
        fm = fan_malumoti(fan)
        bor = _topshiriqli_mavzular(fan, fm.modul)
        for m in fm.mavzular:
            m.topshiriq_bor = m.kalit in bor
        ochiq = str(fan.pk) == ochiq_fan
        if ochiq:
            tanlangan_fan = fan
            request.session[FAN_SESSIYA_KALITI] = fan.pk
        fanlar.append({'fan': fan, 'natijalar': fm.natijalar, 'ochiq': ochiq,
                       'boshqa_mavzular': [m for m in fm.mavzular if not m.natija_raqami]})
    return render(request, 'panel/topshiriq_yuklash.html', {
        'fanlar': fanlar, 'kurs_fani': tanlangan_fan, 'ochiq_natija': ochiq_natija,
    })


@oqituvchi_kerak
def baholash(request):
    return topshiriq_daraxti(request)


def _fan_mavzusi(request, fan_pk, kalit):
    fan = fan_yoki_404(request, fan_pk)
    fm = fan_malumoti(fan)
    mavzu = next((m for m in fm.mavzular if m.kalit == kalit), None)
    if mavzu is None:
        raise Http404("Bunday mavzu yo'q")
    return fan, fm, mavzu


@oqituvchi_kerak
def topshiriq_mavzu(request, fan_pk, kalit):
    """Mavzuga bitta topshiriq: fayl va/yoki URL. Qayta saqlansa — eskisi almashtiriladi."""
    fan, fm, mavzu = _fan_mavzusi(request, fan_pk, kalit)
    natija, indikator = mavzu_joyi(fm, mavzu)
    sarlavha = f"{TOPSHIRIQ_PREFIKSI}{mavzu.nomi}"[:255]
    mashq = fayl = None
    havola = ''
    if fm.modul:
        mashq = AmaliyMashq.objects.filter(mavzu_id=int(kalit), turi=AmaliyMashq.Turi.AMALIY,
                                           sarlavha__startswith=TOPSHIRIQ_PREFIKSI).first()
        if mashq:
            fayl, havola = mashq.fayl or None, mashq.havola
    else:
        resurslar = list(_mavzu_resurslari(fan, kalit))
        fayl = next((r.fayl for r in resurslar if r.fayl), None)
        havola = next((r.havola for r in resurslar if r.havola), '')

    form = MavzuTopshirigiForm(request.POST or None, request.FILES or None, initial={'havola': havola})
    if request.method == 'POST':
        if form.is_valid():
            yangi_fayl, yangi_havola = form.cleaned_data['fayl'], form.cleaned_data['havola']
            if not (yangi_fayl or yangi_havola or fayl):
                form.add_error(None, "Fayl tanlang yoki URL havola yozing.")
            elif fm.modul:
                if mashq is None:
                    mashq = AmaliyMashq(mavzu_id=int(kalit), turi=AmaliyMashq.Turi.AMALIY,
                                        topshiriq="Topshiriq ilova qilingan fayl yoki havolada.",
                                        tartib=AmaliyMashq.objects.filter(mavzu_id=int(kalit)).count() + 1)
                mashq.sarlavha, mashq.havola = sarlavha, yangi_havola
                if yangi_fayl:
                    mashq.fayl = yangi_fayl
                mashq.save()
            else:
                umumiy = {'fan': fan, 'indikator': f'{MAVZU_PREFIKSI}{kalit}', 'bolim': 'baholash',
                          'sarlavha': sarlavha}
                with transaction.atomic():
                    if yangi_fayl:
                        for r in _mavzu_resurslari(fan, kalit).exclude(fayl=''):
                            r.delete()
                        FanResursi.objects.create(fayl=yangi_fayl, **umumiy)
                    if yangi_havola != havola:
                        for r in _mavzu_resurslari(fan, kalit).exclude(havola=''):
                            r.delete()
                        if yangi_havola:
                            FanResursi.objects.create(havola=yangi_havola, **umumiy)
        if form.is_valid():
            jurnalga_yoz(request, AmalJurnali.Amal.OZGARTIRISH, "Topshiriq", f"{fan.nom}: {mavzu.nomi}"[:255])
            messages.success(request, "Topshiriq saqlandi — talabalar uni dars sahifasida ko'radi.")
            return redirect('panel:topshiriq_mavzu', fan.pk, kalit)
        messages.error(request, "Yuklanmadi — qizil bilan belgilangan xatoni tuzating.")

    boshqalar = []
    if fm.modul:
        boshqalar = (AmaliyMashq.objects.filter(mavzu_id=int(kalit), turi__in=TOPSHIRIQ_TURLARI)
                     .exclude(pk=mashq.pk if mashq else None)
                     .annotate(javob_soni=Count('javoblar')).order_by('tartib', 'id'))
    return render(request, 'panel/topshiriq_mavzu.html', {
        'kurs_fani': fan, 'mavzu': mavzu, 'natija': natija, 'indikator': indikator, 'form': form,
        'fayl': fayl, 'havola': havola, 'bor': bool(fayl or havola), 'boshqalar': boshqalar,
    })


@oqituvchi_kerak
@require_POST
def mavzu_topshirigini_ochirish(request, fan_pk, kalit):
    fan, fm, mavzu = _fan_mavzusi(request, fan_pk, kalit)
    if fm.modul:
        qs = AmaliyMashq.objects.filter(mavzu_id=int(kalit), turi=AmaliyMashq.Turi.AMALIY,
                                        sarlavha__startswith=TOPSHIRIQ_PREFIKSI)
        if qs.filter(javoblar__isnull=False).exists():
            messages.error(request, "Bu topshiriqqa talabalar javob yuborgan — o'chirib bo'lmaydi.")
            return redirect('panel:topshiriq_mavzu', fan.pk, kalit)
    else:
        qs = _mavzu_resurslari(fan, kalit)
    for obj in qs:
        obj.delete()
    jurnalga_yoz(request, AmalJurnali.Amal.OCHIRISH, "Topshiriq", f"{fan.nom}: {mavzu.nomi}"[:255])
    messages.success(request, "Topshiriq o'chirildi.")
    return redirect('panel:topshiriq_mavzu', fan.pk, kalit)


@oqituvchi_kerak
@require_POST
def topshiriq_ochirish(request, fan_pk, pk):
    fan = fan_yoki_404(request, fan_pk)
    if not fan.modul_ulangan:
        raise Http404
    mashq = get_object_or_404(AmaliyMashq, pk=pk, turi__in=TOPSHIRIQ_TURLARI)
    kalit = str(mashq.mavzu_id)
    if mashq.javoblar.exists():
        messages.error(request, "Bu topshiriqqa talabalar javob yuborgan — o'chirib bo'lmaydi.")
    else:
        jurnalga_yoz(request, AmalJurnali.Amal.OCHIRISH, "Topshiriq", mashq.sarlavha)
        mashq.delete()
        messages.success(request, "Topshiriq o'chirildi.")
    return redirect('panel:topshiriq_mavzu', fan.pk, kalit)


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
