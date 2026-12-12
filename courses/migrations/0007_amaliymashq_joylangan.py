from django.db import migrations, models


def boshlangichni_yashirish(apps, schema_editor):
    """Mavjud mashq va testlar — boshlang'ich to'plam; o'qituvchi yuklagan topshiriqlargina ko'rinib qoladi."""
    AmaliyMashq = apps.get_model('courses', 'AmaliyMashq')
    AmaliyMashq.objects.exclude(sarlavha__startswith='Topshiriq: ').update(joylangan=False)


class Migration(migrations.Migration):

    dependencies = [('courses', '0006_modul_yonalishlar')]

    operations = [
        migrations.AddField(
            model_name='amaliymashq',
            name='joylangan',
            field=models.BooleanField(default=True, verbose_name="Talabalarga ko'rinadi"),
        ),
        migrations.RunPython(boshlangichni_yashirish, migrations.RunPython.noop),
    ]
