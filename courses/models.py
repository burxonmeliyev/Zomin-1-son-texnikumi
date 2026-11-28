from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils.html import strip_tags

from .utils import odam_oqiydigan_hajm, uz_slugify

RUXSAT_ETILGAN_KENGAYTMALAR = [
    'ppt', 'pptx', 'pdf', 'doc', 'docx',
    'jpg', 'jpeg', 'png', 'gif', 'svg',
    'mp4', 'avi', 'mkv', 'flv', 'mov', 'webm',
    'mp3', 'wav',
]


# ==========================================================================
# Bo'lim
# ==========================================================================
class Bolim(models.Model):
    """Mavzular guruhi (ixtiyoriy). Masalan: "1-bo'lim. Kirish"."""

    nomi = models.CharField("Bo'lim nomi", max_length=255, unique=True)
    tartib = models.PositiveSmallIntegerField("Tartib raqami", default=1)

    class Meta:
        verbose_name = "Bo'lim"
        verbose_name_plural = "Bo'limlar"
        ordering = ['tartib', 'nomi']

    def __str__(self):
        return self.nomi


# ==========================================================================
# Mavzu
# ==========================================================================
class Mavzu(models.Model):

    class MashgulotTuri(models.TextChoices):
        NAZARIY = 'nazariy', "Nazariy"
        AMALIY = 'amaliy', "Amaliy"
        LABORATORIYA = 'laboratoriya', "Laboratoriya"
        OQUV_AMALIYOTI = 'oquv_amaliyoti', "O'quv amaliyoti"

    class Holat(models.TextChoices):
        QORALAMA = 'qoralama', "Qoralama"
        TAYYOR = 'tayyor', "Tayyor"

    # --- Asosiy --------------------------------------------------------------
    bolim = models.ForeignKey(
        Bolim, verbose_name="Bo'lim", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='mavzular',
    )
    tartib = models.PositiveSmallIntegerField("Tartib raqami", unique=True)
    nomi = models.CharField("Mavzu nomi", max_length=255)
    slug = models.SlugField(
        "Slug (URL)", max_length=220, unique=True, blank=True,
        help_text="Bo'sh qoldirilsa, mavzu nomidan avtomatik yaratiladi.",
    )
    mashgulot_turi = models.CharField(
        "Mashg'ulot turi", max_length=20,
        choices=MashgulotTuri.choices, default=MashgulotTuri.NAZARIY,
    )
    soat_hajmi = models.PositiveSmallIntegerField("Soat hajmi", default=2)

    # --- Mazmun --------------------------------------------------------------
    maqsad = models.TextField("Mashg'ulot maqsadi", blank=True)
    reja = models.TextField(
        "Reja", blank=True,
        help_text="Har bir bandni yangi qatordan yozing.",
    )
    bayon = models.TextField("Mavzu bayoni", blank=True)

    # --- Nazorat -------------------------------------------------------------
    nazorat_savollari = models.TextField(
        "Nazorat savollari", blank=True,
        help_text="Har bir savolni yangi qatordan yozing.",
    )

    holati = models.CharField(
        "Holati", max_length=10, choices=Holat.choices, default=Holat.QORALAMA,
    )
    yaratilgan = models.DateTimeField("Yaratilgan sana", auto_now_add=True)
    yangilangan = models.DateTimeField("Yangilangan sana", auto_now=True)

    class Meta:
        verbose_name = "Mavzu"
        verbose_name_plural = "Mavzular"
        ordering = ['tartib']

    def __str__(self):
        return f"{self.tartib}. {self.nomi}"

    # --- Slug ----------------------------------------------------------------
    def _yagona_slug(self):
        asos = uz_slugify(self.nomi) or f"mavzu-{self.tartib}"
        slug, n = asos, 2
        while Mavzu.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            slug = f"{asos}-{n}"
            n += 1
        return slug

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._yagona_slug()
        super().save(*args, **kwargs)

    # --- Ro'yxatlar ----------------------------------------------------------
    @property
    def reja_bandlari(self):
        return [q.strip() for q in self.reja.splitlines() if q.strip()]

    @property
    def savollar_royxati(self):
        return [q.strip() for q in self.nazorat_savollari.splitlines() if q.strip()]

    # --- To'liqlik -----------------------------------------------------------
    def tarkib_holati(self):
        """
        7 ta tarkibiy qism va ularning mavjudligi: [(nomi, bor/yo'q), ...]
        `materiallar` oldindan prefetch qilingan bo'lsa, qo'shimcha so'rov yo'q.
        """
        T = Material.Turi
        turlar = {m.turi for m in self.materiallar.all()}
        return [
            ("Mavzu bayoni", bool(strip_tags(self.bayon).strip())),
            ("Taqdimot", T.TAQDIMOT in turlar),
            ("Texnologik xarita", T.TEXNOLOGIK_XARITA in turlar),
            ("Video", T.VIDEO in turlar),
            ("Ko'rgazmali material", bool(turlar & {T.PLAKAT, T.RASM, T.ANIMATSIYA})),
            ("Nazorat savollari", bool(self.nazorat_savollari.strip())),
            ("Qo'shimcha material", T.QOSHIMCHA in turlar),
        ]

    @property
    def toliqlik_foizi(self):
        """To'liqlik foizi: 7 ta qismdan nechtasi bor (0–100)."""
        holat = self.tarkib_holati()
        return round(sum(1 for _, bor in holat if bor) * 100 / len(holat))


# ==========================================================================
# Material
# ==========================================================================
def material_yuklash_yoli(instance, filename):
    """materiallar/<mavzu tartibi>/<fayl nomi>"""
    return f"materiallar/{instance.mavzu.tartib}/{filename}"


class Material(models.Model):

    class Turi(models.TextChoices):
        TAQDIMOT = 'taqdimot', "Taqdimot"
        TEXNOLOGIK_XARITA = 'texnologik_xarita', "Texnologik xarita"
        OQITISH_MODELI = 'oqitish_modeli', "O'qitish texnologiyasi modeli"
        VIDEO = 'video', "Video"
        AUDIO = 'audio', "Audio"
        ANIMATSIYA = 'animatsiya', "Animatsiya"
        PLAKAT = 'plakat', "Plakat"
        RASM = 'rasm', "Rasm"
        MASHQ = 'mashq', "Mashq va masalalar"
        QOSHIMCHA = 'qoshimcha', "Qo'shimcha material"

    mavzu = models.ForeignKey(
        Mavzu, verbose_name="Mavzu", on_delete=models.CASCADE,
        related_name='materiallar',
    )
    turi = models.CharField("Turi", max_length=20, choices=Turi.choices)
    sarlavha = models.CharField("Sarlavha", max_length=255)
    izoh = models.TextField("Izoh", blank=True)
    fayl = models.FileField(
        "Fayl", upload_to=material_yuklash_yoli, blank=True, max_length=300,
        validators=[FileExtensionValidator(RUXSAT_ETILGAN_KENGAYTMALAR)],
        help_text="Ruxsat etilgan: " + ", ".join(RUXSAT_ETILGAN_KENGAYTMALAR),
    )
    havola = models.URLField(
        "Tashqi havola", max_length=500, blank=True,
        help_text="Ixtiyoriy, masalan YouTube havolasi.",
    )
    tartib = models.PositiveSmallIntegerField("Tartib raqami", default=1)

    class Meta:
        verbose_name = "Material"
        verbose_name_plural = "Materiallar"
        ordering = ['mavzu__tartib', 'tartib', 'id']

    def __str__(self):
        return f"{self.get_turi_display()}: {self.sarlavha}"

    def clean(self):
        super().clean()
        if not self.fayl and not self.havola:
            raise ValidationError("Fayl yuklang yoki tashqi havola kiriting.")

    @property
    def kengaytma(self):
        """'pptx', 'mp4' ... Fayl bo'lmasa — bo'sh satr."""
        if not self.fayl:
            return ''
        return Path(self.fayl.name).suffix.lstrip('.').lower()

    @property
    def hajm(self):
        """Fayl hajmi baytda (fayl topilmasa — None)."""
        if not self.fayl:
            return None
        try:
            return self.fayl.size
        except (FileNotFoundError, OSError, ValueError):
            return None

    @property
    def hajm_matn(self):
        return odam_oqiydigan_hajm(self.hajm)
