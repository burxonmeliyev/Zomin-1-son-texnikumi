from django.db import migrations, models


def ochirish(apps, schema_editor):
    """Mavjud saytlarda ham avtomatik tasdiqlash o'chiriladi (super admin qayta yoqishi mumkin)."""
    apps.get_model('core', 'SaytMalumoti').objects.update(oqituvchi_avto_tasdiq=False)


class Migration(migrations.Migration):
    dependencies = [('core', '0010_saytmalumoti_test_aralashtirish_and_more')]

    operations = [
        migrations.AlterField(
            model_name='saytmalumoti',
            name='oqituvchi_avto_tasdiq',
            field=models.BooleanField(default=False, help_text="Yoqilgan bo'lsa, ro'yxatdan o'tgan o'qituvchi darhol o'qituvchi paneliga kiradi. O'chirilgan bo'lsa, super admin tasdiqlaydi.", verbose_name="O'qituvchilarni avtomatik tasdiqlash"),
        ),
        migrations.RunPython(ochirish, migrations.RunPython.noop),
    ]
