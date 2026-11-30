from django.conf import settings
from django.db import models


class AmalJurnali(models.Model):
    """Super admin panelida bajarilgan amallar tarixi: kim, nima, qachon."""

    class Amal(models.TextChoices):
        QOSHISH = 'qoshish', "Qo'shildi"
        OZGARTIRISH = 'ozgartirish', "O'zgartirildi"
        OCHIRISH = 'ochirish', "O'chirildi"
        BOSHQA = 'boshqa', "Amal"

    foydalanuvchi = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Kim", on_delete=models.SET_NULL,
        null=True, blank=True, related_name='amallar',
    )
    amal = models.CharField("Amal", max_length=15, choices=Amal.choices)
    bolim = models.CharField("Bo'lim", max_length=60)
    obyekt = models.CharField("Obyekt", max_length=255, blank=True)
    havola = models.CharField("Havola", max_length=300, blank=True)
    vaqt = models.DateTimeField("Vaqt", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Amal"
        verbose_name_plural = "Amallar jurnali"
        ordering = ['-vaqt', '-id']

    def __str__(self):
        return f"{self.get_amal_display()}: {self.bolim} — {self.obyekt}"


def jurnalga_yoz(request, amal, bolim, obyekt='', havola=''):
    """Amalni jurnalga yozish (xato bo'lsa ham asosiy ishni to'xtatmaydi)."""
    try:
        AmalJurnali.objects.create(
            foydalanuvchi=request.user if request.user.is_authenticated else None,
            amal=amal, bolim=str(bolim)[:60], obyekt=str(obyekt)[:255], havola=havola[:300],
        )
    except Exception:  # noqa: BLE001 — jurnal ixtiyoriy
        pass
