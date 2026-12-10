"""
O'quv dasturini shaxsiy ma'lumotlarsiz JSON faylga chiqarish (git'da saqlash uchun):

    python manage.py boshlangich_eksport            # -> data/boshlangich_malumot.json
    python manage.py loaddata data/boshlangich_malumot.json   # yangi bazaga yuklash

Faylga kiradi: sayt sozlamalari (telefon, email, Telegram va rasmlarsiz), modul, o'qitish natijalari,
indikatorlar, kriteriyalar, mavzular, materiallar, glossariy, mashqlar, imtihon talablari, adabiyotlar,
yo'nalish / fan / guruhlar, barcha fanlar (KasbFani) va baho topshiriqlari.
KIRMAYDI: foydalanuvchilar, parollar, o'qituvchi biriktirishlari, talabalar ro'yxati va natijalari, jurnallar,
«Namuna» ma'lumotlar. Yuklangan fayllar (media/) alohida ko'chiriladi.
"""

import json

from django.apps import apps
from django.conf import settings
from django.core import serializers
from django.core.management.base import BaseCommand

# Sayt sozlamalaridagi shaxsiy / joyga bog'liq maydonlar — faylda bo'sh qoldiriladi
MAXFIY_MAYDONLAR = [
    'telefon', 'telefon_2', 'email', 'email_2', 'telegram', 'telegram_2', 'xarita_havolasi',
    'logotip', 'muallif_rasmi', 'hero_rasm',
]


class Command(BaseCommand):
    help = "O'quv dasturini shaxsiy ma'lumotlarsiz data/boshlangich_malumot.json ga chiqaradi."

    def add_arguments(self, parser):
        parser.add_argument('--fayl', default=str(settings.BASE_DIR / 'data' / 'boshlangich_malumot.json'))

    def handle(self, *args, **opts):
        modellar = [apps.get_model('core', 'SaytMalumoti')]
        modellar += list(apps.get_app_config('akademik').get_models())
        modellar += list(apps.get_app_config('courses').get_models())
        modellar += [apps.get_model('core', 'KasbFani'), apps.get_model('core', 'BahoTopshirigi')]
        yozuvlar = []
        for m in modellar:
            yozuvlar += json.loads(serializers.serialize('json', m.objects.order_by('pk')))
        yozuvlar = [y for y in yozuvlar
                    if not (y['model'] == 'akademik.guruh' and y['fields']['nomi'].startswith('Namuna'))]
        for y in yozuvlar:
            # foydalanuvchilarga havolalar: yangi bazada ular yo'q
            for f in ('oqituvchilar', 'rahbar'):
                if f in y['fields']:
                    y['fields'][f] = None if f == 'rahbar' else []
            if y['model'] == 'core.kasbfani':
                panel = y['fields'].get('panel') or {}
                for f in ('talabalar', 'javoblar'):      # shaxsiy ma'lumot
                    if f in panel:
                        panel[f] = []
            if y['model'] == 'core.saytmalumoti':
                for f in MAXFIY_MAYDONLAR:
                    if f in y['fields']:
                        y['fields'][f] = ''
        with open(opts['fayl'], 'w', encoding='utf-8', newline='\n') as f:
            json.dump(yozuvlar, f, ensure_ascii=False, indent=1)
            f.write('\n')
        self.stdout.write(self.style.SUCCESS(f"{len(yozuvlar)} ta yozuv -> {opts['fayl']}"))
