"""Material o'chirilganda yoki fayli almashtirilganda eski faylni diskdan o'chirish."""

from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from .models import AmaliyMashq, Material


@receiver(post_delete, sender=Material)
def material_faylini_ochirish(sender, instance, **kwargs):
    if instance.fayl:
        instance.fayl.delete(save=False)


@receiver(pre_save, sender=Material)
def eski_faylni_ochirish(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        eski = Material.objects.get(pk=instance.pk).fayl
    except Material.DoesNotExist:
        return
    if eski and eski.name != (instance.fayl.name if instance.fayl else None):
        eski.delete(save=False)


@receiver(post_delete, sender=AmaliyMashq)
def mashq_faylini_ochirish(sender, instance, **kwargs):
    if instance.fayl:
        instance.fayl.delete(save=False)


@receiver(pre_save, sender=AmaliyMashq)
def mashq_eski_faylini_ochirish(sender, instance, **kwargs):
    if not instance.pk:
        return
    eski = AmaliyMashq.objects.filter(pk=instance.pk).first()
    if eski and eski.fayl and eski.fayl.name != (instance.fayl.name if instance.fayl else None):
        eski.fayl.delete(save=False)

# --- Ofis fayllarini (PPTX, DOCX) sayt ichida ko'rsatish uchun PDF tayyorlash ---
from django.db.models.signals import post_save  # noqa: E402


@receiver(post_save, sender=Material)
def material_pdf_tayyorlash(sender, instance, **kwargs):
    from . import korish
    korish.fonda_tayyorla(instance)


@receiver(post_delete, sender=Material)
def material_pdf_keshini_ochirish(sender, instance, **kwargs):
    from . import korish
    korish.kesh_ochirish(instance.pk)


# --- Resurslar markazi (core.FanResursi): o'chirilganda fayl va PDF keshi ham o'chadi ---
@receiver(post_delete, sender='core.FanResursi')
def fan_resursi_faylini_ochirish(sender, instance, **kwargs):
    from . import korish
    if instance.fayl:
        instance.fayl.delete(save=False)
    korish.kesh_ochirish(instance.pk, instance.kesh_prefiksi)


@receiver(post_save, sender='core.FanResursi')
def fan_resursi_pdf_tayyorlash(sender, instance, **kwargs):
    from . import korish
    korish.fonda_tayyorla(instance)
