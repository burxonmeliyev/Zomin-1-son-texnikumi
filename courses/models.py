# =============================================================================
#  Raqamli ta'lim resursi — LMS platforma
#  © 2026-2027 Ostonoqulov O'rol Alisher o'g'li (muallif)
#  © 2026-2027 Meliyev Burxon Ilxomovich (dasturchi)
#  Zomin tumani 1-son texnikumi. Barcha huquqlar himoyalangan.
#  Mualliflik ma'lumotlarini o'zgartirish taqiqlanadi. Litsenziya: LICENSE fayli.
#  Watermark: ZMN-1STX-LMS-OOA-MBI-2027
# =============================================================================
"""
Natijaga yo'naltirilgan modulli ishchi o'quv dasturi tuzilmasi:

    Modul (yagona)
      └── O'qitish natijasi (1..5)
            └── Baholash indikatori ("1.1", "1.2" ...)
                  ├── Baholash kriteriyasi (2 / 3 / 4 / 5 baho)
                  └── Mavzu (o'quv mazmuni)
                        └── Material (taqdimot, video ...)
    Imtihon talablari, Adabiyotlar — modulga umumiy ro'yxatlar.
"""

import re
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils.html import strip_tags

from .sanitize import html_tozalash
from .utils import odam_oqiydigan_hajm, uz_slugify
from django.utils.translation import gettext_lazy as _

RUXSAT_ETILGAN_KENGAYTMALAR = [
    'ppt', 'pptx', 'pdf', 'doc', 'docx',
    'jpg', 'jpeg', 'png', 'gif', 'webp',     # SVG yo'q: ichida JavaScript bo'lishi mumkin (XSS)
    'mp4', 'avi', 'mkv', 'flv', 'mov', 'webm',
    'mp3', 'wav',
    'html', 'htm',                           # interaktiv dars sahifasi: faqat sandbox'da ochiladi (core/xavfsizlik.py)
]
HTML_KENGAYTMALARI = {'html', 'htm'}


def _qatorlar(matn):
    return [q.strip(' •-–\t') for q in (matn or '').splitlines() if q.strip(' •-–\t')]


# ==========================================================================
# 1. Modul (singleton)
# ==========================================================================
class Modul(models.Model):
    # --- Pasport -------------------------------------------------------------
    mutaxassislik_kodi = models.CharField("Kasb / mutaxassislik kodi", max_length=30, blank=True)
    mutaxassislik_nomi = models.CharField("Kasb / mutaxassislik nomi", max_length=255, blank=True)
    kvalifikatsiya = models.CharField("Kvalifikatsiya", max_length=255, blank=True)
    modul_turi = models.CharField(
        "Modul turi", max_length=150, blank=True,
        help_text="Masalan: Umumkasbiy modul / Maxsus modul",
    )
    modul_kodi = models.CharField("Modul kodi", max_length=30, blank=True)
    modul_nomi = models.CharField("Modul nomi", max_length=255)
    hajmi = models.PositiveSmallIntegerField("Modul hajmi (akademik soat)", null=True, blank=True)
    kredit = models.DecimalField("Kredit", max_digits=4, decimal_places=1, null=True, blank=True)
    davomiyligi = models.PositiveSmallIntegerField(
        "Davomiyligi (pasport bo'yicha, soat)", null=True, blank=True,
    )
    prerekvizit = models.CharField("Prerekvizit", max_length=255, blank=True)
    korekvizit = models.CharField("Korekvizit", max_length=255, blank=True)

    # --- Soatlar -------------------------------------------------------------
    nazariy_soat = models.PositiveSmallIntegerField("Nazariy mashg'ulotlar (soat)", default=0)
    amaliy_soat = models.PositiveSmallIntegerField("Amaliy mashg'ulotlar (soat)", default=0)
    laboratoriya_soat = models.PositiveSmallIntegerField("Laboratoriya mashg'ulotlari (soat)", default=0)
    ishlab_chiqarish_soat = models.PositiveSmallIntegerField("Ishlab chiqarish amaliyoti (soat)", default=0)
    mustaqil_soat = models.PositiveSmallIntegerField("Mustaqil ta'lim (soat)", default=0)

    # --- Mazmun va usullar ---------------------------------------------------
    mazmuni = models.TextField("Modul mazmuni", blank=True)
    oqitish_shakllari = models.TextField(
        "O'qitish shakllari", blank=True, help_text="Har birini yangi qatordan yozing.",
    )
    oqitish_usullari = models.TextField(
        "O'qitish usullari", blank=True, help_text="Har birini yangi qatordan yozing.",
    )

    # --- Kimlar uchun ---------------------------------------------------------
    yonalishlar = models.ManyToManyField(
        'akademik.Yonalish', verbose_name="Yo'nalishlar", blank=True, related_name='moduller',
        help_text="Bu o'quv dasturiga faqat shu yo'nalish(lar) guruhlaridagi talabalar kira oladi. "
                  "Hech biri belgilanmasa — talabalar uchun dastur yopiq.",
    )

    # --- Tuzuvchilar ---------------------------------------------------------
    tuzuvchi = models.TextField("Tuzuvchi", blank=True)
    taqrizchi = models.TextField("Taqrizchi", blank=True)
    namunaviy_dastur_asosi = models.TextField("Namunaviy dastur asosi", blank=True)
    tasdiqlagan = models.TextField("Tasdiqlagan", blank=True)

    class Meta:
        verbose_name = "Modul (ishchi dastur pasporti)"
        verbose_name_plural = "Modul (ishchi dastur pasporti)"

    def __str__(self):
        return f"{self.modul_kodi} {self.modul_nomi}".strip()

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        return 0, {}

    @classmethod
    def joriy(cls):
        """Mavjud yozuv yoki None (yaratmaydi)."""
        return cls.objects.filter(pk=1).first()

    @property
    def mutaxassislik(self):
        return ' — '.join(q for q in (self.mutaxassislik_kodi, self.mutaxassislik_nomi) if q)

    @property
    def shakllar_royxati(self):
        return _qatorlar(self.oqitish_shakllari)

    @property
    def usullar_royxati(self):
        return _qatorlar(self.oqitish_usullari)

    @property
    def jami_soat(self):
        return (self.nazariy_soat + self.amaliy_soat + self.laboratoriya_soat
                + self.ishlab_chiqarish_soat + self.mustaqil_soat)


# ==========================================================================
# 2. O'qitish natijasi
# ==========================================================================
class OqitishNatijasi(models.Model):
    modul = models.ForeignKey(
        Modul, verbose_name="Modul", on_delete=models.CASCADE, related_name='natijalar',
    )
    raqami = models.PositiveSmallIntegerField("Raqami", validators=[MinValueValidator(1)])
    matni = models.TextField("O'qitish natijasi (Learning Outcome)")

    class Meta:
        verbose_name = "O'qitish natijasi"
        verbose_name_plural = "O'qitish natijalari"
        ordering = ['raqami']
        unique_together = [('modul', 'raqami')]

    def __str__(self):
        return f"{self.raqami}-natija. {self.matni[:80]}"


# ==========================================================================
# 3. Baholash indikatori
# ==========================================================================
KOD_VALIDATOR = RegexValidator(r'^\d+\.\d+$', "Kod \"1.1\", \"2.3\" ko'rinishida bo'lishi kerak.")


class BaholashIndikatori(models.Model):
    natija = models.ForeignKey(
        OqitishNatijasi, verbose_name="O'qitish natijasi", on_delete=models.CASCADE,
        related_name='indikatorlar',
    )
    kodi = models.CharField("Kodi", max_length=10, unique=True, validators=[KOD_VALIDATOR])
    matni = models.TextField("Baholash indikatori (Assessment Criteria)")
    # "1.10" ni "1.9" dan keyin to'g'ri saralash uchun (avtomatik)
    kod_tartibi = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        verbose_name = "Baholash indikatori"
        verbose_name_plural = "Baholash indikatorlari"
        ordering = ['natija__raqami', 'kod_tartibi', 'kodi']

    def __str__(self):
        return f"{self.kodi} — {self.matni[:70]}"

    def clean(self):
        super().clean()
        if self.natija_id and self.kodi and '.' in self.kodi:
            if self.kodi.split('.')[0] != str(self.natija.raqami):
                raise ValidationError({
                    'kodi': f"Kod {self.natija.raqami}-natijaga tegishli bo'lishi kerak "
                            f"(masalan {self.natija.raqami}.1).",
                })

    def save(self, *args, **kwargs):
        m = re.match(r'^\d+\.(\d+)$', self.kodi or '')
        self.kod_tartibi = int(m.group(1)) if m else 0
        super().save(*args, **kwargs)


# ==========================================================================
# 4. Baholash kriteriyasi
# ==========================================================================
class BaholashKriteriyasi(models.Model):

    class Baho(models.IntegerChoices):
        QONIQARSIZ = 2, _("2 — qoniqarsiz")
        QONIQARLI = 3, _("3 — qoniqarli")
        YAXSHI = 4, _("4 — yaxshi")
        ALO = 5, _("5 — a'lo")

    indikator = models.ForeignKey(
        BaholashIndikatori, verbose_name="Indikator", on_delete=models.CASCADE,
        related_name='kriteriyalar',
    )
    baho = models.PositiveSmallIntegerField("Baho", choices=Baho.choices)
    tavsifi = models.TextField("Baholash kriteriyasi")

    class Meta:
        verbose_name = "Baholash kriteriyasi"
        verbose_name_plural = "Baholash kriteriyalari"
        ordering = ['indikator__natija__raqami', 'indikator__kod_tartibi', '-baho']
        unique_together = [('indikator', 'baho')]

    def __str__(self):
        return f"{self.indikator.kodi} · {self.baho}"


# ==========================================================================
# 5. Mavzu
# ==========================================================================
class Mavzu(models.Model):

    class MashgulotTuri(models.TextChoices):
        NAZARIY = 'nazariy', _("Nazariy")
        AMALIY = 'amaliy', _("Amaliy")
        LABORATORIYA = 'laboratoriya', _("Laboratoriya")
        ISHLAB_CHIQARISH = 'ishlab_chiqarish', _("Ishlab chiqarish amaliyoti")
        MUSTAQIL = 'mustaqil', _("Mustaqil ta'lim")

    class Holat(models.TextChoices):
        QORALAMA = 'qoralama', _("Qoralama")
        TAYYOR = 'tayyor', _("Tayyor")

    # --- Asosiy --------------------------------------------------------------
    indikator = models.ForeignKey(
        BaholashIndikatori, verbose_name="Baholash indikatori", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='mavzular',
    )
    tartib = models.PositiveSmallIntegerField("Tartib raqami", unique=True)
    mashgulot_turi = models.CharField(
        "Mashg'ulot turi", max_length=20,
        choices=MashgulotTuri.choices, default=MashgulotTuri.NAZARIY,
    )
    nomi = models.CharField("Mavzu nomi", max_length=255)
    slug = models.SlugField(
        "Slug (URL)", max_length=220, unique=True, blank=True,
        help_text="Bo'sh qoldirilsa, mavzu nomidan avtomatik yaratiladi.",
    )
    soat = models.PositiveSmallIntegerField("Soat", default=2)

    # --- Mazmun --------------------------------------------------------------
    maqsad = models.TextField("Mashg'ulot maqsadi", blank=True)
    reja = models.TextField("Reja", blank=True, help_text="Har bir bandni yangi qatordan yozing.")
    bayon = models.TextField("Mavzu bayoni", blank=True)

    # --- Nazorat -------------------------------------------------------------
    nazorat_savollari = models.TextField(
        "Nazorat savollari", blank=True, help_text="Har bir savolni yangi qatordan yozing.",
    )

    holati = models.CharField("Holati", max_length=10, choices=Holat.choices, default=Holat.QORALAMA)
    yaratilgan = models.DateTimeField("Yaratilgan sana", auto_now_add=True)
    yangilangan = models.DateTimeField("Yangilangan sana", auto_now=True)

    class Meta:
        verbose_name = "Mavzu"
        verbose_name_plural = "Mavzular"
        ordering = ['tartib']

    def __str__(self):
        return f"{self.tartib}. {self.nomi}"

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
        self.bayon = html_tozalash(self.bayon)      # XSS himoyasi
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('courses:mavzu', args=[self.slug])

    @property
    def reja_bandlari(self):
        return _qatorlar(self.reja)

    @property
    def savollar_royxati(self):
        return _qatorlar(self.nazorat_savollari)

    def tarkib_holati(self):
        """7 ta tarkibiy qism: [(nomi, bor/yo'q), ...]. materiallar prefetch qilinsa — so'rovsiz."""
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
        holat = self.tarkib_holati()
        return round(sum(1 for _, bor in holat if bor) * 100 / len(holat))


# ==========================================================================
# 6. Material
# ==========================================================================
def material_yuklash_yoli(instance, filename):
    """materiallar/<mavzu tartibi>/<fayl nomi>"""
    return f"materiallar/{instance.mavzu.tartib}/{filename}"


class Material(models.Model):

    class Turi(models.TextChoices):
        TAQDIMOT = 'taqdimot', _("Taqdimot")
        TEXNOLOGIK_XARITA = 'texnologik_xarita', _("Texnologik xarita")
        OQITISH_MODELI = 'oqitish_modeli', _("O'qitish texnologiyasi modeli")
        VIDEO = 'video', _("Video")
        AUDIO = 'audio', _("Audio")
        ANIMATSIYA = 'animatsiya', _("Animatsiya")
        PLAKAT = 'plakat', _("Plakat")
        RASM = 'rasm', _("Rasm")
        MASHQ = 'mashq', _("Mashq va masalalar")
        TEST = 'test', "Test / nazorat topshiriqlari"
        QOSHIMCHA = 'qoshimcha', _("Qo'shimcha material")

    mavzu = models.ForeignKey(
        Mavzu, verbose_name="Mavzu", on_delete=models.CASCADE, related_name='materiallar',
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
        "Tashqi havola", max_length=500, blank=True, help_text="Ixtiyoriy, masalan YouTube havolasi.",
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
        if not self.fayl:
            return ''
        return Path(self.fayl.name).suffix.lstrip('.').lower()

    @property
    def hajm(self):
        if not self.fayl:
            return None
        try:
            return self.fayl.size
        except (FileNotFoundError, OSError, ValueError):
            return None

    @property
    def hajm_matn(self):
        return odam_oqiydigan_hajm(self.hajm)

    @property
    def youtube_id(self):
        """YouTube havolasidan video ID (sahifaga joylash uchun) yoki ''."""
        m = re.search(r'(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([\w-]{11})',
                      self.havola or '')
        return m.group(1) if m else ''


# ==========================================================================
# 6a. Glossariy atamasi
# ==========================================================================
class Atama(models.Model):
    mavzu = models.ForeignKey(
        Mavzu, verbose_name="Mavzu", on_delete=models.CASCADE, related_name='atamalar',
    )
    atama = models.CharField("Atama", max_length=200)
    tarifi = models.TextField("Ta'rifi (izohi)")
    inglizcha = models.CharField("Inglizcha / ruscha muqobili", max_length=200, blank=True)
    havola = models.URLField("Havola (batafsil manba)", max_length=500, blank=True)

    class Meta:
        verbose_name = "Glossariy atamasi"
        verbose_name_plural = "Glossariy (atamalar lug'ati)"
        ordering = ['atama']

    def __str__(self):
        return self.atama


# ==========================================================================
# 6b. Amaliy mashq / topshiriq / test savoli (Baholash vositalari)
# ==========================================================================
def mashq_yuklash_yoli(instance, filename):
    return f"mashqlar/{instance.mavzu.tartib}/{filename}"


class AmaliyMashq(models.Model):

    class Turi(models.TextChoices):
        AMALIY = 'amaliy', _("Amaliy mashq")
        MUSTAQIL = 'mustaqil', _("Mustaqil topshiriq")
        TEST = 'test', _("Test savoli")

    mavzu = models.ForeignKey(
        Mavzu, verbose_name="Mavzu", on_delete=models.CASCADE, related_name='mashqlar',
    )
    turi = models.CharField("Turi", max_length=10, choices=Turi.choices, default=Turi.AMALIY)
    sarlavha = models.CharField("Sarlavha", max_length=255)
    topshiriq = models.TextField("Topshiriq / savol matni")
    bajarish_tartibi = models.TextField(
        "Bajarish tartibi", blank=True, help_text="Har bir qadamni yangi qatordan yozing.",
    )
    kutilgan_natija = models.TextField("Kutilgan natija / baholash mezoni", blank=True)
    variantlar = models.TextField(
        "Javob variantlari (test uchun)", blank=True, help_text="Har bir variantni yangi qatordan yozing.",
    )
    togri_javob = models.PositiveSmallIntegerField(
        "To'g'ri variant raqami", null=True, blank=True, help_text="Masalan: 2 (ikkinchi variant).",
    )
    fayl = models.FileField(
        "Ilova fayl (ixtiyoriy)", upload_to=mashq_yuklash_yoli, blank=True, max_length=300,
        validators=[FileExtensionValidator(RUXSAT_ETILGAN_KENGAYTMALAR)],
    )
    havola = models.URLField(
        "Havola (ixtiyoriy)", max_length=500, blank=True,
        help_text="Masalan: video yo'riqnoma, onlayn test yoki simulyator manzili.",
    )
    ball = models.PositiveSmallIntegerField("Ball", null=True, blank=True)
    tartib = models.PositiveSmallIntegerField("Tartib raqami", default=1)
    # O'qituvchi joylamagan (boshlang'ich to'plamdagi) mashq va testlar talabaga ko'rinmaydi
    joylangan = models.BooleanField("Talabalarga ko'rinadi", default=True)

    class Meta:
        verbose_name = "Amaliy mashq / topshiriq"
        verbose_name_plural = "Amaliy mashqlar va topshiriqlar"
        ordering = ['mavzu__tartib', 'turi', 'tartib', 'id']

    def __str__(self):
        return f"{self.get_turi_display()}: {self.sarlavha}"

    @property
    def qadamlar(self):
        return _qatorlar(self.bajarish_tartibi)

    @property
    def variantlar_royxati(self):
        return _qatorlar(self.variantlar)

    def clean(self):
        super().clean()
        if self.turi == self.Turi.TEST:
            v = self.variantlar_royxati
            if len(v) < 2:
                raise ValidationError({'variantlar': "Test uchun kamida 2 ta variant yozing (har biri yangi qatordan)."})
            if not self.togri_javob or not 1 <= self.togri_javob <= len(v):
                raise ValidationError({'togri_javob': f"1 dan {len(v)} gacha bo'lgan raqam kiriting."})


# ==========================================================================
# 7. Imtihon talabi
# ==========================================================================
class ImtihonTalabi(models.Model):

    class Turi(models.TextChoices):
        NAZARIY = 'nazariy', _("Nazariy")
        AMALIY = 'amaliy', _("Amaliy")
        XAVFSIZLIK = 'xavfsizlik', _("Xavfsizlik")

    turi = models.CharField("Turi", max_length=15, choices=Turi.choices)
    matni = models.TextField("Talab")
    tartib = models.PositiveSmallIntegerField("Tartib raqami", default=1)

    class Meta:
        verbose_name = "Imtihon talabi"
        verbose_name_plural = "Imtihon talablari"
        ordering = ['turi', 'tartib']

    def __str__(self):
        return f"{self.get_turi_display()} {self.tartib}: {self.matni[:70]}"


# ==========================================================================
# 8. Adabiyot
# ==========================================================================
class Adabiyot(models.Model):

    class Turi(models.TextChoices):
        ASOSIY = 'asosiy', _("Asosiy adabiyot")
        INTERNET = 'internet', _("Internet manba")

    turi = models.CharField("Turi", max_length=10, choices=Turi.choices)
    matni = models.TextField("Manba")
    havola = models.URLField("Havola", max_length=500, blank=True)
    tartib = models.PositiveSmallIntegerField("Tartib raqami", default=1)

    class Meta:
        verbose_name = "Adabiyot"
        verbose_name_plural = "Adabiyotlar"
        ordering = ['turi', 'tartib']

    def __str__(self):
        return f"{self.tartib}. {self.matni[:80]}"
