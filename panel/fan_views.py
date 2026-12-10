"""O'qituvchi paneli: bosh sahifadagi fanlar (KasbFani) — qo'shish, tahrirlash, o'chirish."""

from django.contrib import messages
from django.db.models import Max
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.fan_xizmat import barcha_fanlar
from core.forms import OqituvchiFanForm
from core.models import KasbFani
from superadmin.models import AmalJurnali, jurnalga_yoz

from .decorators import oqituvchi_kerak


@oqituvchi_kerak
def fanlar(request):
    royxat = barcha_fanlar(faqat_faol=False)
    obyektlar = KasbFani.objects.select_related('yonalish').in_bulk([f.pk for f in royxat])
    return render(request, 'panel/fanlar.html', {
        'qatorlar': [(obyektlar[f.pk], f) for f in royxat],
        'jami_soat': sum(o.soat for o in obyektlar.values()),
    })


@oqituvchi_kerak
def fan_forma(request, pk=None):
    obj = get_object_or_404(KasbFani, pk=pk) if pk else None
    initial = {}
    if obj is None:
        initial['tartib'] = (KasbFani.objects.aggregate(m=Max('tartib'))['m'] or 0) + 1
    form = OqituvchiFanForm(request.POST or None, instance=obj, initial=initial)
    if request.method == 'POST' and form.is_valid():
        fan = form.save()
        jurnalga_yoz(request, AmalJurnali.Amal.OZGARTIRISH if obj else AmalJurnali.Amal.QOSHISH, "Fanlar", fan.nom)
        messages.success(request, f"«{fan.nom}» saqlandi.")
        return redirect('panel:fanlar')
    return render(request, 'panel/fan_forma.html', {'form': form, 'obj': obj})


@oqituvchi_kerak
def fan_ochirish(request, pk):
    obj = get_object_or_404(KasbFani, pk=pk)
    if request.method == 'POST':
        nom = obj.nom
        obj.delete()
        jurnalga_yoz(request, AmalJurnali.Amal.OCHIRISH, "Fanlar", nom)
        messages.success(request, f"«{nom}» o'chirildi.")
        return redirect('panel:fanlar')
    if obj.modul_ulangan:
        oqibat = ["Fan kartasi saytdan olib tashlanadi. O'quv dasturi (natijalar, mavzular, materiallar) bazada qoladi."]
    else:
        oqibat = ["Fan kartasi va uning sahifalari saytdan olib tashlanadi.",
                  "Fanning natijalari, indikatorlari, baholash kriteriyalari va mavzulari ham o'chadi."]
    oqibat.append("Vaqtincha yashirish uchun o'chirmasdan, «Bosh sahifada ko'rinsin» belgisini olib tashlang.")
    return render(request, 'panel/ochirish.html', {
        'obj': obj, 'nomi': f"«{obj.nom}» fani", 'oqibat': oqibat, 'qaytish': reverse('panel:fanlar'),
    })
