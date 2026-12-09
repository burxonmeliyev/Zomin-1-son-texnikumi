"""
Mavjud joylarga ulangan signallar. TOKEN yo'q bo'lsa har biri darrov chiqib ketadi (bot o'chiq).
Yuborish `transaction.on_commit` ichida; xatolar saytga ta'sir qilmaydi (yuborish.navbatga_qoy).
"""

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from courses.models import Material, Mavzu
from talaba.models import TestUrinish, TopshiriqJavobi

from . import bildirish, sozlama
from .yuborish import navbatga_qoy


@receiver(pre_save, sender=Mavzu, dispatch_uid='tg_mavzu_oldin')
def mavzu_oldin(sender, instance, **kwargs):
    if not sozlama.yoqilgan():
        return
    instance._tg_eski = (Mavzu.objects.filter(pk=instance.pk).values_list('holati', flat=True).first()
                         if instance.pk else None)


@receiver(post_save, sender=Mavzu, dispatch_uid='tg_mavzu_keyin')
def mavzu_keyin(sender, instance, **kwargs):
    if not sozlama.yoqilgan():
        return
    eski = getattr(instance, '_tg_eski', None)
    # qoralama -> tayyor (yoki darrov «tayyor» yaratildi): talabalarga xabar
    if instance.holati == Mavzu.Holat.TAYYOR and eski != Mavzu.Holat.TAYYOR:
        navbatga_qoy(bildirish.yangi_mavzu, instance.pk)


@receiver(post_save, sender=Material, dispatch_uid='tg_material_keyin')
def material_keyin(sender, instance, created, **kwargs):
    if sozlama.yoqilgan() and created:
        navbatga_qoy(bildirish.yangi_material, instance.pk)


@receiver(pre_save, sender=TopshiriqJavobi, dispatch_uid='tg_javob_oldin')
def javob_oldin(sender, instance, **kwargs):
    if not sozlama.yoqilgan():
        return
    eski = (TopshiriqJavobi.objects.filter(pk=instance.pk).values('holati', 'baholangan', 'yuborilgan').first()
            if instance.pk else None)
    instance._tg_eski = eski


@receiver(post_save, sender=TopshiriqJavobi, dispatch_uid='tg_javob_keyin')
def javob_keyin(sender, instance, **kwargs):
    if not sozlama.yoqilgan():
        return
    H = TopshiriqJavobi.Holat
    eski = getattr(instance, '_tg_eski', None)
    if instance.holati in (H.BAHOLANGAN, H.QAYTARILGAN):
        if eski is None or eski['holati'] != instance.holati or eski['baholangan'] != instance.baholangan:
            navbatga_qoy(bildirish.baholandi, instance.pk)
    elif instance.holati == H.YUBORILGAN:
        if eski is None or eski['holati'] != H.YUBORILGAN or eski['yuborilgan'] != instance.yuborilgan:
            navbatga_qoy(bildirish.topshiriq_yuborildi, instance.pk)


@receiver(post_save, sender=TestUrinish, dispatch_uid='tg_test_keyin')
def test_keyin(sender, instance, created, **kwargs):
    if sozlama.yoqilgan() and created:
        navbatga_qoy(bildirish.test_natijasi, instance.pk)
