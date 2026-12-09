"""Super admin paneli: bot holati, so'nggi xatolar va hammaga e'lon yuborish (tasdiq + tezlik cheklovi bilan)."""

from datetime import timedelta

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.models import Profil
from superadmin.decorators import superadmin_kerak
from superadmin.models import AmalJurnali, jurnalga_yoz

from . import bildirish, sozlama
from .models import BildirishnomaJurnali, TelegramHisob

MAKS_ELON = 1000
ELON_ORALIGI = timedelta(minutes=5)          # e'lonlar orasidagi eng kam vaqt
ELON_BOLIMI = "Telegram e'loni"
AUDITORIYALAR = {'hammasi': "Hammasi", 'talaba': "Faqat talabalar", 'oqituvchi': "Faqat o'qituvchilar"}


def _oxirgi_elon_vaqti():
    return (AmalJurnali.objects.filter(bolim=ELON_BOLIMI).order_by('-vaqt')
            .values_list('vaqt', flat=True).first())


@superadmin_kerak
def panel(request):
    matn, auditoriya, korish = '', 'hammasi', None
    if request.method == 'POST':
        matn = request.POST.get('matn', '').strip()[:MAKS_ELON]
        auditoriya = request.POST.get('auditoriya', 'hammasi')
        amal = request.POST.get('amal', '')
        if auditoriya not in AUDITORIYALAR:
            auditoriya = 'hammasi'
        if not sozlama.yoqilgan():
            messages.error(request, "Bot o'chiq (TELEGRAM_BOT_TOKEN yo'q).")
        elif not matn:
            messages.error(request, "E'lon matnini yozing.")
        elif amal == 'korish':
            korish = {'soni': bildirish.elon_oluvchilari(auditoriya).count()}
            if not korish['soni']:
                messages.warning(request, "Tanlangan toifada bildirishnomani yoqqan Telegram foydalanuvchi yo'q.")
                korish = None
        elif amal == 'yuborish' and request.POST.get('tasdiq') == '1':
            oxirgi = _oxirgi_elon_vaqti()
            if oxirgi and timezone.now() - oxirgi < ELON_ORALIGI:
                qoldi = int((ELON_ORALIGI - (timezone.now() - oxirgi)).total_seconds() // 60) + 1
                messages.error(request, f"E'lonlar orasida kamida 5 daqiqa bo'lishi kerak. Taxminan {qoldi} daqiqadan keyin urinib ko'ring.")
            else:
                soni = bildirish.elon_yubor(matn, auditoriya)
                jurnalga_yoz(request, AmalJurnali.Amal.BOSHQA, ELON_BOLIMI, f"{soni} ta qabul qiluvchi ({auditoriya})")
                messages.success(request, f"E'lon {soni} ta foydalanuvchiga yuborilmoqda.")
                return redirect('superadmin:telegram')
        else:
            messages.error(request, "Yuborish uchun tasdiqlash belgisini qo'ying.")

    hisoblar = TelegramHisob.objects
    context = {
        'yoqilgan': sozlama.yoqilgan(),
        'webhook_tayyor': sozlama.webhook_tayyor(),
        'bot_nomi': sozlama.bot_nomi(),
        'sayt_url': sozlama.sayt_url(),
        'jami': hisoblar.count(),
        'yoqilgan_soni': hisoblar.filter(bildirishnoma_yoqilgan=True).count(),
        'talabalar': hisoblar.filter(user__profil__rol=Profil.Rol.TALABA).count(),
        'oqituvchilar': hisoblar.filter(user__profil__rol=Profil.Rol.OQITUVCHI).count(),
        'xatolar': BildirishnomaJurnali.objects.exclude(
            holat=BildirishnomaJurnali.Holat.YUBORILDI).select_related('user')[:20],
        'sutka_yuborilgan': BildirishnomaJurnali.objects.filter(
            holat=BildirishnomaJurnali.Holat.YUBORILDI, vaqt__gte=timezone.now() - timedelta(days=1)).count(),
        'matn': matn, 'auditoriya': auditoriya, 'auditoriyalar': AUDITORIYALAR.items(),
        'korish': korish, 'maks_elon': MAKS_ELON,
    }
    return render(request, 'superadmin/telegram.html', context)
