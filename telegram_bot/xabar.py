"""Bot javobining tuzilishi va matn yordamchilari (handlers.py va admin_bot.py uchun umumiy)."""

from dataclasses import dataclass, field
from html import escape

CHEGARA = 4096              # Telegram xabar uzunligi
BOLISH_CHEGARASI = 3800     # bo'lishda zaxira bilan


@dataclass
class Javob:
    matn: str
    tugmalar: list = field(default_factory=list)      # inline_keyboard (xabar ostidagi tugmalar)
    klaviatura: list = field(default_factory=list)    # pastdagi doimiy tugmalar: [['A', 'B'], ['C']]
    tahrir_id: int = 0                                # 0 emas bo'lsa — yangi xabar o'rniga shu xabar tahrirlanadi


@dataclass
class Natija:
    chat_id: int
    javoblar: list
    callback_id: str = ''
    ochirish_id: int = 0                              # chatdan o'chiriladigan xabar (admin paroli)


def e(qiymat):
    return escape(str(qiymat if qiymat is not None else ''), quote=False)


def tugma(matn, data):
    return {'text': matn[:60], 'callback_data': data}


def bol(bloklar, chegara=BOLISH_CHEGARASI):
    """Bloklarni (har biri bitta butun HTML parcha) 4096 belgidan oshmaydigan xabarlarga yig'adi."""
    xabarlar, joriy = [], ''
    for blok in bloklar:
        blok = blok[:CHEGARA - 100]
        if joriy and len(joriy) + len(blok) + 2 > chegara:
            xabarlar.append(joriy)
            joriy = ''
        joriy = f"{joriy}\n\n{blok}" if joriy else blok
    if joriy:
        xabarlar.append(joriy)
    return xabarlar
