"""
Data migratsiya: resurs "Kompyuter tizimlari" moduliga moslashtiriladi
(30610403 — Kompyuter tarmoqlari va IT-servis mutaxassisligi).
Bo'sh qoldirilgan maydonlarni /admin/ orqali to'ldiring.
"""

from django.db import migrations

MODUL_MALUMOTLARI = {
    'fan_nomi': "Kompyuter tizimlari",
    'modul_kodi': "",                 # admin panelda kiriting
    'fan_turi': 'maxsus',
    'soat_hajmi': 70,                 # akademik soat
    'kredit': None,                   # admin panelda kiriting
    'talim_yonalishi': "",            # admin panelda kiriting
    'mutaxassislik_kodi': "30610403",
    'mutaxassislik_nomi': "Kompyuter tarmoqlari va IT-servis",
    'kvalifikatsiya': "Kompyuter tarmoqlari va IT-servis",
    'prerekvizit': "UKM.2",
    'korekvizit': "",
    'muallif_lavozimi': "«Kompyuter tizimlari» moduli o'qituvchisi",
    'muallif_haqida': (
        "«Kompyuter tarmoqlari va IT-servis» mutaxassisligi bo'yicha "
        "«Kompyuter tizimlari» modulidan dars beradi. Ushbu raqamli ta'lim "
        "resursi o'quvchilarga modulni mustaqil va qiziqarli o'rganish imkonini "
        "berish maqsadida tayyorlangan."
    ),
}


def yangilash(apps, schema_editor):
    SaytMalumoti = apps.get_model('core', 'SaytMalumoti')
    SaytMalumoti.objects.filter(pk=1).update(**MODUL_MALUMOTLARI)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0003_mutaxassislik_va_modul'),
    ]

    operations = [
        migrations.RunPython(yangilash, migrations.RunPython.noop),
    ]
