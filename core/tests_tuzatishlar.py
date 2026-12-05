"""Kod tekshiruvida topilgan xatolar qaytmasligi uchun testlar."""

import shutil
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from openpyxl import Workbook

from accounts.models import Profil
from core import xavfsizlik as xv
from core.models import SaytMalumoti
from core.qabul import QABUL
from courses.bolimlar import BOLIMLAR
from courses.models import Adabiyot, AmaliyMashq, Atama, Material, Mavzu, Modul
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


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
                                      'LOCATION': 'tarmoq-test'}})
class BittaTarmoqTest(TestCase):
    """Butun texnikum bitta IP orqali chiqqanda ham ishlay olishi kerak."""

    def setUp(self):
        cache.clear()
        self.req = RequestFactory().post('/')

    def test_butun_guruhlar_royxatdan_ota_oladi(self):
        for _ in range(105):                       # 3 ta to'liq guruh
            self.assertFalse(xv.royxat_cheklovi_oshdimi(self.req))
            xv.royxat_hisobla(self.req)

    def test_royxat_cheklovi_baribir_bor(self):
        for _ in range(settings.XAVFSIZLIK['ROYXAT_IP_SOAT']):
            xv.royxat_hisobla(self.req)
        self.assertTrue(xv.royxat_cheklovi_oshdimi(self.req))

    def test_boshqalarning_xatosi_tarmoqni_bloklamaydi(self):
        for i in range(35):                        # 35 talaba 2 tadan xato qildi
            xv.login_xato(self.req, f't{i}')
            xv.login_xato(self.req, f't{i}')
        self.assertEqual(xv.login_blok_qoldi(self.req, 'yangi'), 0)

    def test_kop_login_sinash_bloklanadi(self):
        for i in range(settings.XAVFSIZLIK['LOGIN_IP_URINISH']):
            xv.login_xato(self.req, f't{i}')
        self.assertGreater(xv.login_blok_qoldi(self.req, 'yangi'), 0)

    def test_sanagich_muddati_chozilmaydi(self):
        with mock.patch('time.time') as vaqt:
            for daqiqa, kutilgan in ((0, 1), (50, 2), (61, 1)):
                vaqt.return_value = 1_000_000 + daqiqa * 60
                self.assertEqual(xv._sanagich('xvf:sinov', 3600), kutilgan)


class MaydaTuzatishlarTest(TestCase):
    def test_csv_formula_zararsizlantiriladi(self):
        u = User.objects.create_user('tal', password='x', last_name='=HYPERLINK("x")', first_name='@a')
        Profil.objects.create(user=u, telefon='+998 90 123-45-67')
        self.client.force_login(User.objects.create_superuser('su', '', 'x'))
        matn = self.client.get(reverse('superadmin:foydalanuvchilar_eksport')).content.decode('utf-8-sig')
        self.assertIn(';"\'=HYPERLINK(""x"")";\'@a;', matn)
        self.assertIn(';+998 90 123-45-67;', matn)

    def test_bosh_sahifada_test_va_atama_soni(self):
        mavzu = Mavzu.objects.create(tartib=900, nomi='Sinov')
        AmaliyMashq.objects.create(mavzu=mavzu, turi='test', sarlavha='T', topshiriq='?',
                                   variantlar='a\nb', togri_javob=1)
        Atama.objects.create(mavzu=mavzu, atama='RAM', tarifi='xotira')
        r = self.client.get('/')
        self.assertEqual((r.context['test_soni'], r.context['atama_soni']), (1, 1))

    def test_shablon_yuklanadi(self):
        self.client.force_login(User.objects.create_superuser('su', '', 'x'))
        r = self.client.get(reverse('panel:shablon'))
        self.assertTrue(b''.join(r.streaming_content).startswith(b'PK'))


class YonalishKartochkalariTest(TestCase):
    def test_jami_sonlar_jadvalga_mos(self):
        self.assertEqual([g['jami'] for g in QABUL], [270, 240, 30])
        turlar = {}
        for y in QABUL[0]['yonalishlar']:
            for yorliq, n in y['bolinish']:
                turlar[str(yorliq)] = turlar.get(str(yorliq), 0) + n
        self.assertEqual(turlar, {'Kunduzgi': 180, 'Dual': 90})

    def test_bosh_sahifada_kartochkalar_va_navbar(self):
        r = self.client.get('/')
        self.assertContains(r, 'class="yon-card yon-card--rasm"', count=13)
        self.assertContains(r, 'class="nav-links"')
        self.assertNotContains(r, 'id="natijalar"')
        self.assertNotContains(r, 'class="kpi-card"')

    def test_yonalish_fan_natija_zanjiri(self):
        Modul.objects.create(modul_nomi='Kompyuter tizimlari')
        it = '/yonalish/kompyuter-tarmoqlari-va-it-servis/'
        self.assertContains(self.client.get('/'), f'href="{it}"')
        self.assertContains(self.client.get(it), f'href="{it}fan/"')
        r = self.client.get(it + 'fan/')
        self.assertContains(r, 'id="natijalar"')
        self.assertContains(r, 'id="tarkib"')

    def test_dasturi_yoq_yonalish(self):
        self.assertContains(self.client.get('/yonalish/elektromontyor/'), 'hali kiritilmagan')
        self.assertEqual(self.client.get('/yonalish/elektromontyor/fan/').status_code, 404)
        self.assertEqual(self.client.get('/yonalish/yoq/').status_code, 404)

    def test_suratlar_mavjud_va_manbasi_korsatilgan(self):
        for g in QABUL:
            for y in g['yonalishlar']:
                self.assertTrue((settings.BASE_DIR / 'static' / y['rasm']).is_file(), y['rasm'])
        self.assertContains(self.client.get('/rasm-manbalari/'), 'Wikimedia')
        self.assertContains(self.client.get('/'), 'id="aloqa"')
