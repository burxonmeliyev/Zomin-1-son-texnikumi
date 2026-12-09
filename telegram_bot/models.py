"""
Telegram bot:

    TelegramHisob        — foydalanuvchining Telegram chat'i (chat_id shaxsiy ma'lumot sifatida ko'riladi)
    BoglashKodi          — hisobni bog'lash uchun bir martalik kod (faqat HASH saqlanadi)
    BildirishnomaJurnali — yuborish natijasi (kimga, turi, holat, xato) — chat_id va xabar matnisiz
"""

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

# 0/O, 1/I/L kabi o'xshash belgilarsiz alifbo
KOD_ALIFBOSI = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
KOD_UZUNLIGI = 8
KOD_MUDDATI = timedelta(minutes=10)


def kod_hashi(kod):
    """Kodning HMAC-SHA256 hashi (SECRET_KEY bilan) — bazada ochiq kod saqlanmaydi."""
    kod = (kod or '').strip().upper()
    return hmac.new(settings.SECRET_KEY.encode('utf-8'), kod.encode('utf-8'), hashlib.sha256).hexdigest()


class TelegramHisob(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="Foydalanuvchi", on_delete=models.CASCADE,
        related_name='telegram_hisob',
    )
    chat_id = models.BigIntegerField("Chat ID", unique=True)
    username = models.CharField("Telegram username", max_length=64, blank=True)
    boglangan_vaqt = models.DateTimeField("Bog'langan vaqt", default=timezone.now)
    bildirishnoma_yoqilgan = models.BooleanField("Bildirishnoma yoqilgan", default=True)

    class Meta:
        verbose_name = "Telegram hisob"
        verbose_name_plural = "Telegram hisoblar"
        ordering = ['-boglangan_vaqt']

    def __str__(self):
        # chat_id shaxsiy ma'lumot — matnga chiqarilmaydi
        return f"Telegram · {self.user_id}"


class BoglashKodi(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Foydalanuvchi", on_delete=models.CASCADE,
        related_name='telegram_kodlari',
    )
    kod_hash = models.CharField("Kod hashi", max_length=64, unique=True)
    amal_qilish_muddati = models.DateTimeField("Amal qilish muddati")
    ishlatilgan = models.BooleanField("Ishlatilgan", default=False)
    yaratilgan = models.DateTimeField("Yaratilgan", auto_now_add=True)

    class Meta:
        verbose_name = "Bog'lash kodi"
        verbose_name_plural = "Bog'lash kodlari"
        ordering = ['-yaratilgan']

    def __str__(self):
        return f"Bog'lash kodi · {self.user_id}"

    @property
    def yaroqli(self):
        return not self.ishlatilgan and self.amal_qilish_muddati > timezone.now()

    @classmethod
    def yarat(cls, user):
        """
        Yangi kod yaratadi va (obyekt, OCHIQ_KOD) qaytaradi. Ochiq kod faqat shu yerda bor —
        bazaga faqat hash yoziladi. Foydalanuvchining oldingi ishlatilmagan kodlari bekor qilinadi.
        """
        cls.objects.filter(amal_qilish_muddati__lt=timezone.now() - timedelta(days=1)).delete()
        cls.objects.filter(user=user, ishlatilgan=False).update(ishlatilgan=True)
        while True:
            kod = ''.join(secrets.choice(KOD_ALIFBOSI) for _ in range(KOD_UZUNLIGI))
            if not cls.objects.filter(kod_hash=kod_hashi(kod)).exists():
                break
        obj = cls.objects.create(
            user=user, kod_hash=kod_hashi(kod), amal_qilish_muddati=timezone.now() + KOD_MUDDATI,
        )
        return obj, kod

    @classmethod
    def sorov_soni(cls, user, daqiqa=10):
        """So'nggi `daqiqa` ichida shu foydalanuvchi nechta kod yaratgan (suiiste'molga qarshi)."""
        return cls.objects.filter(user=user, yaratilgan__gte=timezone.now() - timedelta(minutes=daqiqa)).count()


class BildirishnomaJurnali(models.Model):

    class Turi(models.TextChoices):
        YANGI_MAVZU = 'yangi_mavzu', "Yangi mavzu"
        YANGI_MATERIAL = 'yangi_material', "Yangi material"
        BAHO = 'baho', "Topshiriq baholandi"
        TEST = 'test', "Test natijasi"
        TOPSHIRIQ = 'topshiriq', "Topshiriq yuborildi (o'qituvchiga)"
        ELON = 'elon', "E'lon"
        SINOV = 'sinov', "Sinov"

    class Holat(models.TextChoices):
        YUBORILDI = 'yuborildi', "Yuborildi"
        XATO = 'xato', "Xato"
        BLOKLANGAN = 'bloklangan', "Bot bloklangan (hisob uzildi)"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Kimga", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='+',
    )
    turi = models.CharField("Turi", max_length=20, choices=Turi.choices)
    holat = models.CharField("Holat", max_length=12, choices=Holat.choices)
    xato_matni = models.CharField("Xato matni", max_length=200, blank=True)
    vaqt = models.DateTimeField("Vaqt", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Bildirishnoma jurnali"
        verbose_name_plural = "Bildirishnoma jurnali"
        ordering = ['-vaqt', '-id']

    def __str__(self):
        return f"{self.get_turi_display()} · {self.get_holat_display()}"
