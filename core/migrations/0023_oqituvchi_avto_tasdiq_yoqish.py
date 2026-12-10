from django.db import migrations


def yoqish(apps, schema_editor):
    """Ro'yxatdan o'tgan o'qituvchi darhol panelga kirib, dars va natijalarni qo'sha olsin."""
    apps.get_model('core', 'SaytMalumoti').objects.update(oqituvchi_avto_tasdiq=True)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0022_kasbfani_yonalish'),
    ]

    operations = [
        migrations.RunPython(yoqish, migrations.RunPython.noop),
    ]
