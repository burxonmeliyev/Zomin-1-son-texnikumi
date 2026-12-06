"""Boshlang'ich 9 ta kasb fani (30610403 — Kompyuter tarmoqlari va IT-servis)."""
from django.db import migrations

FANLAR = [
    ("Mehnat muhofazasi va texnika xavfsizligi", 40),
    ("Axborot texnologiyalari", 60),
    ("Kompyuter tizimlari", 70),
    ("Media va axborot savodxonligi", 40),
    ("Elektrotexnika va elektronika", 40),
    ("Elementar dasturlash", 60),
    ("Axborot xavfsizligi", 160),
    ("Kompyuter apparat ta'minoti va IT-servis", 270),
    ("Operatsion tizimlar va server xizmatlari", 260),
]


def yaratish(apps, schema_editor):
    KasbFani = apps.get_model('core', 'KasbFani')
    if KasbFani.objects.exists():
        return
    for i, (nom, soat) in enumerate(FANLAR, 1):
        KasbFani.objects.create(nom=nom, soat=soat, tartib=i, modul_ulangan=(nom == "Kompyuter tizimlari"))


class Migration(migrations.Migration):
    dependencies = [('core', '0011_kasb_fani')]
    operations = [migrations.RunPython(yaratish, migrations.RunPython.noop)]
