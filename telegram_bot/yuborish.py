"""
Xabar yuborish: fon oqimi, tezlik cheklovi (~25 xabar/soniya), xatolarni yutish.

Qoida: Telegram bilan bog'liq HECH QANDAY xato saytni to'xtatmaydi — faqat jurnalga yoziladi.
403 («bot bloklangan») bo'lsa, foydalanuvchining Telegram hisobi avtomatik o'chiriladi.
Jurnalga TOKEN, chat_id va xabar matni yozilmaydi.
"""

import logging
import random
import threading
import time
from datetime import timedelta

from django import db
from django.db import transaction
from django.utils import timezone

from . import api, sozlama
from .models import BildirishnomaJurnali, TelegramHisob

log = logging.getLogger('telegram_bot')

J = BildirishnomaJurnali
SONIYASIGA = 25                 # Telegram: umumiy ~30 xabar/soniya — 25 bilan xavfsiz qolamiz
ORALIQ = 1 / SONIYASIGA
JURNAL_SAQLASH = timedelta(days=60)


def fon(funksiya, *args):
    """Funksiyani alohida (daemon) oqimda ishga tushiradi — so'rov Telegramni kutib qolmasin."""
    if not sozlama.fon_rejim():
        funksiya(*args)
        return

    def ishchi():
        try:
            funksiya(*args)
        except Exception:  # noqa: BLE001 — oqim hech qachon ovozsiz yiqilmasin
            log.exception("Telegram fon oqimida kutilmagan xato")
        finally:
            db.connections.close_all()

    threading.Thread(target=ishchi, name='telegram-yuborish', daemon=True).start()


def navbatga_qoy(funksiya, *args):
    """Tranzaksiya muvaffaqiyatli yakunlangach (on_commit) funksiyani bajaradi; xatosi so'rovga tegmaydi."""
    def bajar():
        try:
            funksiya(*args)
        except Exception:  # noqa: BLE001
            log.exception("Telegram bildirishnomasini tayyorlashda xato")

    transaction.on_commit(bajar, robust=True)


def jurnalga(user_id, turi, holat, xato=''):
    try:
        J.objects.create(user_id=user_id, turi=turi, holat=holat, xato_matni=api.tozala(xato)[:200])
        if random.random() < 0.01:            # eski yozuvlarni vaqti-vaqti bilan tozalash
            J.objects.filter(vaqt__lt=timezone.now() - JURNAL_SAQLASH).delete()
    except Exception:  # noqa: BLE001 — jurnal ixtiyoriy
        log.warning("Bildirishnoma jurnaliga yozib bo'lmadi")


def _bittasini_yubor(chat_id, matn, tugmalar=None, klaviatura=None):
    """429 bo'lsa bir marta kutib qayta uriniladi. Muvaffaqiyatsizlikda istisno ko'tariladi."""
    try:
        return api.xabar_yubor(chat_id, matn, tugmalar, klaviatura)
    except api.TelegramXato as e:
        if e.kod == 429:
            time.sleep(min(e.qayta_urinish or 1, 5))
            return api.xabar_yubor(chat_id, matn, tugmalar, klaviatura)
        raise


def yubor_royxat(elementlar, turi):
    """
    elementlar: [(user_id, chat_id, matn), ...]. Soniyasiga ~25 ta xabar.
    Har biri uchun natija jurnalga yoziladi; xato keyingisiga to'sqinlik qilmaydi.
    """
    for i, (user_id, chat_id, matn) in enumerate(elementlar):
        if i:
            time.sleep(ORALIQ)
        try:
            _bittasini_yubor(chat_id, matn)
        except api.TelegramXato as e:
            if e.bloklangan:
                TelegramHisob.objects.filter(chat_id=chat_id).delete()
                jurnalga(user_id, turi, J.Holat.BLOKLANGAN, "Foydalanuvchi botni bloklagan — hisob uzildi")
                log.info("Telegram: foydalanuvchi %s botni bloklagan, hisob uzildi", user_id)
            else:
                jurnalga(user_id, turi, J.Holat.XATO, f"Telegram {e.kod}: {e.tavsif}")
                log.warning("Telegram xatosi (foydalanuvchi %s): %s", user_id, api.tozala(e))
        except Exception as e:  # noqa: BLE001 — timeout, tarmoq xatosi
            jurnalga(user_id, turi, J.Holat.XATO, f"{type(e).__name__}: {e}")
            log.warning("Telegram tarmoq xatosi (foydalanuvchi %s): %s", user_id, type(e).__name__)
        else:
            jurnalga(user_id, turi, J.Holat.YUBORILDI)


def _tahrirla(chat_id, j):
    """Mavjud xabarni tahrirlaydi. Bo'lmasa False — yangi xabar yuboriladi."""
    try:
        api.xabar_tahrirla(chat_id, j.tahrir_id, j.matn, j.tugmalar)
    except api.TelegramXato as e:
        return 'not modified' in (e.tavsif or '').lower()
    except Exception:  # noqa: BLE001
        return False
    return True


def javoblarni_yubor(chat_id, javoblar, callback_id=None, ochirish_id=0):
    """Bot buyrug'iga javoblar (Javob ro'yxati) — webhook ishidan keyin fon oqimida."""
    if callback_id:
        try:
            api.callback_javob(callback_id)
        except Exception as e:  # noqa: BLE001
            log.warning("answerCallbackQuery xatosi: %s", type(e).__name__)
    if ochirish_id:
        try:
            api.xabar_ochir(chat_id, ochirish_id)
        except Exception as e:  # noqa: BLE001
            log.warning("deleteMessage xatosi: %s", type(e).__name__)
    for i, j in enumerate(javoblar):
        if i:
            time.sleep(ORALIQ)
        if j.tahrir_id and _tahrirla(chat_id, j):
            continue
        try:
            _bittasini_yubor(chat_id, j.matn, j.tugmalar, j.klaviatura)
        except api.TelegramXato as e:
            if e.bloklangan:
                TelegramHisob.objects.filter(chat_id=chat_id).delete()
            log.warning("Telegram javob xatosi: %s", api.tozala(e))
            return
        except Exception as e:  # noqa: BLE001
            log.warning("Telegram javob yuborilmadi: %s", type(e).__name__)
            return
