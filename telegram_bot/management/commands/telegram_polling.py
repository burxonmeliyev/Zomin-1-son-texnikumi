"""
python manage.py telegram_polling — botni o'z kompyuteringizda ishga tushirish (webhook va tunnelsiz).

Bot Telegramdan xabarlarni o'zi so'rab oladi, shuning uchun saytni internetga ochish shart emas.
Ishga tushganda webhook o'chiriladi (Telegram ikkalasini birga ishlatmaydi). Serverga qaytishda:
python manage.py telegram_webhook o'rnat
"""

import logging
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from telegram_bot import api, handlers, sozlama
from telegram_bot.yuborish import javoblarni_yubor

log = logging.getLogger('telegram_bot')

KUTISH = 3          # Telegram yangi xabarni shuncha soniya kutadi (api.TIMEOUT dan kichik bo'lishi shart)
XATODAN_KEYIN = 5


def bir_qadam(offset):
    """Yangi xabarlarni oladi, javob beradi va keyingi offset ni qaytaradi."""
    yangilanishlar = api.chaqir('getUpdates', offset=offset, timeout=KUTISH, limit=20,
                                allowed_updates=['message', 'callback_query']) or []
    for update in yangilanishlar:
        offset = update['update_id'] + 1
        close_old_connections()
        try:
            n = handlers.ishla(update)
            if n:
                javoblarni_yubor(n.chat_id, n.javoblar, n.callback_id, n.ochirish_id)
        except Exception:  # noqa: BLE001 — bitta xato xabar botni to'xtatmasin
            log.exception("Telegram buyrug'ini qayta ishlashda xato")
    return offset


class Command(BaseCommand):
    help = "Botni polling rejimida ishga tushiradi (o'z kompyuteringiz uchun)"

    def add_arguments(self, parser):
        parser.add_argument('--majburiy', action='store_true',
                            help="DEBUG o'chiq bo'lsa ham webhookni o'chirib ishga tushirish")

    def handle(self, *args, **opts):
        if not sozlama.yoqilgan():
            raise CommandError("TELEGRAM_BOT_TOKEN o'rnatilmagan (.env) — bot o'chiq.")
        if not settings.DEBUG and not opts['majburiy']:
            raise CommandError("Bu serverga o'xshaydi (DEBUG o'chiq): polling webhookni o'chiradi. "
                               "Baribir kerak bo'lsa: --majburiy")
        try:
            bot = api.chaqir('getMe')
            api.chaqir('deleteWebhook')
            api.buyruqlar_ornat()
        except api.TelegramXato as e:
            raise CommandError(f"Telegram xatosi: {api.tozala(e)}")
        except OSError as e:
            raise CommandError(f"Tarmoq xatosi: {api.tozala(e)}")
        self.stdout.write(self.style.SUCCESS(f"Bot ishlayapti: @{bot.get('username')}"))
        self.stdout.write("To'xtatish: Ctrl+C yoki shu oynani yopish.")
        self.stdout.flush()

        offset = 0
        try:
            while True:
                try:
                    offset = bir_qadam(offset)
                except (api.TelegramXato, OSError) as e:
                    self.stderr.write(f"Aloqa xatosi, qayta urinilmoqda: {api.tozala(e)}")
                    time.sleep(XATODAN_KEYIN)
        except KeyboardInterrupt:
            self.stdout.write("Bot to'xtatildi.")
