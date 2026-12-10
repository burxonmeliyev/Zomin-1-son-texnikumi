"""
O'qituvchi paneli: fan tarkibi — o'qitish natijalari, baholash indikatorlari va mavzular.

Ma'lumot KasbFani.panel (JSON) da saqlanadi (saytdagi fan sahifalari shundan o'qiydi). To'liq modulli fanning
tarkibi esa panelning «Dastur» bo'limida tahrirlanadi.
"""

import uuid

from django import forms
from django.contrib import messages
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse

from accounts.forms import BootstrapMixin
from core.fan_xizmat import PREFIKS_TURI, TUR_NOMI, fan_malumoti
from core.models import BahoTopshirigi, KasbFani
from superadmin.models import AmalJurnali, jurnalga_yoz

from .decorators import oqituvchi_kerak
from .yonalish import fan_yoki_404

# turi -> mavzu nomi oldidagi so'z ("Amaliy: ...")
TUR_PREFIKSI = {tur: TUR_NOMI[tur] for tur in PREFIKS_TURI.values()}
QISMLAR = {'natija': ('natijalar', "o'qitish natijasi"), 'indikator': ('indikatorlar', "baholash indikatori"),
           'mavzu': ('mavzular', "mavzu")}


class NatijaTarkibForm(BootstrapMixin, forms.Form):
    nom = forms.CharField(label="O'qitish natijasi", max_length=500, widget=forms.Textarea(attrs={'rows': 3}),
                          help_text="Talaba nimani bajara oladi: «... o'rnatadi», «... tushuntiradi».")

    def __init__(self, *args, natijalar=(), **kwargs):
        super().__init__(*args, **kwargs)
        self._bootstrap()


class IndikatorTarkibForm(BootstrapMixin, forms.Form):
    natija = forms.ChoiceField(label="Qaysi natijaga tegishli")
    matn = forms.CharField(label="Baholash indikatori", max_length=500, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, natijalar=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['natija'].choices = natijalar
        self._bootstrap()


class MavzuTarkibForm(BootstrapMixin, forms.Form):
    natija = forms.ChoiceField(label="Qaysi natijaga tegishli")
    nom = forms.CharField(label="Mavzu nomi", max_length=300)
    turi = forms.ChoiceField(label="Mashg'ulot turi", choices=list(TUR_PREFIKSI.items()))
    soat = forms.IntegerField(label="Soat", min_value=1, max_value=500, initial=2)

    def __init__(self, *args, natijalar=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['natija'].choices = natijalar
        self._bootstrap()


FORMALAR = {'natija': NatijaTarkibForm, 'indikator': IndikatorTarkibForm, 'mavzu': MavzuTarkibForm}


def _turi_va_nomi(mavzu_nomi):
    bosh, ajratgich, qolgan = str(mavzu_nomi).partition(':')
    tur = PREFIKS_TURI.get(bosh.strip().lower())
    return (tur, qolgan.strip()) if ajratgich and tur else ('nazariy', str(mavzu_nomi).strip())


def _panel(fan):
    """Fan JSON ma'lumoti. Faqat matn maydonida yozilgan natija/mavzular bo'lsa, JSON ga ko'chiriladi."""
    p = fan.panel if isinstance(fan.panel, dict) else {}
    if not p.get('natijalar') and fan.natijalar_royxati:
        p['natijalar'] = [{'id': f'n{i}', 'raqam': i, 'nom': q, 'tavsif': ''}
                          for i, q in enumerate(fan.natijalar_royxati, 1)]
    if not p.get('mavzular') and fan.mavzular_royxati:
        p['mavzular'] = [{'id': f'm{i}', 'nom': q, 'soat': 0, 'natija': '', 'holat': 'qoralama'}
                         for i, q in enumerate(fan.mavzular_royxati, 1)]
    for kalit in ('natijalar', 'indikatorlar', 'mavzular'):
        p.setdefault(kalit, [])
    return p


def _saqlash(fan, p):
    for i, n in enumerate(p['natijalar'], 1):
        n['raqam'] = i
    fan.panel = p
    # matn maydonlari JSON bilan bir xil turadi (aks holda o'chirilgan mavzular ulardan qaytib chiqardi)
    fan.natijalar = '\n'.join(str(n.get('nom', '')) for n in p['natijalar'])
    fan.mavzular = '\n'.join(str(m.get('nom', '')) for m in p['mavzular'])
    fan.save(update_fields=['panel', 'natijalar', 'mavzular'])


def _json_fan(request, pk):
    fan = fan_yoki_404(request, pk)
    return fan, fan.modul_ulangan


@oqituvchi_kerak
def tarkib(request, pk):
    fan, modulli = _json_fan(request, pk)
    if modulli:
        messages.info(request, "Bu fanning natija va mavzulari «Dastur tuzilmasi» bo'limida tahrirlanadi.")
        return redirect('panel:bosh')
    p = _panel(fan)
    kodlar = {i.kalit: i.kodi for n in fan_malumoti(fan).natijalar for i in n.indikatorlar}
    natijalar = []
    for raqam, n in enumerate(p['natijalar'], 1):
        mavzular = []
        for m in p['mavzular']:
            if m.get('natija') == n.get('id'):
                tur, nom = _turi_va_nomi(m.get('nom', ''))
                mavzular.append({'id': m.get('id'), 'nom': nom, 'turi': TUR_NOMI[tur], 'soat': m.get('soat')})
        natijalar.append({
            'id': n.get('id'), 'raqam': raqam, 'nom': n.get('nom'), 'mavzular': mavzular,
            'indikatorlar': [{'id': i.get('id'), 'matn': i.get('matn'), 'kodi': kodlar.get(str(i.get('id')), '')}
                             for i in p['indikatorlar'] if i.get('natija') == n.get('id')],
        })
    idlar = {n.get('id') for n in p['natijalar']}
    return render(request, 'panel/tarkib.html', {
        'kurs_fani': fan, 'natijalar': natijalar,
        'bogsiz': [m for m in p['mavzular'] if m.get('natija') not in idlar],
    })


@oqituvchi_kerak
def tarkib_forma(request, pk, qism, kalit=None):
    if qism not in QISMLAR:
        raise Http404
    royxat_nomi, birlik = QISMLAR[qism]
    fan, modulli = _json_fan(request, pk)
    if modulli:
        return redirect('panel:bosh')
    p = _panel(fan)
    yozuv = None
    if kalit:
        yozuv = next((x for x in p[royxat_nomi] if str(x.get('id')) == kalit), None)
        if yozuv is None:
            raise Http404
    natijalar = [(str(n.get('id')), f"{i}. {n.get('nom')}"[:120]) for i, n in enumerate(p['natijalar'], 1)]
    if qism != 'natija' and not natijalar:
        messages.warning(request, "Avval kamida bitta o'qitish natijasini qo'shing.")
        return redirect('panel:tarkib_yangi', fan.pk, 'natija')

    initial = {'natija': request.GET.get('natija', '')}
    if yozuv:
        initial = dict(yozuv)
        if qism == 'mavzu':
            initial['turi'], initial['nom'] = _turi_va_nomi(yozuv.get('nom', ''))
    form = FORMALAR[qism](request.POST or None, initial=initial, natijalar=natijalar)

    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            fan = KasbFani.objects.select_for_update().get(pk=fan.pk)
            p = _panel(fan)
            if kalit:
                yozuv = next((x for x in p[royxat_nomi] if str(x.get('id')) == kalit), None)
                if yozuv is None:
                    raise Http404
            else:
                # takrorlanmas kalit: o'chirilgan indikatorning topshiriqlari yangisiga o'tib qolmasin
                yozuv = {'id': f'{qism[0]}{uuid.uuid4().hex[:10]}'}
                p[royxat_nomi].append(yozuv)
            if qism == 'natija':
                yozuv.update(nom=d['nom'].strip(), tavsif=yozuv.get('tavsif', ''))
            elif qism == 'indikator':
                yozuv.update(natija=d['natija'], matn=d['matn'].strip(), ball=yozuv.get('ball', 5))
            else:
                yozuv.update(natija=d['natija'], nom=f"{TUR_PREFIKSI[d['turi']]}: {d['nom'].strip()}",
                             soat=d['soat'], holat=yozuv.get('holat', 'qoralama'))
            _saqlash(fan, p)
        jurnalga_yoz(request, AmalJurnali.Amal.OZGARTIRISH if kalit else AmalJurnali.Amal.QOSHISH,
                     "Fan tarkibi", f"{fan.nom}: {birlik}")
        messages.success(request, f"{birlik.capitalize()} saqlandi.")
        if 'va_yangi' in request.POST:
            return redirect(reverse('panel:tarkib_yangi', args=[fan.pk, qism]) + f"?natija={d.get('natija', '')}")
        return redirect('panel:tarkib', fan.pk)

    return render(request, 'panel/tarkib_forma.html', {
        'kurs_fani': fan, 'form': form, 'yangi': kalit is None, 'birlik': birlik,
    })


@oqituvchi_kerak
def tarkib_ochirish(request, pk, qism, kalit):
    if qism not in QISMLAR:
        raise Http404
    royxat_nomi, birlik = QISMLAR[qism]
    fan, modulli = _json_fan(request, pk)
    if modulli:
        return redirect('panel:bosh')
    p = _panel(fan)
    yozuv = next((x for x in p[royxat_nomi] if str(x.get('id')) == kalit), None)
    if yozuv is None:
        raise Http404

    if request.method == 'POST':
        with transaction.atomic():
            fan = KasbFani.objects.select_for_update().get(pk=fan.pk)
            p = _panel(fan)
            p[royxat_nomi] = [x for x in p[royxat_nomi] if str(x.get('id')) != kalit]
            ochgan_indikatorlar = [kalit] if qism == 'indikator' else []
            if qism == 'natija':
                ochgan_indikatorlar = [str(i.get('id')) for i in p['indikatorlar'] if str(i.get('natija')) == kalit]
                p['indikatorlar'] = [i for i in p['indikatorlar'] if str(i.get('natija')) != kalit]
                p['mavzular'] = [m for m in p['mavzular'] if str(m.get('natija')) != kalit]
            BahoTopshirigi.objects.filter(fan=fan, indikator__in=ochgan_indikatorlar).delete()
            _saqlash(fan, p)
        jurnalga_yoz(request, AmalJurnali.Amal.OCHIRISH, "Fan tarkibi", f"{fan.nom}: {birlik}")
        messages.success(request, f"{birlik.capitalize()} o'chirildi.")
        return redirect('panel:tarkib', fan.pk)

    oqibat = [str(yozuv.get('nom') or yozuv.get('matn') or '')]
    if qism == 'natija':
        ind = sum(1 for i in p['indikatorlar'] if str(i.get('natija')) == kalit)
        mav = sum(1 for m in p['mavzular'] if str(m.get('natija')) == kalit)
        oqibat.append(f"Unga tegishli {ind} ta indikator (kriteriya va topshiriqlari bilan) va {mav} ta mavzu ham o'chadi.")
    elif qism == 'indikator':
        oqibat.append("Uning baholash kriteriyalari va amaliy topshiriqlari ham o'chadi.")
    return render(request, 'panel/ochirish.html', {
        'nomi': birlik.capitalize(), 'oqibat': oqibat, 'qaytish': reverse('panel:tarkib', args=[fan.pk]),
    })
