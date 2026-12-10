"""
Telegram Bot API — faqat stdlib (urllib), tashqi kutubxonasiz. Har bir chaqiruv timeout=5 soniya.

Xavfsizlik: token URL ichida bo'ladi, shuning uchun istisno matnlari va jurnalga TOKEN HECH QACHON
chiqmaydi (`tozala()` uni olib tashlaydi). Chaqiruvchi faqat TelegramXato yoki oddiy Exception oladi.
"""

import json
import logging
import urllib.error
import urllib.request

from . import sozlama
from .ulanish import ochish

log = logging.getLogger('telegram_bot')

TIMEOUT = 5
MAKS_JAVOB = 256 * 1024          # Telegram javobini o'qish chegarasi


class TelegramXato(Exception):
    """Telegram API xato qaytardi (ok=false yoki HTTP xato)."""

    def __init__(self, kod, tavsif='', qayta_urinish=0):
        super().__init__(f"{kod}: {tavsif}")
        self.kod = kod
        self.tavsif = tavsif
        self.qayta_urinish = qayta_urinish

    @property
    def bloklangan(self):
        """Foydalanuvchi botni bloklagan / o'chirgan / chat yo'q — hisobni o'chirish kerak."""
        t = (self.tavsif or '').lower()
        return self.kod == 403 or (self.kod == 400 and ('chat not found' in t or 'user is deactivated' in t))


def tozala(matn):
    """Matndan tokenni olib tashlaydi (jurnal / xato xabari uchun)."""
    matn = str(matn)
    t = sozlama.token()
    if t:
        matn = matn.replace(t, '***')
    return matn


def chaqir(metod, **parametrlar):
    """
    Bot API metodini chaqiradi va `result` ni qaytaradi.
    TelegramXato — Telegram rad etdi; boshqa istisnolar (timeout, tarmoq) — URLError/OSError/TimeoutError.
    """
    t = sozlama.token()
    if not t:
        raise TelegramXato(0, "Bot o'chiq (token yo'q)")
    so_rov = urllib.request.Request(
        f"https://api.telegram.org/bot{t}/{metod}",
        data=json.dumps(parametrlar).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with ochish(so_rov, timeout=TIMEOUT) as javob:
            tana = javob.read(MAKS_JAVOB)
    except urllib.error.HTTPError as e:
        # 4xx/5xx: Telegram odatda JSON tavsif ham yuboradi
        try:
            d = json.loads(e.read(MAKS_JAVOB) or b'{}')
        except (ValueError, OSError):
            d = {}
        qayta = (d.get('parameters') or {}).get('retry_after', 0)
        raise TelegramXato(e.code, tozala(d.get('description', '')), qayta) from None
    except urllib.error.URLError as e:
        raise OSError(tozala(f"Tarmoq xatosi: {e.reason}")) from None
    try:
        d = json.loads(tana)
    except ValueError:
        raise TelegramXato(0, "Telegram noto'g'ri javob qaytardi") from None
    if not d.get('ok'):
        raise TelegramXato(d.get('error_code', 0), tozala(d.get('description', '')),
                           (d.get('parameters') or {}).get('retry_after', 0))
    return d.get('result')


def xabar_yubor(chat_id, matn, tugmalar=None, klaviatura=None):
    """
    sendMessage (HTML, havola oldindan ko'rinishi yo'q).
    tugmalar: inline_keyboard ro'yxati; klaviatura: pastdagi doimiy tugmalar [['A', 'B'], ...].
    """
    p = {'chat_id': chat_id, 'text': matn, 'parse_mode': 'HTML', 'disable_web_page_preview': True}
    if tugmalar:
        p['reply_markup'] = {'inline_keyboard': tugmalar}
    elif klaviatura:
        p['reply_markup'] = {
            'keyboard': [[{'text': t} for t in qator] for qator in klaviatura],
            'resize_keyboard': True, 'is_persistent': True,
        }
    return chaqir('sendMessage', **p)


def xabar_tahrirla(chat_id, xabar_id, matn, tugmalar=None):
    return chaqir('editMessageText', chat_id=chat_id, message_id=xabar_id, text=matn, parse_mode='HTML',
                  disable_web_page_preview=True, reply_markup={'inline_keyboard': tugmalar or []})


def xabar_ochir(chat_id, xabar_id):
    return chaqir('deleteMessage', chat_id=chat_id, message_id=xabar_id)


# Telegramdagi «/» menyusi. /burxon ataylab ko'rsatilmaydi.
BUYRUQ_MENYUSI = (
    ('start', "Bosh menyu"),
    ('hisob', "Hisobim"),
    ('fanlar', "Fanlar"),
    ('oqituvchilar', "O'qituvchilar"),
    ('aloqa', "Aloqa ma'lumotlari"),
    ('sayt', "Sayt va bot haqida"),
    ('bildirishnoma', "Bildirishnomani yoqish / o'chirish"),
    ('uzish', "Hisobni uzish"),
    ('yordam', "Yordam"),
)


def buyruqlar_ornat():
    return chaqir('setMyCommands', commands=[{'command': k, 'description': t} for k, t in BUYRUQ_MENYUSI])


def callback_javob(callback_id, matn=''):
    return chaqir('answerCallbackQuery', callback_query_id=callback_id, **({'text': matn} if matn else {}))
