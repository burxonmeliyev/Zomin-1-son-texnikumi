"""
Texnikumning aloqa ma'lumotlarini bazaga yozadi.
Faqat bo'sh maydonlar to'ldiriladi — /superadmin/sozlamalar/ da
qo'lda kiritilgan qiymatlar ustidan yozilmaydi.
"""
from django.db import migrations

MALUMOTLAR = {
    'muassasa_nomi': "Zomin tumani 1-son texnikumi",
    'viloyat': "Jizzax viloyati",
    'tuman': "Zomin tumani",
    'manzil': "Zomin tumani Dashtabod shahri O'zbekiston MFY",
    'telefon': "",
    'telefon_2': "",
    'email': "",
    'email_2': "",
    'telegram': "",
    'telegram_2': "",
}


def yozish(apps, schema_editor):
    SaytMalumoti = apps.get_model('core', 'SaytMalumoti')
    sayt, _ = SaytMalumoti.objects.get_or_create(
        pk=1,
        defaults={
            'muassasa_qisqa_nomi': "Zomin 1-son texnikumi",
            'muallif_fish': "Muallif",
            'fan_nomi': "Fan nomi",
        },
    )
    ozgardi = []
    for maydon, qiymat in MALUMOTLAR.items():
        if not getattr(sayt, maydon):
            setattr(sayt, maydon, qiymat)
            ozgardi.append(maydon)
    if ozgardi:
        sayt.save(update_fields=ozgardi)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0006_aloqa_qoshimcha'),
    ]

    operations = [
        migrations.RunPython(yozish, migrations.RunPython.noop),
    ]
