"""Javob o'chirilganda yoki fayli almashtirilganda eski faylni diskdan o'chirish."""

from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from .models import TopshiriqJavobi


@receiver(post_delete, sender=TopshiriqJavobi)
def javob_faylini_ochirish(sender, instance, **kwargs):
    if instance.fayl:
        instance.fayl.delete(save=False)


@receiver(pre_save, sender=TopshiriqJavobi)
def javob_eski_faylini_ochirish(sender, instance, **kwargs):
    if not instance.pk:
        return
    eski = TopshiriqJavobi.objects.filter(pk=instance.pk).only('fayl').first()
    if eski and eski.fayl and eski.fayl.name != (instance.fayl.name if instance.fayl else None):
        eski.fayl.delete(save=False)
