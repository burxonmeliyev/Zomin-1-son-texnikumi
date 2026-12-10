"""
Webhook (Telegram -> sayt) va kabinetdagi «Telegramni ulash» sahifasi.

Webhook xavfsizligi:
  1. manzilning maxfiy qismi (TELEGRAM_WEBHOOK_PATH) — mos kelmasa / bot o'chiq bo'lsa 404;
  2. X-Telegram-Bot-Api-Secret-Token — hmac.compare_digest bilan; noto'g'ri bo'lsa 403;
  3. tana hajmi cheklangan; JSON xato bo'lsa 400;
  4. qolgan hamma holatda tez 200 (Telegram qayta yubormasin); xabarlar fon oqimida yuboriladi.
CSRF o'chirilgan (Telegram token yubora olmaydi) — himoya yuqoridagi maxfiy sarlavha.
HTTPS: SECURE_SSL_REDIRECT va proksi sarlavhasi (DJANGO_BEHIND_PROXY) odatdagidek ishlaydi — Telegram faqat
https manziliga yuboradi, shuning uchun redirect (301) bo'lmaydi.
"""

import hmac
import json
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from accounts.permissions import profil_olish
from core.xavfsizlik import mijoz_ip

from . import handlers, sozlama
from .models import BoglashKodi, TelegramHisob
from .yuborish import fon, javoblarni_yubor

log = logging.getLogger('telegram_bot')

MAKS_TANA = 64 * 1024            # Telegram update'lari odatda bir necha KB


def _teng(a, b):
    return hmac.compare_digest(a.encode('utf-8'), b.encode('utf-8'))


@csrf_exempt
@require_POST
def webhook(request, yol):
    if not sozlama.webhook_tayyor() or not _teng(yol, sozlama.webhook_yoli()):
        raise Http404()                                   # yo'l maxfiy: mavjudligi ham bildirilmaydi
    kelgan = request.headers.get('X-Telegram-Bot-Api-Secret-Token', '')
    if not _teng(kelgan, sozlama.webhook_secret()):
        log.warning("Telegram webhook: noto'g'ri secret (ip=%s)", mijoz_ip(request))
        return HttpResponseForbidden()

    uzunlik = request.META.get('CONTENT_LENGTH', '')
    if uzunlik.isdigit() and int(uzunlik) > MAKS_TANA:
        return HttpResponse(status=413)
    tana = request.read(MAKS_TANA + 1)
    if len(tana) > MAKS_TANA:
        return HttpResponse(status=413)
    try:
        update = json.loads(tana.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return HttpResponseBadRequest()
    if not isinstance(update, dict):
        return HttpResponseBadRequest()

    try:
        natija = handlers.ishla(update)
        if natija:
            fon(javoblarni_yubor, natija.chat_id, natija.javoblar, natija.callback_id, natija.ochirish_id)
    except Exception:  # noqa: BLE001 — Telegram qayta-qayta yubormasligi uchun baribir 200
        log.exception("Telegram buyrug'ini qayta ishlashda xato")
    return JsonResponse({'ok': True})


# ==========================================================================
# Kabinet: Telegramni ulash / uzish
# ==========================================================================
KOD_LIMITI = 5            # 10 daqiqada ko'pi bilan nechta kod so'rash mumkin


@login_required
@require_http_methods(['GET', 'POST'])
def ulash(request):
    profil = profil_olish(request.user)
    yoqilgan = sozlama.yoqilgan()
    hisob = TelegramHisob.objects.filter(user=request.user).first()
    kod = deep_link = None

    if request.method == 'POST':
        amal = request.POST.get('amal', '')
        if not yoqilgan and amal != 'uzish':
            messages.info(request, _("Telegram bot hozircha o'chiq."))
            return redirect('telegram_bot:ulash')
        if amal == 'uzish':           # chat_id ni o'chirish bot o'chiq bo'lsa ham mumkin (shaxsiy ma'lumot)
            if hisob:
                hisob.delete()
            messages.success(request, _("Telegram hisobingiz uzildi. Chat ma'lumoti o'chirildi."))
            return redirect('telegram_bot:ulash')
        if amal == 'bildirishnoma' and hisob:
            hisob.bildirishnoma_yoqilgan = not hisob.bildirishnoma_yoqilgan
            hisob.save(update_fields=['bildirishnoma_yoqilgan'])
            messages.success(request, _("Bildirishnomalar yoqildi.") if hisob.bildirishnoma_yoqilgan
                             else _("Bildirishnomalar o'chirildi."))
            return redirect('telegram_bot:ulash')
        if amal == 'kod':
            if BoglashKodi.sorov_soni(request.user) >= KOD_LIMITI:
                messages.error(request, _("Juda ko'p kod so'raldi. 10 daqiqadan keyin qayta urinib ko'ring."))
                return redirect('telegram_bot:ulash')
            _obj, kod = BoglashKodi.yarat(request.user)        # ochiq kod faqat shu javobda ko'rsatiladi
            if sozlama.bot_nomi():
                deep_link = f"https://t.me/{sozlama.bot_nomi()}?start={kod}"
        else:
            return redirect('telegram_bot:ulash')

    return render(request, 'telegram_bot/ulash.html', {
        'profil': profil, 'yoqilgan': yoqilgan, 'hisob': hisob, 'kod': kod, 'deep_link': deep_link,
        'bot_nomi': sozlama.bot_nomi(),
    })
