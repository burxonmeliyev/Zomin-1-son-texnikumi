"""30610403 yo'nalishi va uning fanlari (bosh sahifadagi fanlar ro'yxatidan)."""
from django.db import migrations

KODI = '30610403'
NOMI = 'Kompyuter tarmoqlari va IT-servis'


def yaratish(apps, schema_editor):
    Yonalish = apps.get_model('akademik', 'Yonalish')
    Fan = apps.get_model('akademik', 'Fan')
    KasbFani = apps.get_model('core', 'KasbFani')
    y = (Yonalish.objects.filter(kodi=KODI).first()
         or Yonalish.objects.get_or_create(nomi=NOMI, defaults={'kodi': KODI})[0])
    for f in KasbFani.objects.filter(faol=True).order_by('tartib', 'id'):
        Fan.objects.get_or_create(yonalish=y, nomi=f.nom, defaults={'soat': f.soat})


class Migration(migrations.Migration):
    dependencies = [('akademik', '0001_initial'), ('core', '0020_baholash_kriteriyalari')]
    operations = [migrations.RunPython(yaratish, migrations.RunPython.noop)]
