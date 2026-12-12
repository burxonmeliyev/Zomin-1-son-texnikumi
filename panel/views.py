"""
O'qituvchi paneli: ishchi dasturni sayt ichida to'liq boshqarish
(admin panelga kirmasdan).
"""

import tempfile
import uuid
from io import StringIO
from pathlib import Path

from django.contrib import messages
from django.core.management import call_command
from django.db.models import Count, Prefetch, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from courses.models import (
    Adabiyot, Atama, BaholashIndikatori, ImtihonTalabi, Material, Mavzu, Modul, OqitishNatijasi,
)
from courses.statistika import tayyorlik_hisoboti

from .baholash_views import topshiriq_daraxti
from .decorators import oqituvchi_kerak
from .yonalish import tanlangan, yonalishlari
from .forms import (
    AdabiyotForm, AtamaForm, ImportForm, ImtihonForm, IndikatorForm, MaterialForm, MavzuForm, ModulForm, NatijaForm,
)

IMPORT_PAPKA = Path(tempfile.gettempdir()) / 'rtr_import'


def _keyingi(request, standart):
    """?keyingi=... (faqat sayt ichidagi yo'l) yoki standart manzil."""
    url = request.POST.get('keyingi') or request.GET.get('keyingi') or ''
    from core.xavfsizlik import xavfsiz_yol
    return xavfsiz_yol(request, url, standart)      # /\evil.com kabi aylanma yo'llar ham to'siladi


def _modul_kerak(request):
    modul = Modul.joriy()
    if modul is None:
        messages.warning(request, "Avval modul pasportini to'ldiring — natijalar modulga biriktiriladi.")
    return modul


# ==========================================================================
# Bosh sahifa: dastur daraxti
# ==========================================================================
@oqituvchi_kerak
def bosh(request):
    """O'qituvchi panelining bosh sahifasi — topshiriq yuklash."""
    if not request.user.is_superuser and tanlangan(request) is None and yonalishlari(request.user).exists():
        return redirect('panel:yonalish')
    return topshiriq_daraxti(request)


@oqituvchi_kerak
def dastur(request):
    natijalar = OqitishNatijasi.objects.prefetch_related(
        Prefetch('indikatorlar', queryset=BaholashIndikatori.objects.annotate(
            mavzu_soni=Count('mavzular', distinct=True),
            tayyor_soni=Count('mavzular', distinct=True, filter=Q(mavzular__holati=Mavzu.Holat.TAYYOR)),
            kriteriya_soni=Count('kriteriyalar', distinct=True),
        )),
    )
    return render(request, 'panel/bosh.html', {
        'natijalar': natijalar,
        'hisobot': tayyorlik_hisoboti(),
        'bogsiz_mavzular': Mavzu.objects.filter(indikator__isnull=True).count(),
        'imtihon_soni': ImtihonTalabi.objects.count(),
        'adabiyot_soni': Adabiyot.objects.count(),
    })


# ==========================================================================
# Modul pasporti
# ==========================================================================
@oqituvchi_kerak
def pasport(request):
    modul = Modul.joriy()
    form = ModulForm(request.POST or None, instance=modul)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Modul pasporti saqlandi.")
        return redirect('panel:bosh')
    return render(request, 'panel/pasport.html', {'form': form, 'modul': modul})


# ==========================================================================
# O'qitish natijalari
# ==========================================================================
@oqituvchi_kerak
def natija_forma(request, pk=None):
    modul = _modul_kerak(request)
    if modul is None:
        return redirect('panel:pasport')
    obj = get_object_or_404(OqitishNatijasi, pk=pk) if pk else None
    form = NatijaForm(request.POST or None, instance=obj, modul=modul)
    if request.method == 'POST' and form.is_valid():
        natija = form.save()
        messages.success(request, f"{natija.raqami}-natija saqlandi.")
        if 'va_indikator' in request.POST:
            return redirect(reverse('panel:indikator_yangi') + f'?natija={natija.pk}')
        return redirect('panel:bosh')
    return render(request, 'panel/forma.html', {
        'form': form, 'obj': obj,
        'sarlavha': f"{obj.raqami}-natijani tahrirlash" if obj else "Yangi o'qitish natijasi",
        'izoh': "O'qitish natijasi (Learning Outcome) — modul yakunida talaba nimani bajara olishi. "
                "Fe'l bilan tugaydigan aniq jumla yozing: «... o'rnatadi», «... tushuntiradi».",
        'qoshimcha_tugma': ('va_indikator', "Saqlash va indikator qo'shish") if not obj else None,
        'ochirish_url': reverse('panel:natija_ochirish', args=[obj.pk]) if obj else None,
    })


@oqituvchi_kerak
def natija_ochirish(request, pk):
    obj = get_object_or_404(OqitishNatijasi, pk=pk)
    mavzu_soni = Mavzu.objects.filter(indikator__natija=obj).count()
    if request.method == 'POST':
        obj.delete()
        messages.success(request, f"{obj.raqami}-natija o'chirildi.")
        return redirect('panel:bosh')
    return render(request, 'panel/ochirish.html', {
        'obj': obj, 'nomi': f"{obj.raqami}-natija",
        'oqibat': [
            f"{obj.indikatorlar.count()} ta indikator va ularning kriteriyalari o'chiriladi.",
            f"{mavzu_soni} ta mavzu o'chirilmaydi, lekin indikatorsiz qoladi (keyin qayta biriktirasiz).",
        ],
        'qaytish': reverse('panel:bosh'),
    })


# ==========================================================================
# Baholash indikatorlari (+ kriteriyalar)
# ==========================================================================
@oqituvchi_kerak
def indikator_forma(request, pk=None):
    if not OqitishNatijasi.objects.exists():
        messages.warning(request, "Avval kamida bitta o'qitish natijasini qo'shing.")
        return redirect('panel:natija_yangi')
    obj = get_object_or_404(BaholashIndikatori, pk=pk) if pk else None
    initial = {}
    if obj is None and request.GET.get('natija', '').isdigit():
        natija = OqitishNatijasi.objects.filter(pk=request.GET['natija']).first()
        if natija:
            initial = {'natija': natija, 'kodi': IndikatorForm().keyingi_kod(natija)}
    form = IndikatorForm(request.POST or None, instance=obj, initial=initial)
    if request.method == 'POST' and form.is_valid():
        ind = form.save()
        messages.success(request, f"{ind.kodi} indikatori saqlandi.")
        if 'va_mavzu' in request.POST:
            return redirect(reverse('panel:mavzu_yangi') + f'?indikator={ind.pk}')
        return redirect(_keyingi(request, reverse('panel:bosh')))
    return render(request, 'panel/indikator.html', {
        'form': form, 'obj': obj,
        'kodlar': {str(n.pk): form.keyingi_kod(n) for n in OqitishNatijasi.objects.prefetch_related('indikatorlar')},
    })


@oqituvchi_kerak
def indikator_ochirish(request, pk):
    obj = get_object_or_404(BaholashIndikatori, pk=pk)
    if request.method == 'POST':
        obj.delete()
        messages.success(request, f"{obj.kodi} indikatori o'chirildi.")
        return redirect('panel:bosh')
    return render(request, 'panel/ochirish.html', {
        'obj': obj, 'nomi': f"{obj.kodi} indikatori",
        'oqibat': [
            f"{obj.kriteriyalar.count()} ta baholash kriteriyasi o'chiriladi.",
            f"{obj.mavzular.count()} ta mavzu o'chirilmaydi, indikatorsiz qoladi.",
        ],
        'qaytish': reverse('panel:indikator', args=[obj.pk]),
    })


# ==========================================================================
# Mavzular
# ==========================================================================
@oqituvchi_kerak
def mavzular(request):
    qs = (Mavzu.objects.select_related('indikator__natija')
          .annotate(mat_soni=Count('materiallar')).prefetch_related('materiallar'))
    f = {k: request.GET.get(k, '') for k in ('natija', 'turi', 'holat', 'q')}
    if f['natija'] == 'yoq':
        qs = qs.filter(indikator__isnull=True)
    elif f['natija'].isdigit():
        qs = qs.filter(indikator__natija__raqami=int(f['natija']))
    if f['turi'] in Mavzu.MashgulotTuri.values:
        qs = qs.filter(mashgulot_turi=f['turi'])
    if f['holat'] in Mavzu.Holat.values:
        qs = qs.filter(holati=f['holat'])
    if f['q']:
        qs = qs.filter(nomi__icontains=f['q'])
    return render(request, 'panel/mavzular.html', {
        'mavzular': qs, 'f': f,
        'natijalar': OqitishNatijasi.objects.only('raqami'),
        'turlar': Mavzu.MashgulotTuri.choices, 'holatlar': Mavzu.Holat.choices,
    })


@oqituvchi_kerak
def mavzu_forma(request, pk=None):
    obj = get_object_or_404(Mavzu, pk=pk) if pk else None
    initial = {}
    if obj is None and request.GET.get('indikator', '').isdigit():
        initial['indikator'] = int(request.GET['indikator'])
    form = MavzuForm(request.POST or None, instance=obj, initial=initial)
    if request.method == 'POST' and form.is_valid():
        mavzu = form.save()
        messages.success(request, f"{mavzu.tartib}-mavzu saqlandi.")
        if 'va_yangi' in request.POST:
            url = reverse('panel:mavzu_yangi')
            if mavzu.indikator_id:
                url += f'?indikator={mavzu.indikator_id}'
            return redirect(url)
        return redirect('panel:mavzu', pk=mavzu.pk)
    return render(request, 'panel/mavzu.html', {
        'form': form, 'obj': obj,
        'material_form': MaterialForm(mavzu=obj) if obj else None,
        'materiallar': obj.materiallar.all() if obj else [],
        'atama_form': AtamaForm() if obj else None,
        'atamalar': obj.atamalar.all() if obj else [],
    })


@oqituvchi_kerak
def mavzu_ochirish(request, pk):
    obj = get_object_or_404(Mavzu, pk=pk)
    if request.method == 'POST':
        obj.delete()
        messages.success(request, f"{obj.tartib}-mavzu o'chirildi.")
        return redirect('panel:mavzular')
    return render(request, 'panel/ochirish.html', {
        'obj': obj, 'nomi': f"{obj.tartib}-mavzu «{obj.nomi}»",
        'oqibat': [
            "Mavzu bayoni, rejasi va nazorat savollari o'chiriladi.",
            f"{obj.materiallar.count()} ta material (fayllari bilan) o'chiriladi.",
        ],
        'qaytish': reverse('panel:mavzu', args=[obj.pk]),
    })


@oqituvchi_kerak
@require_POST
def mavzu_holat(request, pk):
    obj = get_object_or_404(Mavzu, pk=pk)
    obj.holati = Mavzu.Holat.QORALAMA if obj.holati == Mavzu.Holat.TAYYOR else Mavzu.Holat.TAYYOR
    obj.save(update_fields=['holati', 'yangilangan'])
    messages.success(request, f"{obj.tartib}-mavzu: «{obj.get_holati_display()}».")
    return redirect(_keyingi(request, reverse('panel:mavzular')))


# ==========================================================================
# Materiallar
# ==========================================================================
@oqituvchi_kerak
@require_POST
def material_qoshish(request, mavzu_pk):
    mavzu = get_object_or_404(Mavzu, pk=mavzu_pk)
    form = MaterialForm(request.POST, request.FILES, mavzu=mavzu)
    if form.is_valid():
        m = form.save()
        messages.success(request, f"«{m.sarlavha}» materiali qo'shildi.")
        return redirect(reverse('panel:mavzu', args=[mavzu.pk]) + '#materiallar')
    messages.error(request, "Material qo'shilmadi — xatolarni tuzating.")
    return render(request, 'panel/mavzu.html', {
        'form': MavzuForm(instance=mavzu), 'obj': mavzu,
        'material_form': form, 'materiallar': mavzu.materiallar.all(), 'material_xato': True,
        'atama_form': AtamaForm(), 'atamalar': mavzu.atamalar.all(),
    })


# ==========================================================================
# Glossariy
# ==========================================================================
@oqituvchi_kerak
@require_POST
def atama_qoshish(request, mavzu_pk):
    mavzu = get_object_or_404(Mavzu, pk=mavzu_pk)
    form = AtamaForm(request.POST)
    if form.is_valid():
        a = form.save(commit=False)
        a.mavzu = mavzu
        a.save()
        messages.success(request, f"«{a.atama}» atamasi glossariyga qo'shildi.")
        return redirect(reverse('panel:mavzu', args=[mavzu.pk]) + '#glossariy')
    messages.error(request, "Atama qo'shilmadi — xatolarni tuzating.")
    return render(request, 'panel/mavzu.html', {
        'form': MavzuForm(instance=mavzu), 'obj': mavzu,
        'material_form': MaterialForm(mavzu=mavzu), 'materiallar': mavzu.materiallar.all(),
        'atama_form': form, 'atamalar': mavzu.atamalar.all(),
    })


@oqituvchi_kerak
@require_POST
def atama_ochirish(request, pk):
    a = get_object_or_404(Atama, pk=pk)
    mavzu_pk = a.mavzu_id
    a.delete()
    messages.success(request, f"«{a.atama}» atamasi o'chirildi.")
    return redirect(reverse('panel:mavzu', args=[mavzu_pk]) + '#glossariy')


@oqituvchi_kerak
@require_POST
def material_ochirish(request, pk):
    m = get_object_or_404(Material, pk=pk)
    mavzu_pk = m.mavzu_id
    m.delete()
    messages.success(request, f"«{m.sarlavha}» materiali o'chirildi.")
    return redirect(reverse('panel:mavzu', args=[mavzu_pk]) + '#materiallar')


# ==========================================================================
# Imtihon talablari va adabiyotlar (bir xil ko'rinish)
# ==========================================================================
ROYXATLAR = {
    'imtihon': {
        'model': ImtihonTalabi, 'form': ImtihonForm,
        'sarlavha': "Imtihon talablari", 'birlik': "talab",
        'izoh': "Modul yakuniy imtihoni uchun nazariy, amaliy va xavfsizlik talablari.",
    },
    'adabiyot': {
        'model': Adabiyot, 'form': AdabiyotForm,
        'sarlavha': "Adabiyotlar", 'birlik': "manba",
        'izoh': "Asosiy adabiyotlar va internet manbalari. Havola bo'lsa, alohida maydonga yozing.",
    },
}


@oqituvchi_kerak
def royxat(request, tur, pk=None):
    if tur not in ROYXATLAR:
        raise Http404
    cfg = ROYXATLAR[tur]
    Model, Form = cfg['model'], cfg['form']
    obj = get_object_or_404(Model, pk=pk) if pk else None
    form = Form(request.POST or None, instance=obj)
    if request.method == 'POST':
        if 'ochirish' in request.POST and obj:
            obj.delete()
            messages.success(request, "O'chirildi.")
            return redirect('panel:royxat', tur=tur)
        if form.is_valid():
            form.save()
            messages.success(request, "Saqlandi.")
            return redirect('panel:royxat', tur=tur)
    if obj is None and not form.is_bound:
        oxirgi = Model.objects.order_by('-tartib').first()
        form.initial['tartib'] = (oxirgi.tartib + 1) if oxirgi else 1
    return render(request, 'panel/royxat.html', {
        'cfg': cfg, 'tur': tur, 'form': form, 'obj': obj,
        'yozuvlar': Model.objects.all(),
    })


# ==========================================================================
# Excel import
# ==========================================================================
def _import_ishga_tushir(yol, quruq):
    out = StringIO()
    args = [str(yol)] + (['--quruq'] if quruq else [])
    call_command('import_dastur', *args, stdout=out, no_color=True)
    return out.getvalue()


@oqituvchi_kerak
def excel_import(request):
    IMPORT_PAPKA.mkdir(parents=True, exist_ok=True)
    natija = None
    form = ImportForm()

    if request.method == 'POST' and 'tasdiqlash' in request.POST:
        nom = request.session.get('import_fayl', '')
        yol = IMPORT_PAPKA / nom
        if not nom or not yol.exists():
            messages.error(request, "Fayl topilmadi. Qaytadan yuklang.")
            return redirect('panel:import')
        try:
            natija = _import_ishga_tushir(yol, quruq=False)
        except Exception as xato:  # noqa: BLE001 — 500 o'rniga tushunarli xabar
            messages.error(request, f"Import bajarilmadi: {xato}")
            return redirect('panel:import')
        finally:
            yol.unlink(missing_ok=True)
            request.session.pop('import_fayl', None)
        messages.success(request, "Ishchi dastur bazaga import qilindi.")
        return render(request, 'panel/import.html', {'form': form, 'natija': natija, 'yakun': True})

    if request.method == 'POST':
        form = ImportForm(request.POST, request.FILES)
        if form.is_valid():
            nom = f"{uuid.uuid4().hex}.xlsx"
            with open(IMPORT_PAPKA / nom, 'wb') as fh:
                for qism in form.cleaned_data['fayl'].chunks():
                    fh.write(qism)
            request.session['import_fayl'] = nom
            try:
                natija = _import_ishga_tushir(IMPORT_PAPKA / nom, quruq=True)
            except Exception as xato:  # noqa: BLE001
                messages.error(request, f"Faylni o'qib bo'lmadi: {xato}")
                return redirect('panel:import')
            return render(request, 'panel/import.html', {
                'form': form, 'natija': natija, 'tekshiruv': True,
                'xato_bor': 'Xatolar: 0' not in natija, 'fayl_nomi': form.cleaned_data['fayl'].name,
            })
    return render(request, 'panel/import.html', {'form': form})


@oqituvchi_kerak
def shablon_yuklash(request):
    IMPORT_PAPKA.mkdir(parents=True, exist_ok=True)
    yol = IMPORT_PAPKA / f"shablon_{uuid.uuid4().hex}.xlsx"
    call_command('dastur_shablon', str(yol), stdout=StringIO())
    return FileResponse(open(yol, 'rb'), as_attachment=True, filename='ishchi_dastur_shablon.xlsx')
