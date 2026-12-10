"""
O'quv jarayoni tuzilmasi (super admin panelida boshqariladi):

    Yo'nalish ── fanlar (har bir fanga o'qituvchilar biriktiriladi)
              ├─ o'qituvchilar
              └─ guruhlar ── guruh rahbari, o'qituvchilar
                          └─ talabalar (Profil.oquv_guruhi)

Cheklov: har bir guruhga ham, har bir yo'nalishga ham ko'pi bilan MAKS_TALABA (35) ta talaba.
"""

from django.conf import settings
from django.db import models

MAKS_TALABA = 35
MAKS_YONALISH = 10      # saytda ko'pi bilan shuncha yo'nalish
MAKS_FAN = 50           # bitta yo'nalishda ko'pi bilan shuncha fan

OQITUVCHI_TANLOVI = {'profil__rol': 'oqituvchi'}


class Yonalish(models.Model):
    kodi = models.CharField("Yo'nalish kodi", max_length=30, blank=True, help_text="Masalan: 60610500")
    nomi = models.CharField("Yo'nalish nomi", max_length=255, unique=True)
    tavsif = models.TextField("Tavsif", blank=True)
    oqituvchilar = models.ManyToManyField(
        settings.AUTH_USER_MODEL, verbose_name="O'qituvchilar", blank=True,
        related_name='yonalishlar', limit_choices_to=OQITUVCHI_TANLOVI,
    )
    faol = models.BooleanField("Faol", default=True)
    yaratilgan = models.DateTimeField("Qo'shilgan", auto_now_add=True)

    class Meta:
        verbose_name = "Yo'nalish"
        verbose_name_plural = "Yo'nalishlar"
        ordering = ['nomi']

    def __str__(self):
        return f"{self.kodi} {self.nomi}".strip()

    @property
    def talabalar_soni(self):
        return yonalish_talabalari(self).count()


class Fan(models.Model):
    yonalish = models.ForeignKey(Yonalish, verbose_name="Yo'nalish", on_delete=models.CASCADE,
                                 related_name='fanlar')
    nomi = models.CharField("Fan nomi", max_length=255)
    kodi = models.CharField("Fan kodi", max_length=30, blank=True)
    soat = models.PositiveSmallIntegerField("Hajmi (akademik soat)", null=True, blank=True)
    oqituvchilar = models.ManyToManyField(
        settings.AUTH_USER_MODEL, verbose_name="O'qituvchilar", blank=True,
        related_name='fanlar', limit_choices_to=OQITUVCHI_TANLOVI,
    )

    class Meta:
        verbose_name = "Fan"
        verbose_name_plural = "Fanlar"
        ordering = ['yonalish__nomi', 'nomi']
        constraints = [models.UniqueConstraint(fields=['yonalish', 'nomi'], name='fan_yonalishda_yagona')]

    def __str__(self):
        return self.nomi


class Guruh(models.Model):
    class Kurs(models.IntegerChoices):
        BIRINCHI = 1, "1-kurs"
        IKKINCHI = 2, "2-kurs"
        UCHINCHI = 3, "3-kurs"
        TORTINCHI = 4, "4-kurs"

    nomi = models.CharField("Guruh nomi", max_length=50, unique=True, help_text="Masalan: KT-21")
    yonalish = models.ForeignKey(Yonalish, verbose_name="Yo'nalish", on_delete=models.CASCADE,
                                 related_name='guruhlar')
    kurs = models.PositiveSmallIntegerField("Kurs", choices=Kurs.choices, default=Kurs.BIRINCHI)
    rahbar = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Guruh rahbari (kurator)", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rahbar_guruhlar', limit_choices_to=OQITUVCHI_TANLOVI,
    )
    oqituvchilar = models.ManyToManyField(
        settings.AUTH_USER_MODEL, verbose_name="Biriktirilgan o'qituvchilar", blank=True,
        related_name='oqitadigan_guruhlar', limit_choices_to=OQITUVCHI_TANLOVI,
    )
    yaratilgan = models.DateTimeField("Qo'shilgan", auto_now_add=True)

    class Meta:
        verbose_name = "Guruh"
        verbose_name_plural = "Guruhlar"
        ordering = ['nomi']

    def __str__(self):
        return self.nomi

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Profil.guruh (matn) va kurs — eski kod bilan moslik uchun sinxron saqlanadi
        from accounts.models import Profil
        Profil.objects.filter(oquv_guruhi=self).update(
            guruh=self.nomi, kurs=self.kurs, yonalish=self.yonalish_id)


def yonalish_talabalari(yonalish):
    """Yo'nalish talabalari: guruhi orqali, guruhi bo'lmasa — o'zi tanlagani bo'yicha."""
    from accounts.models import Profil

    return Profil.objects.filter(
        models.Q(oquv_guruhi__yonalish=yonalish)
        | models.Q(oquv_guruhi__isnull=True, yonalish=yonalish, rol=Profil.Rol.TALABA))


def sigim_xatolari(guruh, yonalish, profil_idlar):
    """
    `guruh` (yangi bo'lsa None) tarkibi `profil_idlar` bo'lsa, 35 talik cheklovlar
    buziladimi? Xato matnlari ro'yxati (bo'sh — hammasi joyida).
    """
    idlar = set(profil_idlar)
    xatolar = []
    if len(idlar) > MAKS_TALABA:
        xatolar.append(f"Guruhga ko'pi bilan {MAKS_TALABA} ta talaba kiritiladi (tanlangan: {len(idlar)}).")
    if yonalish is not None:
        # Guruhdan chiqarilgan talaba yo'nalishda qoladi, shuning uchun u ham sanaladi
        boshqalar = yonalish_talabalari(yonalish).exclude(pk__in=idlar)
        jami = boshqalar.count() + len(idlar)
        if jami > MAKS_TALABA:
            xatolar.append(f"«{yonalish.nomi}» yo'nalishiga ko'pi bilan {MAKS_TALABA} ta talaba kiritiladi "
                           f"(saqlansa {jami} ta bo'ladi).")
    return xatolar
