"""
Resurslar markazi: har bir mavzuning 7 bo'limiga resurs yuklash.

  /oqituvchi/resurslar/                         — barcha mavzular × 7 bo'lim jadvali
  /oqituvchi/resurslar/<mavzu>/<bolim>/         — bitta bo'lim: ro'yxat + yuklash formasi
"""

from pathlib import Path

from django.contrib import messages
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from courses.bolimlar import BOLIM_BY_SLUG, BOLIMLAR, bolim_sonlari
from courses.models import RUXSAT_ETILGAN_KENGAYTMALAR, AmaliyMashq, Atama, Material, Mavzu, OqitishNatijasi

from .decorators import oqituvchi_kerak
from .forms import MAX_FAYL_MB, AtamaForm, HavolalarForm, MashqForm, MaterialForm, OmmaviyAtamaForm


@oqituvchi_kerak
def resurslar(request):
    qs = Mavzu.objects.select_related('indikator__natija').order_by('tartib')
    f = {k: request.GET.get(k, '') for k in ('natija', 'turi', 'q')}
    if f['natija'].isdigit():
        qs = qs.filter(indikator__natija__raqami=int(f['natija']))
    if f['turi'] in Mavzu.MashgulotTuri.values:
        qs = qs.filter(mashgulot_turi=f['turi'])
    if f['q']:
        qs = qs.filter(nomi__icontains=f['q'])
    mavzular = list(qs)
    sonlar = bolim_sonlari([m.pk for m in mavzular])
    jami = {b['slug']: 0 for b in BOLIMLAR}
    for m in mavzular:
        s = sonlar.get(m.pk, {})
        m.katakchalar = [{'b': b, 'n': s.get(b['slug'], 0)} for b in BOLIMLAR]
        m.toldirilgan = sum(1 for k in m.katakchalar if k['n'])
        for b in BOLIMLAR:
            jami[b['slug']] += s.get(b['slug'], 0)
    return render(request, 'panel/resurslar.html', {
        'mavzular': mavzular, 'bolimlar': BOLIMLAR, 'f': f,
        'jami': [jami[b['slug']] for b in BOLIMLAR],
        'natijalar': OqitishNatijasi.objects.only('raqami'),
        'turlar': Mavzu.MashgulotTuri.choices,
    })


def _bolim_qs(mavzu, bolim, tur):
    """Shu mavzu va bo'limga tegishli obyektlar (boshqa bo'limdagilarga tegmaydi)."""
    if tur == 'material' and bolim['turlar']:
        return Material.objects.filter(mavzu=mavzu, turi__in=bolim['turlar'])
    if tur == 'atama' and bolim['slug'] == 'glossariy':
        return Atama.objects.filter(mavzu=mavzu)
    if tur == 'mashq' and bolim['slug'] == 'baholash':
        return AmaliyMashq.objects.filter(mavzu=mavzu)
    return None


def _fayllarni_saralash(fayllar):
    """(qabul qilinadigan fayllar, rad sabablari) — bazaga va diskka tegmaydi."""
    yaroqli, rad = [], []
    for f in fayllar:
        if Path(f.name).suffix.lstrip('.').lower() not in RUXSAT_ETILGAN_KENGAYTMALAR:
            rad.append(f"{f.name} (ruxsat etilmagan tur)")
        elif f.size > MAX_FAYL_MB * 1024 * 1024:
            rad.append(f"{f.name} ({MAX_FAYL_MB} MB dan katta)")
        else:
            yaroqli.append(f)
    return yaroqli, rad


def _kop_fayl_saqlash(request, mavzu, bolim):
    """Bir nechta faylni birdaniga yuklash: sarlavha — fayl nomidan."""
    fayllar, rad = _fayllarni_saralash(request.FILES.getlist('fayllar'))
    turi = request.POST.get('turi')
    if turi not in bolim['turlar']:
        turi = bolim['turlar'][0]
    tartib = mavzu.materiallar.count()
    qoshildi = 0
    for f in fayllar:
        tartib += 1
        Material.objects.create(
            mavzu=mavzu, turi=turi, sarlavha=Path(f.name).stem.replace('_', ' ')[:255],
            fayl=f, tartib=tartib,
        )
        qoshildi += 1
    if qoshildi:
        messages.success(request, f"{qoshildi} ta fayl yuklandi.")
    if rad:
        messages.error(request, "Yuklanmadi: " + "; ".join(rad))


@oqituvchi_kerak
def resurs_bolim(request, pk, bolim):
    b = BOLIM_BY_SLUG.get(bolim)
    if b is None:
        raise Http404
    mavzu = get_object_or_404(Mavzu.objects.select_related('indikator__natija'), pk=pk)
    shu_sahifa = reverse('panel:resurs_bolim', args=[mavzu.pk, b['slug']])

    # Tahrirlanayotgan obyekt (?tahrir=material-5 / atama-3 / mashq-2)
    tahrir_tur, tahrir_obj = '', None
    t = request.GET.get('tahrir') or request.POST.get('tahrir') or ''
    if '-' in t:
        tur, _, tpk = t.partition('-')
        model = {'material': Material, 'atama': Atama, 'mashq': AmaliyMashq}.get(tur)
        if model and tpk.isdigit():
            tahrir_obj = get_object_or_404(model, pk=int(tpk), mavzu=mavzu)
            tahrir_tur = tur

    material_form = MaterialForm(mavzu=mavzu, bolim=b, instance=tahrir_obj if tahrir_tur == 'material' else None) if b['turlar'] else None
    atama_form = AtamaForm(instance=tahrir_obj if tahrir_tur == 'atama' else None)
    ommaviy_form = OmmaviyAtamaForm()
    mashq_form = MashqForm(mavzu=mavzu, instance=tahrir_obj if tahrir_tur == 'mashq' else None)
    havola_form = HavolalarForm()

    if request.method == 'POST':
        amal = request.POST.get('amal')
        if amal == 'material' and b['turlar']:
            material_form = MaterialForm(request.POST, request.FILES, mavzu=mavzu, bolim=b,
                                         instance=tahrir_obj if tahrir_tur == 'material' else None)
            if material_form.is_valid():
                m = material_form.save(commit=False)
                m.mavzu = mavzu
                m.save()
                messages.success(request, f"«{m.sarlavha}» saqlandi.")
                return redirect(shu_sahifa)
        elif amal == 'kop_fayl' and b['turlar']:
            # Tezkor yuklash: chapda fayllar, o'ngda URL havolalar (ikkalasi birga ham mumkin)
            havola_form = HavolalarForm(request.POST)
            if havola_form.is_valid():
                havolalar = havola_form.cleaned_data['havolalar']
                if not havolalar and not request.FILES.getlist('fayllar'):
                    messages.error(request, "Fayl tanlang yoki URL havola yozing.")
                    return redirect(shu_sahifa)
                if request.POST.get('almashtirish'):
                    # Eskilari faqat barcha yangi fayllar yaroqli bo'lsa o'chiriladi
                    _yaroqli, rad = _fayllarni_saralash(request.FILES.getlist('fayllar'))
                    if rad:
                        messages.error(request, "Hech narsa o'zgartirilmadi. Yaroqsiz fayllar: " + "; ".join(rad))
                        return redirect(shu_sahifa)
                    eskilar = list(_bolim_qs(mavzu, b, 'material'))
                    for obj in eskilar:
                        obj.delete()
                    if eskilar:
                        messages.info(request, f"Eski {len(eskilar)} ta resurs o'chirildi.")
                if request.FILES.getlist('fayllar'):
                    _kop_fayl_saqlash(request, mavzu, b)
                if havolalar:
                    turi = request.POST.get('turi')
                    if turi not in b['turlar']:
                        turi = b['turlar'][0]
                    tartib = mavzu.materiallar.count()
                    Material.objects.bulk_create([
                        Material(mavzu=mavzu, turi=turi, sarlavha=s, havola=u, tartib=tartib + n)
                        for n, (s, u) in enumerate(havolalar, 1)
                    ])
                    messages.success(request, f"{len(havolalar)} ta havola qo'shildi.")
                return redirect(shu_sahifa)
        elif amal == 'atama':
            atama_form = AtamaForm(request.POST, instance=tahrir_obj if tahrir_tur == 'atama' else None)
            if atama_form.is_valid():
                a = atama_form.save(commit=False)
                a.mavzu = mavzu
                a.save()
                messages.success(request, f"«{a.atama}» atamasi saqlandi.")
                return redirect(shu_sahifa)
        elif amal == 'atama_ommaviy':
            ommaviy_form = OmmaviyAtamaForm(request.POST)
            if ommaviy_form.is_valid():
                juftlar = ommaviy_form.cleaned_data['matn']
                with transaction.atomic():
                    Atama.objects.bulk_create([Atama(mavzu=mavzu, atama=a, tarifi=t) for a, t in juftlar])
                messages.success(request, f"{len(juftlar)} ta atama qo'shildi.")
                return redirect(shu_sahifa)
        elif amal == 'mashq':
            mashq_form = MashqForm(request.POST, request.FILES, mavzu=mavzu,
                                   instance=tahrir_obj if tahrir_tur == 'mashq' else None)
            mashq_form.instance.mavzu = mavzu
            if mashq_form.is_valid():
                x = mashq_form.save()
                messages.success(request, f"«{x.sarlavha}» saqlandi.")
                return redirect(shu_sahifa)
        elif amal == 'ochirish_kop':
            # Bir nechta yoki hammasini o'chirish (faqat shu mavzu va shu bo'lim doirasida)
            qs = _bolim_qs(mavzu, b, request.POST.get('tur'))
            if qs is not None:
                if request.POST.get('rejim') != 'hammasi':
                    idlar = [int(x) for x in request.POST.getlist('tanlangan') if x.isdigit()]
                    qs = qs.filter(pk__in=idlar)
                n = qs.count()
                if n:
                    for obj in qs:             # post_delete signal fayllarni diskdan ham o'chiradi
                        obj.delete()
                    messages.success(request, f"{n} ta resurs o'chirildi.")
                else:
                    messages.warning(request, "O'chirish uchun hech narsa tanlanmadi.")
            return redirect(shu_sahifa)
        elif amal == 'ochirish':
            tur, _, tpk = request.POST.get('obyekt', '').partition('-')
            model = {'material': Material, 'atama': Atama, 'mashq': AmaliyMashq}.get(tur)
            if model and tpk.isdigit():
                obj = get_object_or_404(model, pk=int(tpk), mavzu=mavzu)
                nom = str(obj)
                obj.delete()
                messages.success(request, f"«{nom}» o'chirildi.")
            return redirect(shu_sahifa)
        messages.error(request, "Saqlanmadi — formadagi xatolarni tuzating.")

    sonlar = bolim_sonlari([mavzu.pk]).get(mavzu.pk, {})
    barcha = list(Mavzu.objects.order_by('tartib').only('pk', 'tartib', 'nomi'))
    i = next(n for n, m in enumerate(barcha) if m.pk == mavzu.pk)
    bi = BOLIMLAR.index(b)
    return render(request, 'panel/resurs_bolim.html', {
        'mavzu': mavzu, 'bolim': b,
        'oldingi_bolim': BOLIMLAR[bi - 1] if bi > 0 else None,
        'keyingi_bolim': BOLIMLAR[bi + 1] if bi + 1 < len(BOLIMLAR) else None,
        'bolimlar': [{**x, 'n': sonlar.get(x['slug'], 0)} for x in BOLIMLAR],
        'materiallar': [m for m in mavzu.materiallar.all() if m.turi in b['turlar']],
        'atamalar': mavzu.atamalar.all() if b['slug'] == 'glossariy' else [],
        'mashqlar': mavzu.mashqlar.all() if b['slug'] == 'baholash' else [],
        'material_form': material_form, 'atama_form': atama_form,
        'ommaviy_form': ommaviy_form, 'mashq_form': mashq_form, 'havola_form': havola_form,
        'tahrir_tur': tahrir_tur, 'tahrir_obj': tahrir_obj,
        'barcha_mavzular': barcha,
        'oldingi_mavzu': barcha[i - 1] if i > 0 else None,
        'keyingi_mavzu': barcha[i + 1] if i + 1 < len(barcha) else None,
        'ruxsat': ', '.join(RUXSAT_ETILGAN_KENGAYTMALAR), 'max_mb': MAX_FAYL_MB,
    })
