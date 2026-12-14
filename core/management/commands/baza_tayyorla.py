"""
python manage.py baza_tayyorla — ishga_tushirish.bat har safar migrate dan keyin chaqiradi.

* O'quv dasturi (mavzular) yo'q bo'lsa — data/boshlangich_malumot.json yuklanadi.
  (Bazaning fayli bor-yo'qligiga emas, ichidagi ma'lumotga qaraladi: bo'sh yoki chala
  qolgan db.sqlite3 ham to'g'ri tayyorlanadi.)
* Faol super admin yo'q bo'lsa — 3-kod bilan chiqadi, bat fayl createsuperuser ni so'raydi.
  (Birinchi marta super admin yaratish to'xtatib qo'yilgan bo'lsa, keyingi safar yana so'raladi.)
"""

import sys

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand

from courses.models import Mavzu

SUPERADMIN_YOQ = 3


class Command(BaseCommand):
    help = "Bo'sh bazaga o'quv dasturini yuklaydi; super admin yo'qligini 3-kod bilan bildiradi."

    def handle(self, *args, **opts):
        if not Mavzu.objects.exists():
            self.stdout.write("Baza bo'sh: o'quv dasturi yuklanmoqda...")
            call_command('loaddata', str(settings.BASE_DIR / 'data' / 'boshlangich_malumot.json'),
                         stdout=self.stdout)
        if not get_user_model().objects.filter(is_superuser=True, is_active=True).exists():
            sys.exit(SUPERADMIN_YOQ)
