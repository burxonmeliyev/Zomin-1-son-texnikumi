"""Elektrotexnika va elektronika (UKM.5): modul ishchi dasturi ma'lumotlari."""
from django.db import migrations


def yangilash(apps, schema_editor):
    from core.fan_tahlil import fan_yozuvi, tahlil
    KasbFani = apps.get_model('core', 'KasbFani')
    nom = 'Elektrotexnika va elektronika'
    f = KasbFani.objects.filter(nom=nom).first()
    if f is None:
        return
    y = fan_yozuvi(tahlil()[nom])
    f.tavsif, f.natijalar, f.mavzular, f.havolalar, f.panel = y['tavsif'], y['natijalar'], y['mavzular'], y['havolalar'], y['panel']
    f.save()


class Migration(migrations.Migration):
    dependencies = [('core', '0017_axborot_texnologiyalari_toliq')]
    operations = [migrations.RunPython(yangilash, migrations.RunPython.noop)]
