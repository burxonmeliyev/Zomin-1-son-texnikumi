"""O'qituvchi paneli: yo'nalish tanlash va shu yo'nalish fanlari (KasbFani) — qo'shish, tahrirlash, o'chirish."""

from django.contrib import messages
from django.db.models import Count, Max
from django.shortcuts import redirect, render
from django.urls import reverse

from core.fan_xizmat import barcha_fanlar
from core.forms import OqituvchiFanForm
from core.models import KasbFani
from superadmin.models import AmalJurnali, jurnalga_yoz

from .decorators import oqituvchi_kerak
from .yonalish import SESSIYA_KALITI, fan_yoki_404, ruxsat_fanlar, tanlangan, yonalishlari


@oqituvchi_kerak
def yonalish_tanlash(request):
    royxat = yonalishlari(request.user).annotate(fan_soni=Count('kasb_fanlari', distinct=True))
    if request.method == 'POST':
        qiymat = request.POST.get('yonalish', '')
        y = royxat.filter(pk=qiymat).first() if qiymat.isdigit() else None
        if y:
            request.session[SESSIYA_KALITI] = y.pk
            messages.success(request, f"«{y.nomi}» yo'nalishi tanlandi.")
        else:
            request.session.pop(SESSIYA_KALITI, None)
        return redirect('panel:fanlar')
    return render(request, 'panel/yonalish.html', {'yonalishlar': royxat, 'joriy': tanlangan(request)})


@oqituvchi_kerak
def fanlar(request):
    joriy = tanlangan(request)
    if joriy is None and not request.user.is_superuser:
        return redirect('panel:yonalish')
    qs = ruxsat_fanlar(request.user).select_related('yonalish')
    if joriy:
        qs = qs.filter(yonalish=joriy)
    obyektlar = {o.pk: o for o in qs}
    qatorlar = [(obyektlar[f.pk], f) for f in barcha_fanlar(faqat_faol=False) if f.pk in obyektlar]
    return render(request, 'panel/fanlar.html', {
        'qatorlar': qatorlar, 'joriy': joriy,
        'jami_soat': sum(o.soat for o in obyektlar.values()),
    })


@oqituvchi_kerak
def fan_forma(request, pk=None):
    obj = fan_yoki_404(request, pk) if pk else None
    if obj is None and not yonalishlari(request.user).exists() and not request.user.is_superuser:
        return redirect('panel:yonalish')
    initial = {}
    if obj is None:
        initial['tartib'] = (KasbFani.objects.aggregate(m=Max('tartib'))['m'] or 0) + 1
        if tanlangan(request):
            initial['yonalish'] = tanlangan(request)
    form = OqituvchiFanForm(request.POST or None, instance=obj, initial=initial, user=request.user)
    if request.method == 'POST' and form.is_valid():
        fan = form.save()
        jurnalga_yoz(request, AmalJurnali.Amal.OZGARTIRISH if obj else AmalJurnali.Amal.QOSHISH, "Fanlar", fan.nom)
        messages.success(request, f"«{fan.nom}» saqlandi.")
        if obj is None and not fan.modul_ulangan:
            messages.info(request, "Endi o'qitish natijasi, indikator va mavzularni qo'shing.")
            return redirect('panel:tarkib', fan.pk)
        return redirect('panel:fanlar')
    return render(request, 'panel/fan_forma.html', {'form': form, 'obj': obj})


@oqituvchi_kerak
def fan_ochirish(request, pk):
    obj = fan_yoki_404(request, pk)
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
