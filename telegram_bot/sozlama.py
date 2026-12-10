"""
Bot sozlamalarini o'qish. Hammasi .env dan (config/settings.py); qiymatlar HAR SAFAR settings dan
olinadi (testlarda override_settings ishlashi uchun).

Token bo'sh bo'lsa bot butunlay o'chiq: webhook 404 beradi, signallar hech narsa qilmaydi,
kabinetda «Telegram» bo'limi yashirin.
"""

import re

from django.conf import settings

# Telegram secret_token: 1-256 belgi, faqat A-Z a-z 0-9 _ -
MAXFIY_NAMUNA = re.compile(r'^[A-Za-z0-9_-]{1,256}$')
YOL_NAMUNA = re.compile(r'^[A-Za-z0-9_-]{16,128}$')


def token():
    return getattr(settings, 'TELEGRAM_BOT_TOKEN', '') or ''


def yoqilgan():
    """Bot yoqilganmi (token bor)?"""
    return bool(token())


def webhook_secret():
    return getattr(settings, 'TELEGRAM_WEBHOOK_SECRET', '') or ''


def webhook_yoli():
    return getattr(settings, 'TELEGRAM_WEBHOOK_PATH', '') or ''


def bot_nomi():
    return (getattr(settings, 'TELEGRAM_BOT_USERNAME', '') or '').lstrip('@')


def admin_paroli():
    """Bot ichidagi admin panel (/burxon) paroli. Bo'sh bo'lsa panel o'chiq."""
    return getattr(settings, 'TELEGRAM_ADMIN_PAROL', '') or ''


def sayt_url():
    return (getattr(settings, 'SAYT_URL', '') or '').rstrip('/')


def fon_rejim():
    return getattr(settings, 'TELEGRAM_FON_REJIM', True)


def webhook_tayyor():
    """Webhook qabul qilishga tayyormi: token + to'g'ri formatdagi maxfiy qator va yo'l."""
    return bool(
        yoqilgan()
        and MAXFIY_NAMUNA.match(webhook_secret())
        and YOL_NAMUNA.match(webhook_yoli())
    )


def sayt_havolasi(yol):
    """Saytga to'liq havola (SAYT_URL + yo'l). SAYT_URL bo'lmasa — bo'sh qator."""
    asos = sayt_url()
    return f"{asos}{yol}" if asos else ''
