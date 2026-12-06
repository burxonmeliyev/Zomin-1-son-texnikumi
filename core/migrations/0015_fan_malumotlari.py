"""Kasb fanlarining ishchi dasturlarini yuklash (admin to'ldirgan fanlarga tegilmaydi)."""
import re

from django.db import migrations


def yuklash(apps, schema_editor):
    from core.fan_tahlil import fan_yozuvi, tahlil
    KasbFani = apps.get_model('core', 'KasbFani')
    for nom, d in tahlil().items():
        f = KasbFani.objects.filter(nom=nom).first()
        if f is None:
            continue
        soat = re.search(r'\d+', dict(d['pasport'])['HAJM'])
        if soat:
            f.soat = int(soat.group())
        if not (f.panel or f.tavsif or f.natijalar or f.mavzular):
            y = fan_yozuvi(d)
            f.tavsif, f.natijalar, f.mavzular, f.havolalar, f.panel = (
                y['tavsif'], y['natijalar'], y['mavzular'], y['havolalar'], y['panel'])
        f.save()


class Migration(migrations.Migration):
    dependencies = [('core', '0014_talim_darajasi_nomi')]
    operations = [migrations.RunPython(yuklash, migrations.RunPython.noop)]
