"""
Talabaning o'quv faoliyati:

    MavzuHolati      — mavzuni ochgani, ko'rgan bo'limlari, «o'rgandim» belgisi
    TestUrinish      — mavzu testini topshirish natijasi (har urinish alohida)
    TopshiriqJavobi  — amaliy / mustaqil topshiriqqa yuborilgan javob va o'qituvchi bahosi
"""

import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone

from courses.models import AmaliyMashq, Mavzu
from courses.utils import odam_oqiydigan_hajm
from django.utils.translation import gettext_lazy as _

JAVOB_KENGAYTMALARI = [
    'pdf', 'doc', 'docx', 'ppt', 'pptx', 'xls', 'xlsx', 'txt', 'rtf', 'odt',
    'jpg', 'jpeg', 'png', 'gif', 'zip', 'rar', '7z', 'pkt',
]
JAVOB_MAX_MB = 25


def foizdan_baho(foiz):
    """Test foizi -> 5 ballik baho (86 / 71 / 56 chegaralari)."""
    if foiz >= 86:
        return 5
    if foiz >= 71:
        return 4
    if foiz >= 56:
        return 3
    return 2


# ==========================================================================
# Mavzuni o'rganish holati
# ==========================================================================
class MavzuHolati(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Talaba", on_delete=models.CASCADE,
        related_name='mavzu_holatlari',
    )
    mavzu = models.ForeignKey(
        Mavzu, verbose_name="Mavzu", on_delete=models.CASCADE, related_name='talaba_holatlari',
    )
    korilgan_bolimlar = models.JSONField("Ko'rilgan bo'limlar", default=list, blank=True)
    birinchi_ochilgan = models.DateTimeField("Birinchi ochilgan", auto_now_add=True)
    oxirgi_ochilgan = models.DateTimeField("Oxirgi ochilgan", default=timezone.now)
    organilgan = models.DateTimeField("O'rganilgan sana", null=True, blank=True)

    class Meta:
        verbose_name = "Mavzu o'rganish holati"
        verbose_name_plural = "Mavzularni o'rganish holati"
        ordering = ['-oxirgi_ochilgan']
        constraints = [models.UniqueConstraint(fields=['user', 'mavzu'], name='talaba_mavzu_yagona')]

    def __str__(self):
        return f"{self.user} · {self.mavzu}"


class FanMavzuHolati(models.Model):
    """Modulsiz fan (mavzulari KasbFani.panel da) mavzusini talaba o'rganib bo'lgani."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Talaba", on_delete=models.CASCADE,
        related_name='fan_mavzu_holatlari',
    )
    fan = models.ForeignKey(
        'core.KasbFani', verbose_name="Fan", on_delete=models.CASCADE, related_name='talaba_holatlari',
    )
    kalit = models.CharField("Mavzu kaliti", max_length=60)
    organilgan = models.DateTimeField("O'rganilgan sana", auto_now_add=True)

    class Meta:
        verbose_name = "Fan mavzusi o'rganilgani"
        verbose_name_plural = "O'rganilgan fan mavzulari"
        constraints = [models.UniqueConstraint(fields=['user', 'fan', 'kalit'], name='talaba_fan_mavzu_yagona')]

    def __str__(self):
        return f"{self.user} · {self.fan} · {self.kalit}"


# ==========================================================================
# Test urinishi
# ==========================================================================
class TestUrinish(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Talaba", on_delete=models.CASCADE,
        related_name='test_urinishlari',
    )
    mavzu = models.ForeignKey(
        Mavzu, verbose_name="Mavzu", on_delete=models.CASCADE, related_name='test_urinishlari',
    )
    togri = models.PositiveSmallIntegerField("To'g'ri javoblar", default=0)
    jami = models.PositiveSmallIntegerField("Savollar soni", default=0)
    foiz = models.PositiveSmallIntegerField("Natija (%)", default=0)
    javoblar = models.JSONField("Javoblar", default=dict, blank=True,
                                help_text="{savol_id: tanlangan variant raqami}")
    sarflangan_vaqt = models.PositiveIntegerField("Sarflangan vaqt (soniya)", null=True, blank=True)
    sana = models.DateTimeField("Topshirilgan sana", auto_now_add=True)

    class Meta:
        verbose_name = "Test natijasi"
        verbose_name_plural = "Test natijalari"
        ordering = ['-sana']

    def __str__(self):
        return f"{self.user} · {self.mavzu.tartib}-mavzu · {self.foiz}%"

    @property
    def baho(self):
        return foizdan_baho(self.foiz)


# ==========================================================================
# Topshiriq javobi
# ==========================================================================
def javob_yuklash_yoli(instance, filename):
    """topshiriqlar/<talaba id>/<tasodifiy>/<fayl nomi> — manzilni taxmin qilib bo'lmaydi."""
    return f"topshiriqlar/{instance.user_id}/{uuid.uuid4().hex[:12]}/{Path(filename).name}"


class TopshiriqJavobi(models.Model):

    class Holat(models.TextChoices):
        YUBORILGAN = 'yuborilgan', _("Tekshirilmoqda")
        QAYTARILGAN = 'qaytarilgan', _("Qayta ishlashga qaytarildi")
        BAHOLANGAN = 'baholangan', _("Baholandi")

    class Baho(models.IntegerChoices):
        QONIQARSIZ = 2, _("2 — qoniqarsiz")
        QONIQARLI = 3, _("3 — qoniqarli")
        YAXSHI = 4, _("4 — yaxshi")
        ALO = 5, _("5 — a'lo")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Talaba", on_delete=models.CASCADE,
        related_name='topshiriq_javoblari',
    )
    mashq = models.ForeignKey(
        AmaliyMashq, verbose_name="Topshiriq", on_delete=models.CASCADE, related_name='javoblar',
    )
    matn = models.TextField("Javob matni", blank=True)
    fayl = models.FileField(
        "Ilova fayl", upload_to=javob_yuklash_yoli, blank=True, max_length=300,
        validators=[FileExtensionValidator(JAVOB_KENGAYTMALARI)],
    )
    holati = models.CharField("Holati", max_length=12, choices=Holat.choices, default=Holat.YUBORILGAN)
    baho = models.PositiveSmallIntegerField("Baho", choices=Baho.choices, null=True, blank=True)
    ball = models.PositiveSmallIntegerField("Ball", null=True, blank=True)
    izoh = models.TextField("O'qituvchi izohi", blank=True)
    baholagan = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Baholagan o'qituvchi", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='+',
    )
    yuborilgan = models.DateTimeField("Yuborilgan sana", default=timezone.now)
    baholangan = models.DateTimeField("Baholangan sana", null=True, blank=True)
    urinish = models.PositiveSmallIntegerField("Yuborishlar soni", default=1)

    class Meta:
        verbose_name = "Topshiriq javobi"
        verbose_name_plural = "Topshiriq javoblari"
        ordering = ['-yuborilgan']
        constraints = [models.UniqueConstraint(fields=['user', 'mashq'], name='talaba_topshiriq_yagona')]

    def __str__(self):
        return f"{self.user} · {self.mashq.sarlavha}"

    def clean(self):
        super().clean()
        if not (self.matn or '').strip() and not self.fayl:
            raise ValidationError("Javob matnini yozing yoki fayl biriktiring.")

    @property
    def tahrirlash_mumkin(self):
        """Baholangan javobni talaba o'zgartira olmaydi."""
        return self.holati != self.Holat.BAHOLANGAN

    @property
    def fayl_nomi(self):
        return Path(self.fayl.name).name if self.fayl else ''

    @property
    def fayl_hajmi(self):
        if not self.fayl:
            return ''
        try:
            return odam_oqiydigan_hajm(self.fayl.size)
        except (FileNotFoundError, OSError, ValueError):
            return ''
