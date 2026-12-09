"""Chat bo'yicha oddiy tezlik cheklovi (core/xavfsizlik.py dagi kesh uslubida). chat_id kesh kaliti ichida xeshlanadi."""

import time

from django.conf import settings
from django.core.cache import cache

from core.xavfsizlik import _kalit

DERAZA = 60                 # soniya


def _limit():
    return getattr(settings, 'TELEGRAM_CHAT_LIMIT', 20)       # daqiqasiga xabar


def xabar_soni(chat_id):
    """Shu chatdan joriy daqiqadagi xabarlar soni (bu xabar bilan)."""
    k, hozir = _kalit('tg-chat', chat_id), time.time()
    yozuv = cache.get(k)
    if not yozuv or hozir - yozuv['t'] >= DERAZA:
        yozuv = {'n': 0, 't': hozir}
    yozuv['n'] += 1
    cache.set(k, yozuv, DERAZA)
    return yozuv['n']


def oshdimi(n):
    return n > _limit()


# Noto'g'ri bog'lash kodlari (kodni taxmin qilishga qarshi)
KOD_XATO_LIMIT = 5
KOD_XATO_MUDDAT = 15 * 60


def kod_bloklanganmi(chat_id):
    yozuv = cache.get(_kalit('tg-kod', chat_id))
    return bool(yozuv and yozuv['n'] >= KOD_XATO_LIMIT)


def kod_xato(chat_id):
    k = _kalit('tg-kod', chat_id)
    yozuv = cache.get(k) or {'n': 0}
    yozuv['n'] += 1
    cache.set(k, yozuv, KOD_XATO_MUDDAT)


def kod_tozala(chat_id):
    cache.delete(_kalit('tg-kod', chat_id))
