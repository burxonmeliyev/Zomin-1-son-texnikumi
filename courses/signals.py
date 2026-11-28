"""Material o'chirilganda yoki fayli almashtirilganda eski faylni diskdan o'chirish."""

from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from .models import Material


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
