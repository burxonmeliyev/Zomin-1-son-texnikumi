from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from courses.models import Mavzu


class BazaTayyorlaTest(TestCase):
    """ishga_tushirish.bat: bo'sh bazaga dastur yuklanadi, super admin yo'qligi 3-kod bilan bildiriladi."""

    def chaqir(self):
        try:
            call_command('baza_tayyorla', stdout=StringIO())
        except SystemExit as e:
            return e.code
        return 0

    def test_bosh_baza_toldiriladi_va_superadmin_soraladi(self):
        self.assertFalse(Mavzu.objects.exists())
        self.assertEqual(self.chaqir(), 3)
        self.assertTrue(Mavzu.objects.exists())

    def test_ikkinchi_marta_qayta_yuklanmaydi(self):
        self.chaqir()
        soni = Mavzu.objects.count()
        self.chaqir()
        self.assertEqual(Mavzu.objects.count(), soni)

    def test_superadmin_bor_bolsa_0(self):
        get_user_model().objects.create_superuser('bosh', 'b@b.uz', 'Parol12345x')
        self.assertEqual(self.chaqir(), 0)

    def test_nofaol_superadmin_hisoblanmaydi(self):
        get_user_model().objects.create_superuser('bosh', 'b@b.uz', 'Parol12345x', is_active=False)
        self.assertEqual(self.chaqir(), 3)
