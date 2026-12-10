"""Operatsion tizimlar va server xizmatlari (KM.3): modul ishchi dasturi ma'lumotlari."""
from django.db import migrations


def yuklash(apps, schema_editor):
    from core.fan_tahlil import fan_yozuvi, tahlil
    KasbFani = apps.get_model('core', 'KasbFani')
    nom = 'Operatsion tizimlar va server xizmatlari'
    f = KasbFani.objects.filter(nom=nom).first()
    # Admin to'ldirgan bo'lsa tegilmaydi (0016 yozgan soat bo'linishining o'zi to'ldirilgan hisoblanmaydi)
    if f is None or f.tavsif or f.natijalar or f.mavzular or set(f.panel or {}) - {'soat'}:
        return
    y = fan_yozuvi(tahlil()[nom])
    f.tavsif, f.natijalar, f.mavzular, f.havolalar, f.panel = (
        y['tavsif'], y['natijalar'], y['mavzular'], y['havolalar'], y['panel'])
    f.soat = sum(v for k, v in y['panel']['soat'].items() if k != 'mustaqil')
    f.save()


class Migration(migrations.Migration):
    dependencies = [('core', '0018_elektrotexnika_va_elektronika')]
    operations = [migrations.RunPython(yuklash, migrations.RunPython.noop)]
