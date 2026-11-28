"""O'qituvchi tasdiqlanganda yoki tasdiq bekor qilinganda huquqlarni moslash."""

from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver

from .models import Profil
from .permissions import OQITUVCHI_GURUHI, oqituvchi_guruhini_sozlash


@receiver(post_save, sender=Profil)
def huquqlarni_moslash(sender, instance, **kwargs):
    from django.contrib.auth.models import Group

    user = instance.user
    if user.is_superuser:
        return
    guruh = Group.objects.filter(name=OQITUVCHI_GURUHI).first() or oqituvchi_guruhini_sozlash()
    kerak = instance.faol_oqituvchi
    if kerak:
        user.groups.add(guruh)
    else:
        user.groups.remove(guruh)
    if user.is_staff != kerak:
        user.is_staff = kerak
        user.save(update_fields=['is_staff'])


def guruhni_yaratish(sender, **kwargs):
    if sender.name == 'accounts':
        oqituvchi_guruhini_sozlash()


post_migrate.connect(guruhni_yaratish, dispatch_uid='accounts_oqituvchi_guruhi')
