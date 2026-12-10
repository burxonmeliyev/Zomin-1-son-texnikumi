"""
Webhookni boshqarish:

    python manage.py telegram_webhook o'rnat    # setWebhook (secret_token bilan)
    python manage.py telegram_webhook o'chir    # deleteWebhook
    python manage.py telegram_webhook holat     # getWebhookInfo

Token, secret va maxfiy yo'l ekranga chiqarilmaydi.
"""

from django.core.management.base import BaseCommand, CommandError

from telegram_bot import api, sozlama

BUYRUQLAR = {
    "o'rnat": 'ornat', 'ornat': 'ornat', "o'chir": 'ochir', 'ochir': 'ochir', 'holat': 'holat',
}


def webhook_url():
    return sozlama.sayt_havolasi(f"/telegram/webhook/{sozlama.webhook_yoli()}/")


def yashir(url):
    """URL dagi maxfiy yo'l qismini yashiradi (chiqish/jurnal uchun)."""
    yol = sozlama.webhook_yoli()
    return url.replace(yol, '***') if yol and url else url


class Command(BaseCommand):
    help = "Telegram webhookni o'rnatish / o'chirish / holatini ko'rish"

    def add_arguments(self, parser):
        parser.add_argument('amal', choices=sorted(BUYRUQLAR), help="o'rnat | o'chir | holat")

    def handle(self, *args, **opts):
        if not sozlama.yoqilgan():
            raise CommandError("TELEGRAM_BOT_TOKEN o'rnatilmagan (.env) — bot o'chiq.")
        amal = BUYRUQLAR[opts['amal']]
        try:
            getattr(self, f'_{amal}')()
        except api.TelegramXato as e:
            raise CommandError(f"Telegram xatosi: {api.tozala(e)}")
        except OSError as e:
            raise CommandError(f"Tarmoq xatosi: {api.tozala(e)}")

    def _ornat(self):
        if not sozlama.webhook_tayyor():
            raise CommandError(
                "TELEGRAM_WEBHOOK_SECRET (A-Z a-z 0-9 _ -) va TELEGRAM_WEBHOOK_PATH (kamida 16 belgi, "
                "A-Z a-z 0-9 _ -) to'g'ri to'ldirilishi kerak.")
        if not sozlama.sayt_url().startswith('https://'):
            raise CommandError("SAYT_URL https:// bilan boshlanishi kerak (Telegram faqat HTTPS webhook qabul qiladi).")
        api.chaqir(
            'setWebhook', url=webhook_url(), secret_token=sozlama.webhook_secret(),
            allowed_updates=['message', 'callback_query'], max_connections=10,
        )
        self.stdout.write(self.style.SUCCESS(f"Webhook o'rnatildi: {yashir(webhook_url())}"))
        api.buyruqlar_ornat()
        self.stdout.write("Buyruqlar menyusi yangilandi.")

    def _ochir(self):
        api.chaqir('deleteWebhook')
        self.stdout.write(self.style.SUCCESS("Webhook o'chirildi."))

    def _holat(self):
        d = api.chaqir('getWebhookInfo') or {}
        self.stdout.write(f"Manzil: {yashir(d.get('url', '')) or '(o‘rnatilmagan)'}")
        self.stdout.write(f"Kutilayotgan yangilanishlar: {d.get('pending_update_count', 0)}")
        if d.get('last_error_message'):
            self.stdout.write(self.style.WARNING(f"So'nggi xato: {api.tozala(d['last_error_message'])}"))
        else:
            self.stdout.write("So'nggi xato: yo'q")
        if d.get('url') and d.get('url') != webhook_url():
            self.stdout.write(self.style.WARNING("Diqqat: o'rnatilgan manzil .env dagi sozlamaga mos emas."))
