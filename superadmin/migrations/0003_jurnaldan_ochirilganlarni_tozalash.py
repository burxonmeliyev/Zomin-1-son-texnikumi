"""Jurnaldan eski o'chirish yozuvlari va o'chirilgan obyektlarning oldingi yozuvlari olib tashlanadi."""
from django.db import migrations
from django.db.models import Q


def tozalash(apps, schema_editor):
    AmalJurnali = apps.get_model('superadmin', 'AmalJurnali')
    for pk, bolim, obyekt in list(AmalJurnali.objects.filter(amal='ochirish').values_list('pk', 'bolim', 'obyekt')):
        if obyekt:
            # id__lt: shu nom bilan keyinroq qayta yaratilgan obyekt yozuvlariga tegilmaydi
            AmalJurnali.objects.filter(Q(obyekt=obyekt) | Q(obyekt__startswith=f"{obyekt} — "),
                                       bolim=bolim, pk__lt=pk).delete()
    AmalJurnali.objects.filter(amal='ochirish').delete()


class Migration(migrations.Migration):
    dependencies = [('superadmin', '0002_admin_ruxsati')]
    operations = [migrations.RunPython(tozalash, migrations.RunPython.noop)]
