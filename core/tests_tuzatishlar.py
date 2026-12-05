"""Kod tekshiruvida topilgan xatolar qaytmasligi uchun testlar."""

import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import Workbook

from accounts.models import Profil
from core.models import SaytMalumoti
from courses.bolimlar import BOLIMLAR
from courses.models import Adabiyot, Material, Mavzu, Modul
from superadmin.models import AdminRuxsati


class OqituvchiTasdigiTest(TestCase):
    def test_royxatdan_otgan_oqituvchi_tasdiqsiz(self):
        self.assertFalse(SaytMalumoti.load().oqituvchi_avto_tasdiq)
        self.client.post(reverse('accounts:royxat'), {
            'rol': 'oqituvchi', 'username': 'yangi', 'last_name': 'A', 'first_name': 'B',
            'password1': 'Qiyin-parol-77', 'password2': 'Qiyin-parol-77', 'rozilik': 'on',
        })
        self.assertFalse(Profil.objects.get(user__username='yangi').tasdiqlangan)

    def _talabani_oqituvchi_qilish(self, ruxsatlar):
        admin = User.objects.create_user('adm', password='x')
        AdminRuxsati.objects.create(user=admin, ruxsatlar=ruxsatlar)
        talaba = User.objects.create_user('tal', password='x')
        Profil.objects.create(user=talaba, rol='talaba', tasdiqlangan=True)
        self.client.force_login(admin)
        self.client.post(reverse('superadmin:foydalanuvchi', args=[talaba.pk]), {
            'rol': 'oqituvchi', 'username': 'tal', 'last_name': 'A', 'first_name': 'B', 'tasdiqlangan': 'on',
        })
        return Profil.objects.get(user=talaba)

    def test_ruxsatsiz_admin_tasdiqlay_olmaydi(self):
        p = self._talabani_oqituvchi_qilish(['foyd_korish', 'foyd_qoshish'])
        self.assertEqual((p.rol, p.tasdiqlangan), ('oqituvchi', False))

    def test_ruxsatli_admin_tasdiqlaydi(self):
        p = self._talabani_oqituvchi_qilish(['foyd_korish', 'foyd_qoshish', 'foyd_tasdiqlash'])
        self.assertEqual((p.rol, p.tasdiqlangan), ('oqituvchi', True))


class IshgaTushirishTest(TestCase):
    def test_bat_env_yaratadi(self):
        bat = (Path(settings.BASE_DIR) / 'ishga_tushirish.bat').read_text(encoding='utf-8')
        self.assertIn('if not exist ".env" copy ".env.example" ".env"', bat)
        self.assertLess(bat.index('if not exist ".env"'), bat.index('manage.py migrate'))
        namuna = (Path(settings.BASE_DIR) / '.env.example').read_text(encoding='utf-8')
        self.assertIn('\nDJANGO_DEBUG=1', namuna)


class AlmashtirishTest(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        sozlama = override_settings(MEDIA_ROOT=media)
        sozlama.enable()
        self.addCleanup(sozlama.disable)
        self.client.force_login(User.objects.create_superuser('su', '', 'x'))
        self.mavzu = Mavzu.objects.create(tartib=900, nomi='Sinov')
        bolim = next(b for b in BOLIMLAR if b['turlar'])
        self.turi = bolim['turlar'][0]
        Material.objects.create(mavzu=self.mavzu, turi=self.turi, sarlavha='Eski', havola='https://example.com')
        self.url = reverse('panel:resurs_bolim', args=[self.mavzu.pk, bolim['slug']])

    def _yuklash(self, *nomlar):
        self.client.post(self.url, {
            'amal': 'kop_fayl', 'turi': self.turi, 'almashtirish': 'on',
            'fayllar': [SimpleUploadedFile(n, b'x') for n in nomlar],
        })
        return sorted(self.mavzu.materiallar.values_list('sarlavha', flat=True))

    def test_yaroqsiz_fayl_eskisini_ochirmaydi(self):
        self.assertEqual(self._yuklash('virus.exe'), ['Eski'])
        self.assertEqual(self._yuklash('yangi.pdf', 'virus.exe'), ['Eski'])

    def test_yaroqli_fayl_almashtiradi(self):
        self.assertEqual(self._yuklash('yangi.pdf'), ['yangi'])


class ImportRoyxatTest(TestCase):
    def setUp(self):
        Modul.objects.create(modul_nomi='Sinov')
        Adabiyot.objects.all().delete()
        for i in (1, 2, 3):
            Adabiyot.objects.create(turi='asosiy', tartib=i, matni=f'Kitob {i}')

    def _import(self, qatorlar):
        wb = Workbook()
        ws = wb.active
        ws.title = 'Adabiyotlar'
        for q in [('Turi', 'Manba'), *qatorlar]:
            ws.append(q)
        papka = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, papka, ignore_errors=True)
        yol = Path(papka) / 'd.xlsx'
        wb.save(yol)
        call_command('import_dastur', str(yol), stdout=StringIO(), no_color=True)
        return list(Adabiyot.objects.order_by('tartib').values_list('matni', flat=True))

    def test_xatoli_varaq_ozgarmaydi(self):
        natija = self._import([('asosiy', 'Kitob 1'), ('nomalum', 'Kitob 2'), ('asosiy', 'Kitob 3')])
        self.assertEqual(natija, ['Kitob 1', 'Kitob 2', 'Kitob 3'])

    def test_togri_varaq_import_qilinadi(self):
        self.assertEqual(self._import([('asosiy', 'Yangi')]), ['Yangi'])
