"""Axborot texnologiyalari: mustaqil ta'lim mavzulari, imtihon talablari, adabiyotlar."""
from django.db import migrations


def yangilash(apps, schema_editor):
    from core.fan_tahlil import fan_yozuvi, tahlil
    KasbFani = apps.get_model('core', 'KasbFani')
    nom = 'Axborot texnologiyalari'
    f = KasbFani.objects.filter(nom=nom).first()
    if f is None:
        return
    y = fan_yozuvi(tahlil()[nom])
    f.tavsif, f.natijalar, f.mavzular, f.havolalar, f.panel = y['tavsif'], y['natijalar'], y['mavzular'], y['havolalar'], y['panel']
    f.save()


class Migration(migrations.Migration):
    dependencies = [('core', '0016_fan_soat_bolinishi')]
    operations = [migrations.RunPython(yangilash, migrations.RunPython.noop)]
