import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings

from .models import Bolim, Material, Mavzu
from .utils import uz_slugify

VAQTINCHA_MEDIA = tempfile.mkdtemp()


class SlugTest(TestCase):
    def test_ozbek_harflari(self):
        self.assertEqual(uz_slugify("O'zbekiston ta’lim tizimi"), 'ozbekiston-talim-tizimi')
        self.assertEqual(uz_slugify("Gʻildirak, shina va choʻtka"), 'gildirak-shina-va-chotka')
        self.assertEqual(uz_slugify("Чизмачилик ва ҳунар"), 'chizmachilik-va-hunar')

    def test_yagona_slug(self):
        a = Mavzu.objects.create(tartib=1, nomi="Kompyuter tizimlari")
        b = Mavzu.objects.create(tartib=2, nomi="Kompyuter tizimlari")
        self.assertEqual(a.slug, 'kompyuter-tizimlari')
        self.assertEqual(b.slug, 'kompyuter-tizimlari-2')


@override_settings(MEDIA_ROOT=VAQTINCHA_MEDIA)
class MaterialTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(VAQTINCHA_MEDIA, ignore_errors=True)

    def setUp(self):
        self.mavzu = Mavzu.objects.create(tartib=5, nomi="Xotira qurilmalari")

    def test_kengaytma_hajm_va_yol(self):
        m = Material.objects.create(
            mavzu=self.mavzu, turi=Material.Turi.TAQDIMOT, sarlavha="Slayd",
            fayl=SimpleUploadedFile("dars.PPTX", b"x" * 2048),
        )
        self.assertEqual(m.kengaytma, 'pptx')
        self.assertEqual(m.hajm, 2048)
        self.assertEqual(m.hajm_matn, '2.0 KB')
        self.assertTrue(m.fayl.name.startswith('materiallar/5/'))

    def test_taqiqlangan_kengaytma(self):
        m = Material(
            mavzu=self.mavzu, turi=Material.Turi.QOSHIMCHA, sarlavha="Virus",
            fayl=SimpleUploadedFile("dastur.exe", b"x"),
        )
        with self.assertRaises(ValidationError):
            m.full_clean()

    def test_fayl_yoki_havola_shart(self):
        with self.assertRaises(ValidationError):
            Material(mavzu=self.mavzu, turi=Material.Turi.VIDEO, sarlavha="Bo'sh").full_clean()
        Material(
            mavzu=self.mavzu, turi=Material.Turi.VIDEO, sarlavha="YouTube",
            havola="https://youtube.com/watch?v=abc",
        ).full_clean()

    def test_toliqlik_foizi(self):
        self.assertEqual(self.mavzu.toliqlik_foizi, 0)
        self.mavzu.bayon = "<p>Matn</p>"
        self.mavzu.nazorat_savollari = "1-savol"
        self.mavzu.save()
        for turi in (Material.Turi.TAQDIMOT, Material.Turi.TEXNOLOGIK_XARITA, Material.Turi.VIDEO):
            Material.objects.create(mavzu=self.mavzu, turi=turi, sarlavha=turi, havola="https://example.com")
        self.assertEqual(self.mavzu.toliqlik_foizi, 71)   # 5/7
        Material.objects.create(mavzu=self.mavzu, turi=Material.Turi.PLAKAT, sarlavha="p", havola="https://e.com")
        Material.objects.create(mavzu=self.mavzu, turi=Material.Turi.QOSHIMCHA, sarlavha="q", havola="https://e.com")
        self.assertEqual(self.mavzu.toliqlik_foizi, 100)


class ExcelImportTest(TestCase):
    def setUp(self):
        self.papka = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.papka, ignore_errors=True)

    def _ishga_tushir(self, *args):
        out = StringIO()
        call_command(*args, stdout=out)
        return out.getvalue()

    def test_namuna_va_import(self):
        fayl = self.papka / 'namuna.xlsx'
        self._ishga_tushir('namuna_excel', str(fayl))
        self.assertTrue(fayl.exists())

        natija = self._ishga_tushir('import_mavzular', str(fayl), '--quruq')
        self.assertIn("Qo'shildi:      12", natija)
        self.assertEqual(Mavzu.objects.count(), 0)          # quruq rejim

        natija = self._ishga_tushir('import_mavzular', str(fayl))
        self.assertIn("Qo'shildi:      12", natija)
        self.assertIn("Xatolar:        0", natija)
        self.assertEqual(Mavzu.objects.count(), 12)
        self.assertEqual(Bolim.objects.count(), 2)
        self.assertEqual(sum(m.soat_hajmi for m in Mavzu.objects.all()), 70)
        self.assertEqual(Mavzu.objects.get(tartib=12).mashgulot_turi, Mavzu.MashgulotTuri.OQUV_AMALIYOTI)
        self.assertEqual(Mavzu.objects.get(tartib=9).mashgulot_turi, Mavzu.MashgulotTuri.LABORATORIYA)

        natija = self._ishga_tushir('import_mavzular', str(fayl))
        self.assertIn("O'zgarishsiz:   12", natija)

    def test_yangilash_va_xatolar(self):
        from openpyxl import Workbook
        Mavzu.objects.create(tartib=1, nomi="Eski nom")
        wb = Workbook()
        ws = wb.active
        ws.append(["№", "Mavzu nomi", "Mashg'ulot turi", "Soat", "Bo'lim"])
        ws.append([1, "Yangi nom", "amaliy", 4, None])
        ws.append([2, "Ikkinchi", "noma'lum tur", 2, None])
        ws.append([None, "Raqamsiz", "Nazariy", 2, None])
        ws.append([1, "Takror", "Nazariy", 2, None])
        ws.append([3, "Uchinchi", "", "", None])
        fayl = self.papka / 'test.xlsx'
        wb.save(fayl)

        natija = self._ishga_tushir('import_mavzular', str(fayl))
        self.assertIn("Qo'shildi:      1", natija)
        self.assertIn("Yangilandi:     1", natija)
        self.assertIn("Xatolar:        3", natija)
        m = Mavzu.objects.get(tartib=1)
        self.assertEqual((m.nomi, m.mashgulot_turi, m.soat_hajmi), ("Yangi nom", 'amaliy', 4))
        self.assertEqual(Mavzu.objects.get(tartib=3).soat_hajmi, 2)


class AdminVaBoshSahifaTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin_test', 'a@a.uz', 'parol12345')
        b = Bolim.objects.create(nomi="1-bo'lim. Kirish", tartib=1)
        self.m1 = Mavzu.objects.create(tartib=1, nomi="Birinchi", bolim=b, holati=Mavzu.Holat.TAYYOR)
        Mavzu.objects.create(tartib=2, nomi="Ikkinchi")
        Material.objects.create(mavzu=self.m1, turi=Material.Turi.VIDEO, sarlavha="v", havola="https://e.com")

    def test_admin_sahifalari(self):
        self.client.force_login(self.admin)
        r = self.client.get('/admin/courses/mavzu/')
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn("Jami mavzular", html)
        self.assertIn("Umumiy to'liqlik", html)
        self.assertIn("14%", html)                # 1/7 -> qizil belgi
        r = self.client.get(f'/admin/courses/mavzu/{self.m1.pk}/change/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('boy_matn.js', r.content.decode())
        self.assertIn('Tarkibiy qismlar', r.content.decode())
        for url in ('/admin/courses/material/', '/admin/courses/bolim/', '/admin/courses/mavzu/add/'):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_bosh_sahifa_statistikasi(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['mavzular_soni'], 2)
        self.assertEqual(r.context['video_soni'], 1)
        self.assertEqual(r.context['tayyorlik']['tayyorlik_foizi'], 50)
        html = r.content.decode()
        self.assertIn('id="tayyorlik"', html)
        self.assertIn('--value:50%', html)
        self.assertIn("2 ta mavzudan 1 tasi tayyor", html)
