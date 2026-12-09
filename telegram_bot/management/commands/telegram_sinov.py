"""python manage.py telegram_sinov <chat_id> — test xabar yuborish (bot ishlashini tekshirish)."""

from django.core.management.base import BaseCommand, CommandError

from telegram_bot import api, sozlama


class Command(BaseCommand):
    help = "Berilgan chat_id ga sinov xabarini yuboradi"

    def add_arguments(self, parser):
        parser.add_argument('chat_id', type=int)

    def handle(self, *args, **opts):
        if not sozlama.yoqilgan():
            raise CommandError("TELEGRAM_BOT_TOKEN o'rnatilmagan (.env) — bot o'chiq.")
        try:
            api.xabar_yubor(opts['chat_id'], "✅ Sinov xabari: bot ishlayapti.")
        except api.TelegramXato as e:
            raise CommandError(f"Telegram xatosi: {api.tozala(e)}")
        except OSError as e:
            raise CommandError(f"Tarmoq xatosi: {api.tozala(e)}")
        self.stdout.write(self.style.SUCCESS("Sinov xabari yuborildi."))
