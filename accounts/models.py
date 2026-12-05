from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Profil(models.Model):
    """Foydalanuvchi profili: rol (talaba / o'qituvchi) va qo'shimcha ma'lumotlar."""

    class Rol(models.TextChoices):
        TALABA = 'talaba', _("Talaba")
        OQITUVCHI = 'oqituvchi', _("O'qituvchi")

    class Kurs(models.IntegerChoices):
        BIRINCHI = 1, "1-kurs"
        IKKINCHI = 2, "2-kurs"
        UCHINCHI = 3, "3-kurs"
        TORTINCHI = 4, "4-kurs"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="Foydalanuvchi",
        on_delete=models.CASCADE, related_name='profil',
    )
    rol = models.CharField("Rol", max_length=10, choices=Rol.choices, default=Rol.TALABA)
    otasining_ismi = models.CharField("Otasining ismi", max_length=100, blank=True)
    telefon = models.CharField("Telefon", max_length=30, blank=True)

    # Talaba uchun
    yonalish = models.ForeignKey(
        'akademik.Yonalish', verbose_name=_("Yo'nalish"), on_delete=models.SET_NULL,
        null=True, blank=True, related_name='tanlagan_talabalar',
        help_text="Talaba ro'yxatdan o'tishda tanlaydi; keyin faqat administrator o'zgartiradi.",
    )
    guruh = models.CharField("Guruh", max_length=50, blank=True)
    kurs = models.PositiveSmallIntegerField("Kurs", choices=Kurs.choices, null=True, blank=True)
    oquv_guruhi = models.ForeignKey(
        'akademik.Guruh', verbose_name="O'quv guruhi", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='talabalar',
        help_text="Super admin panelida shakllantirilgan guruh (ko'pi bilan 35 talaba).",
    )

    # O'qituvchi uchun
    lavozim = models.CharField("Lavozim", max_length=150, blank=True)
    tasdiqlangan = models.BooleanField(
        "Tasdiqlangan", default=False,
        help_text="O'qituvchi hisobi admin tomonidan tasdiqlangach, boshqaruv paneliga kirish huquqi beriladi.",
    )

    yaratilgan = models.DateTimeField("Ro'yxatdan o'tgan sana", auto_now_add=True)

    class Meta:
        verbose_name = "Profil"
        verbose_name_plural = "Profillar"
        ordering = ['rol', 'user__last_name', 'user__first_name']

    def __str__(self):
        return f"{self.toliq_ism} ({self.get_rol_display()})"

    @property
    def toliq_ism(self):
        qismlar = [self.user.last_name, self.user.first_name, self.otasining_ismi]
        ism = ' '.join(q for q in qismlar if q).strip()
        return ism or self.user.username

    @property
    def bosh_harflar(self):
        qismlar = [q for q in (self.user.last_name, self.user.first_name) if q]
        return ''.join(q[0] for q in qismlar).upper() or self.user.username[:2].upper()

    @property
    def talabami(self):
        return self.rol == self.Rol.TALABA

    @property
    def oqituvchimi(self):
        return self.rol == self.Rol.OQITUVCHI

    @property
    def joriy_yonalish(self):
        """Guruhga biriktirilgan bo'lsa — guruh yo'nalishi, aks holda tanlangani."""
        return self.oquv_guruhi.yonalish if self.oquv_guruhi else self.yonalish

    @property
    def faol_oqituvchi(self):
        return self.oqituvchimi and self.tasdiqlangan
