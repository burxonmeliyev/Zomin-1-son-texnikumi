"""
Data migratsiya: sayt uchun boshlang'ich ma'lumotlarni avtomatik kiritadi.
Keyinchalik barcha qiymatlarni /admin/ orqali o'zgartirish mumkin.
"""

from django.db import migrations

BOSHLANGICH_MALUMOT = {
    # Muassasa
    'muassasa_nomi': "Zomin tumani 1-son texnikumi",
    'muassasa_qisqa_nomi': "Zomin 1-son texnikumi",
    'viloyat': "Jizzax viloyati",
    'tuman': "Zomin tumani",
    'manzil': "",           # admin panelda kiriting
    'telefon': "",          # admin panelda kiriting
    'email': "",            # admin panelda kiriting
    'telegram': "",         # admin panelda kiriting
    'veb_sayt': "",
    'xarita_havolasi': "",

    # Muallif
    'muallif_fish': "Xudoyberdiyev Berdiyor Ibrohim o'g'li",
    'muallif_lavozimi': "Informatika va axborot texnologiyalari fani o'qituvchisi",
    'muallif_tajribasi': None,  # admin panelda kiriting
    'muallif_haqida': (
        "Informatika va axborot texnologiyalari fanidan dars beradi. "
        "Ushbu raqamli ta'lim resursi o'quvchilarga fanni mustaqil va qiziqarli "
        "o'rganish imkonini berish maqsadida tayyorlangan."
    ),

    # Resurs
    'fan_nomi': "Informatika va axborot texnologiyalari",
    'talim_darajasi': 'orta_maxsus',
    'fan_turi': 'umumtalim',
    'nominatsiya': "",      # admin panelda kiriting
    'soat_hajmi': None,     # admin panelda kiriting
    'oquv_yili': "2026–2027",
    'tavsif': (
        "Ushbu raqamli ta'lim resursi fanni auditoriyada va mustaqil o'rganish "
        "uchun mo'ljallangan. Unda mavzular to'plami, taqdimot materiallari, "
        "ta'lim texnologiyalari, glossariy, media materiallar, baholash vositalari "
        "hamda vizual-didaktik resurslar bir joyga jamlangan."
    ),

    # Tanlov
    'tanlov_nomi': "«Eng yaxshi raqamli ta'lim resurslari» respublika ko'rik-tanlovi",
    'tanlov_yili': 2027,
}


def malumot_kiritish(apps, schema_editor):
    SaytMalumoti = apps.get_model('core', 'SaytMalumoti')
    SaytMalumoti.objects.update_or_create(pk=1, defaults=BOSHLANGICH_MALUMOT)


def malumot_ochirish(apps, schema_editor):
    SaytMalumoti = apps.get_model('core', 'SaytMalumoti')
    SaytMalumoti.objects.filter(pk=1).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_boshlangich'),
    ]

    operations = [
        migrations.RunPython(malumot_kiritish, malumot_ochirish),
    ]
