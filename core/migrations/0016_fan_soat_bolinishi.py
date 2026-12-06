"""Fan soati = nazariy + amaliy + ishlab chiqarish; bo'linish panelga yoziladi."""
from django.db import migrations


def yangilash(apps, schema_editor):
    from core.fan_tahlil import soat_bolinishi, tahlil
    KasbFani = apps.get_model('core', 'KasbFani')
    for nom, d in tahlil().items():
        f = KasbFani.objects.filter(nom=nom).first()
        t = soat_bolinishi(d)
        if f is None or not t:
            continue
        f.soat = t.get('nazariy', 0) + t.get('amaliy', 0) + t.get('ishlab', 0)
        f.panel = {**(f.panel or {}), 'soat': t}
        f.save()


class Migration(migrations.Migration):
    dependencies = [('core', '0015_fan_malumotlari')]
    operations = [migrations.RunPython(yangilash, migrations.RunPython.noop)]
