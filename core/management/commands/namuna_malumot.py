"""
Saytni sinab ko'rish uchun NAMUNA ma'lumot: guruhlar, talabalar, o'qituvchi kartalari va yangiliklar.

    python manage.py namuna_malumot             # qo'shish (qayta ishga tushirsa takrorlanmaydi)
    python manage.py namuna_malumot --ochirish  # faqat namuna ma'lumotlarni o'chirish

Hammasining nomi «Namuna» deb boshlanadi. Namuna talabalarda parol yo'q — ular bilan kirib bo'lmaydi.
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Profil
from akademik.models import Guruh, Yonalish
from core.models import BlogPost, Oqituvchi

LOGIN_BOSHI = 'namuna_talaba_'
GURUHLAR = [('Namuna-KT-1', 1), ('Namuna-KT-2', 2)]
HAR_GURUHDA = 5
OQITUVCHILAR = [
    ('Namuna O\'qituvchi 1', "Maxsus fanlar o'qituvchisi", 'Kompyuter tizimlari'),
    ('Namuna O\'qituvchi 2', "Maxsus fanlar o'qituvchisi", 'Axborot xavfsizligi'),
    ('Namuna O\'qituvchi 3', "Ishlab chiqarish ta'limi ustasi", 'Operatsion tizimlar'),
]
YANGILIKLAR = [
    ('Namuna: yangi o\'quv yili boshlandi', "Bu sinov uchun yozilgan namuna yangilik."),
    ('Namuna: amaliy mashg\'ulotlar jadvali', "Bu sinov uchun yozilgan namuna e'lon."),
]


class Command(BaseCommand):
    help = "Sinov uchun namuna guruh, talaba, o'qituvchi va yangiliklar qo'shadi (yoki o'chiradi)."

    def add_arguments(self, parser):
        parser.add_argument('--ochirish', action='store_true', help="Namuna ma'lumotlarni o'chirish")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts['ochirish']:
            User.objects.filter(username__startswith=LOGIN_BOSHI).delete()
            Guruh.objects.filter(nomi__in=[n for n, _ in GURUHLAR]).delete()
            Oqituvchi.objects.filter(fish__in=[o[0] for o in OQITUVCHILAR]).delete()
            BlogPost.objects.filter(sarlavha__in=[y[0] for y in YANGILIKLAR]).delete()
            self.stdout.write(self.style.SUCCESS("Namuna ma'lumotlar o'chirildi."))
            return

        yonalish = Yonalish.objects.filter(kodi='30610403').first()
        if yonalish is None:
            raise CommandError("30610403 yo'nalishi topilmadi. Avval: python manage.py migrate")

        n = 0
        for nomi, kurs in GURUHLAR:
            guruh, _ = Guruh.objects.get_or_create(nomi=nomi, defaults={'yonalish': yonalish, 'kurs': kurs})
            for _i in range(HAR_GURUHDA):
                n += 1
                user, yangi = User.objects.get_or_create(
                    username=f'{LOGIN_BOSHI}{n}', defaults={'first_name': 'Namuna', 'last_name': f'Talaba {n}'})
                if yangi:
                    user.set_unusable_password()
                    user.save()
                Profil.objects.update_or_create(user=user, defaults={
                    'rol': Profil.Rol.TALABA, 'yonalish': yonalish, 'oquv_guruhi': guruh,
                    'guruh': nomi, 'kurs': kurs,
                })

        for tartib, (fish, lavozim, fan) in enumerate(OQITUVCHILAR, 1):
            Oqituvchi.objects.get_or_create(fish=fish, defaults={'lavozim': lavozim, 'fan': fan, 'tartib': tartib})
        for sarlavha, matn in YANGILIKLAR:
            if not BlogPost.objects.filter(sarlavha=sarlavha).exists():
                BlogPost.objects.create(sarlavha=sarlavha, qisqacha=matn, matn=matn)

        self.stdout.write(self.style.SUCCESS(
            f"Namuna qo'shildi: {len(GURUHLAR)} guruh, {n} talaba, {len(OQITUVCHILAR)} o'qituvchi, "
            f"{len(YANGILIKLAR)} yangilik. O'chirish: python manage.py namuna_malumot --ochirish"))
