import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (
    Adabiyot, BaholashIndikatori, BaholashKriteriyasi, ImtihonTalabi,
    Material, Mavzu, Modul, OqitishNatijasi,
)
from .utils import uz_slugify

VAQTINCHA_MEDIA = tempfile.mkdtemp()

# Indikatorlar: natija -> nechta indikator (jami 13)
INDIKATORLAR = {1: 3, 2: 3, 3: 3, 4: 2, 5: 2}


def sintetik_dastur(yol):
    """
    Test uchun dastur fayli: 5 natija, 13 indikator, 48 mavzu,
    52 kriteriya, 20 imtihon talabi, 21 adabiyot.
    Soatlar: nazariy 26, amaliy 44, mustaqil 25.
    """
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)

    ws = wb.create_sheet("Modul")
    ws.append(["Maydon", "Qiymat"])
    for qator in [
        ("Kasb / mutaxassislik kodi", "30610403"),
        ("Kasb / mutaxassislik nomi", "Kompyuter tarmoqlari va IT-servis"),
        ("Kvalifikatsiya", "Kompyuter tarmoqlari va IT-servis"),
        ("Modul turi", "Umumkasbiy modul"),
        ("Modul kodi", "UKM.5"),
        ("Modul nomi", "Kompyuter tizimlari"),
        ("Modul hajmi (akademik soat)", 95),
        ("Kredit", "3,5"),
        ("Nazariy mashg'ulotlar (soat)", 26),
        ("Amaliy mashg'ulotlar (soat)", 44),
        ("Laboratoriya mashg'ulotlari (soat)", None),
        ("Ishlab chiqarish amaliyoti (soat)", 0),
        ("Mustaqil ta’lim (soat)", 25),                 # boshqa apostrof
        ("Davomiyligi (pasport bo'yicha, soat)", 70),
        ("Prerekvizit", "UKM.2"),
        ("Korekvizit", ""),
        ("Modul mazmuni", "Modul mazmuni matni"),
        ("O'qitish shakllari", "ma'ruza; amaliy mashg'ulot; mustaqil ish"),
        ("O'qitish usullari", "keys-stadi;aqliy hujum;klaster"),
        ("Tuzuvchi", "Tuzuvchi F.I.Sh"),
        ("Taqrizchi", "Taqrizchi F.I.Sh"),
        ("Namunaviy dastur asosi", "Namunaviy dastur"),
        ("Tasdiqlagan", "Direktor"),
    ]:
        ws.append(list(qator))

    ws = wb.create_sheet("Natijalar")
    ws.append(["№", "O'qitish natijasi (Learning Outcome)"])
    for n in range(1, 6):
        ws.append([n, f"{n}-natija matni"])

    ws = wb.create_sheet("Indikatorlar")
    ws.append(["Kod", "Natija №", "Baholash indikatori"])
    kodlar = []
    for n, soni in INDIKATORLAR.items():
        for i in range(1, soni + 1):
            kod = f"{n}.{i}"
            kodlar.append(kod)
            ws.append([float(kod) if kod == "1.1" else kod, n, f"{kod} indikator matni"])

    ws = wb.create_sheet("Mavzular")
    ws.append(["Tartib №", "Indikator kodi", "Mashg'ulot turi", "Mavzu nomi", "Soat"])
    turlar = (["nazariy"] * 13) + (["amaliy"] * 22) + (["mustaqil"] * 13)
    for t, turi in enumerate(turlar, start=1):
        soat = 1 if t == 48 else 2                      # mustaqil: 12*2 + 1 = 25
        ws.append([t, kodlar[(t - 1) % len(kodlar)], turi, f"Mavzu {t}: O'zbekcha nom", soat])

    ws = wb.create_sheet("Kriteriylar")
    ws.append(["Indikator kodi", "Baho", "Baholash kriteriyasi"])
    for kod in kodlar:
        for b in (5, 4, 3, 2):
            ws.append([kod, b if b != 3 else "3 (qoniqarli)", f"{kod} uchun {b} baho"])

    ws = wb.create_sheet("Imtihon talablari")
    ws.append(["Turi", "Talab"])
    for turi, soni in (("nazariy", 8), ("amaliy", 8), ("xavfsizlik", 4)):
        for i in range(soni):
            ws.append([turi, f"{turi} talab {i + 1}"])

    ws = wb.create_sheet("Adabiyotlar")
    ws.append(["Turi", "Manba"])
    for i in range(12):
        ws.append(["asosiy", f"Muallif {i + 1}. Kitob nomi. Toshkent, 2020."])
    for i in range(9):
        ws.append(["internet", f"Sayt {i + 1}: https://example{i + 1}.uz/kitob."])

    wb.save(yol)


class SlugTest(TestCase):
    def test_ozbek_harflari(self):
        self.assertEqual(uz_slugify("O'zbekiston ta’lim tizimi"), 'ozbekiston-talim-tizimi')
        self.assertEqual(uz_slugify("Gʻildirak, shina va choʻtka"), 'gildirak-shina-va-chotka')
        self.assertEqual(uz_slugify("Чизмачилик ва ҳунар"), 'chizmachilik-va-hunar')

    def test_yagona_slug(self):
        a = Mavzu.objects.create(tartib=1, nomi="Kompyuter tizimlari")
        b = Mavzu.objects.create(tartib=2, nomi="Kompyuter tizimlari")
        self.assertEqual((a.slug, b.slug), ('kompyuter-tizimlari', 'kompyuter-tizimlari-2'))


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
        self.assertEqual((m.kengaytma, m.hajm, m.hajm_matn), ('pptx', 2048, '2.0 KB'))
        self.assertTrue(m.fayl.name.startswith('materiallar/5/'))

    def test_taqiqlangan_kengaytma_va_bosh_material(self):
        with self.assertRaises(ValidationError):
            Material(mavzu=self.mavzu, turi='qoshimcha', sarlavha="x",
                     fayl=SimpleUploadedFile("dastur.exe", b"x")).full_clean()
        with self.assertRaises(ValidationError):
            Material(mavzu=self.mavzu, turi='video', sarlavha="Bo'sh").full_clean()

    def test_toliqlik_foizi(self):
        self.assertEqual(self.mavzu.toliqlik_foizi, 0)
        self.mavzu.bayon = "<p>Matn</p>"
        self.mavzu.nazorat_savollari = "1-savol"
        self.mavzu.save()
        for turi in ('taqdimot', 'texnologik_xarita', 'video'):
            Material.objects.create(mavzu=self.mavzu, turi=turi, sarlavha=turi, havola="https://e.uz")
        self.assertEqual(self.mavzu.toliqlik_foizi, 71)
        for turi in ('plakat', 'qoshimcha'):
            Material.objects.create(mavzu=self.mavzu, turi=turi, sarlavha=turi, havola="https://e.uz")
        self.assertEqual(self.mavzu.toliqlik_foizi, 100)


class ImportDasturTest(TestCase):
    def setUp(self):
        self.papka = Path(tempfile.mkdtemp())
        self.fayl = self.papka / 'dastur.xlsx'
        sintetik_dastur(self.fayl)

    def tearDown(self):
        shutil.rmtree(self.papka, ignore_errors=True)

    def _import(self, *qoshimcha):
        out = StringIO()
        call_command('import_dastur', str(self.fayl), *qoshimcha, stdout=out)
        return out.getvalue()

    def test_sonlar_va_soatlar(self):
        natija = self._import()
        self.assertIn("Xatolar: 0", natija, natija)
        self.assertEqual(OqitishNatijasi.objects.count(), 5)
        self.assertEqual(BaholashIndikatori.objects.count(), 13)
        self.assertEqual(Mavzu.objects.count(), 48)
        self.assertEqual(BaholashKriteriyasi.objects.count(), 52)
        self.assertEqual(ImtihonTalabi.objects.count(), 20)
        self.assertEqual(Adabiyot.objects.count(), 21)

        def soat(turi):
            return sum(Mavzu.objects.filter(mashgulot_turi=turi).values_list('soat', flat=True))
        self.assertEqual((soat('nazariy'), soat('amaliy'), soat('mustaqil')), (26, 44, 25))

        m = Modul.joriy()
        self.assertEqual((m.nazariy_soat, m.amaliy_soat, m.mustaqil_soat, m.laboratoriya_soat), (26, 44, 25, 0))
        self.assertEqual(str(m.kredit), '3.5')
        self.assertEqual(m.usullar_royxati, ['keys-stadi', 'aqliy hujum', 'klaster'])
        self.assertTrue(BaholashIndikatori.objects.filter(kodi='1.1').exists())   # float 1.1 -> "1.1"
        self.assertEqual(Adabiyot.objects.filter(havola='https://example3.uz/kitob').count(), 1)
        self.assertIn("✔", natija)

    def test_qayta_import_dublikatsiz_va_bayonga_tegmaydi(self):
        self._import()
        mavzu = Mavzu.objects.get(tartib=1)
        mavzu.bayon = "<p>Qo'lda yozilgan bayon</p>"
        mavzu.holati = Mavzu.Holat.TAYYOR
        mavzu.save()
        Material.objects.create(mavzu=mavzu, turi='video', sarlavha="v", havola="https://e.uz")

        natija = self._import()
        self.assertIn("Jami qo'shildi: 0    Jami yangilandi: 0", natija, natija)
        self.assertEqual(Mavzu.objects.count(), 48)
        self.assertEqual(BaholashKriteriyasi.objects.count(), 52)
        self.assertEqual(Adabiyot.objects.count(), 21)
        mavzu.refresh_from_db()
        self.assertEqual(mavzu.bayon, "<p>Qo'lda yozilgan bayon</p>")
        self.assertEqual(mavzu.holati, Mavzu.Holat.TAYYOR)
        self.assertEqual(mavzu.materiallar.count(), 1)

    def test_quruq_rejim(self):
        natija = self._import('--quruq')
        self.assertIn("QURUQ REJIM", natija)
        self.assertEqual(Mavzu.objects.count(), 0)
        self.assertFalse(Modul.objects.exists())

    def test_shablon(self):
        yol = self.papka / 'shablon.xlsx'
        call_command('dastur_shablon', str(yol), stdout=StringIO())
        from openpyxl import load_workbook
        wb = load_workbook(yol)
        self.assertEqual(wb.sheetnames, ["Modul", "Natijalar", "Indikatorlar", "Mavzular",
                                         "Kriteriylar", "Imtihon talablari", "Adabiyotlar"])


class TozalagichTest(TestCase):
    def test_xavfli_html_olib_tashlanadi(self):
        from .sanitize import html_tozalash
        natija = html_tozalash(
            '<h1 style="color:red">Sarlavha</h1><p onclick="x()">Matn <script>alert(1)</script>'
            '<a href="javascript:alert(1)">yomon</a> <a href="https://uz.uz">yaxshi</a></p>'
            '<img src="x" onerror="alert(1)"><span>ichki</span>'
        )
        self.assertNotIn('script', natija)
        self.assertNotIn('onclick', natija)
        self.assertNotIn('onerror', natija)
        self.assertNotIn('javascript:', natija)
        self.assertNotIn('style=', natija)
        self.assertIn('<h2>Sarlavha</h2>', natija)
        self.assertIn('<a href="https://uz.uz" rel="noopener">yaxshi</a>', natija)
        self.assertIn('ichki', natija)

    def test_mavzu_saqlanganda_tozalanadi(self):
        m = Mavzu.objects.create(tartib=1, nomi="X", bayon='<p>OK</p><script>alert(1)</script>')
        self.assertEqual(m.bayon, '<p>OK</p>')


class TalabaSahifalariTest(TestCase):
    def setUp(self):
        self.papka = Path(tempfile.mkdtemp())
        fayl = self.papka / 'dastur.xlsx'
        sintetik_dastur(fayl)
        call_command('import_dastur', str(fayl), stdout=StringIO())

    def tearDown(self):
        shutil.rmtree(self.papka, ignore_errors=True)

    def test_dastur_5_ta_natija(self):
        r = self.client.get('/dastur/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context['natijalar']), 5)
        for n in range(1, 6):      # natija kartalari yangi (fanga bog'langan) manzilga olib boradi
            self.assertContains(r, f'href="/fan/kompyuter-tizimlari/natija/{n}/"')

    def test_eski_natija_manzili_yangisiga_yonaltiriladi(self):
        r = self.client.get('/dastur/natija/1/')
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r['Location'], '/fan/kompyuter-tizimlari/natija/1/')
        self.assertEqual(self.client.get('/dastur/natija/9/').status_code, 404)

    def test_natija_indikator_va_mavzular(self):
        r = self.client.get('/dastur/natija/1/', follow=True)
        self.assertEqual(r.status_code, 200)
        natija = r.context['natija']
        self.assertEqual([i.kodi for i in natija.indikatorlar], ['1.1', '1.2', '1.3'])
        html = r.content.decode()
        self.assertIn("Nazariy va amaliy mashg&#x27;ulotlar", html)
        self.assertIn("Mustaqil ta&#x27;lim", html)
        s = natija.soatlar
        self.assertEqual(s['auditoriya'], s['nazariy'] + s['amaliy_jami'])
        self.assertEqual(s['jami'], s['auditoriya'] + s['mustaqil'])
        self.assertIn("Baholash kriteriyalari", html)
        jami_mavzu = sum(len(i.mavzular) for i in natija.indikatorlar)
        self.assertEqual(jami_mavzu, Mavzu.objects.filter(indikator__natija__raqami=1).count())
        self.assertEqual(self.client.get('/fan/kompyuter-tizimlari/natija/9/').status_code, 404)

    def test_mavzu_sahifasi(self):
        m = Mavzu.objects.get(tartib=2)
        r = self.client.get(m.get_absolute_url())
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, m.nomi.replace("'", "&#x27;"))
        self.assertContains(r, '/mavzu/' + Mavzu.objects.get(tartib=3).slug + '/')

    def test_mavzu_7_bolim(self):
        from .bolimlar import BOLIMLAR
        from .models import Atama
        m = Mavzu.objects.get(tartib=2)
        m.bayon = '<p>Bayon matni</p>'
        m.nazorat_savollari = "Birinchi savol?\nIkkinchi savol?"
        m.save()
        Atama.objects.create(mavzu=m, atama='Protsessor', inglizcha='Processor', tarifi="Markaziy hisoblash qurilmasi")
        r = self.client.get(m.get_absolute_url())
        self.assertEqual(len(r.context['bolimlar']), 7)
        for b in BOLIMLAR:
            url = f'/mavzu/{m.slug}/{b["slug"]}/'
            self.assertContains(r, f'href="{url}"')
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.client.get(f'/mavzu/{m.slug}/mavzular-toplami/'), 'Bayon matni')
        self.assertContains(self.client.get(f'/mavzu/{m.slug}/glossariy/'), 'Protsessor')
        r = self.client.get(f'/mavzu/{m.slug}/baholash/')
        self.assertContains(r, 'Ikkinchi savol?')
        self.assertEqual(self.client.get(f'/mavzu/{m.slug}/yoq-bolim/').status_code, 404)

    def test_bosh_sahifadan_havola(self):
        r = self.client.get('/')
        self.assertContains(r, 'href="/dastur/"')


class AdminVaBoshSahifaTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin_test', 'a@a.uz', 'parol12345')
        self.papka = Path(tempfile.mkdtemp())
        fayl = self.papka / 'dastur.xlsx'
        sintetik_dastur(fayl)
        call_command('import_dastur', str(fayl), stdout=StringIO())

    def tearDown(self):
        shutil.rmtree(self.papka, ignore_errors=True)

    def test_superadmin_kontent_sahifalari(self):
        self.client.force_login(self.admin)
        r = self.client.get('/superadmin/')
        self.assertEqual(r.status_code, 200)
        self.assertIn("Mos keladi", r.content.decode())
        r = self.client.get('/superadmin/kontent/mavzular/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['jami'], 48)
        mavzu = Mavzu.objects.first()
        ind = BaholashIndikatori.objects.first()
        for url in (
            f'/superadmin/kontent/mavzular/{mavzu.pk}/', '/superadmin/kontent/mavzular/yangi/',
            '/superadmin/kontent/natijalar/', f'/superadmin/kontent/natijalar/{ind.natija_id}/',
            '/superadmin/kontent/indikatorlar/', f'/superadmin/kontent/indikatorlar/{ind.pk}/',
            f'/superadmin/kontent/indikatorlar/{ind.pk}/ochirish/',
            '/superadmin/kontent/materiallar/', '/superadmin/kontent/imtihon/', '/superadmin/kontent/adabiyotlar/',
            '/superadmin/kontent/glossariy/', '/superadmin/kontent/mashqlar/', '/superadmin/modul/',
            '/superadmin/kontent/mavzular/?q=mavzu&turi=nazariy&holati=qoralama',
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get('/superadmin/kontent/yoq-bolim/').status_code, 404)

    def test_soat_mos_kelmasa_ogohlantirish(self):
        Mavzu.objects.filter(tartib=1).update(soat=10)
        self.client.force_login(self.admin)
        html = self.client.get('/superadmin/').content.decode()
        self.assertIn("Mos emas", html)

    def test_bosh_sahifa(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="fanIchki"')            # fan paneli oynada yuklanadi
        # fan paneli (oyna ichida yuklanadigan qism) — bazadagi modul ma'lumotidan
        r = self.client.get('/fan/kompyuter-tizimlari/?oyna=1')
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, '<html')
        html = r.content.decode()
        self.assertEqual(r.context['fan'].mavzu_soni, 48)
        self.assertEqual(r.context['fan'].natija_soni, 5)
        for qism in ('id="yuklama"', 'id="natijalar"', 'id="tayyorlik"', '30610403', 'UKM.2',
                     "Umumkasbiy modul", "5-natija matni"):
            self.assertIn(qism, html, qism)


class OmmaviySahifalarTest(TestCase):
    """Glossariy, media kutubxona, qidiruv, sitemap."""

    def setUp(self):
        from .models import Atama, Material
        modul = Modul.objects.create(modul_nomi="Kompyuter tizimlari")
        n = OqitishNatijasi.objects.create(modul=modul, raqami=1, matni="Kompyuterni yig'adi")
        ind = BaholashIndikatori.objects.create(natija=n, kodi='1.1', matni="Qismlar")
        self.m = Mavzu.objects.create(indikator=ind, tartib=1, nomi="Protsessor qurilmasi",
                                      bayon="<p>Arifmetik-mantiqiy qurilma haqida</p>")
        Atama.objects.create(mavzu=self.m, atama="Protsessor", tarifi="Markaziy hisoblash qurilmasi", inglizcha="CPU")
        Atama.objects.create(mavzu=self.m, atama="BIOS", tarifi="Boshlang'ich kiritish-chiqarish tizimi")
        Material.objects.create(mavzu=self.m, turi='video', sarlavha="CPU qanday ishlaydi",
                                havola="https://youtu.be/abcdefghijk")
        Material.objects.create(mavzu=self.m, turi='texnologik_xarita', sarlavha="1-dars xaritasi",
                                havola="https://example.com/x")

    def test_glossariy(self):
        r = self.client.get(reverse('courses:glossariy'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual([h for h, _ in r.context['harflar']], ['B', 'P'])
        self.assertContains(r, "(CPU)")
        r = self.client.get(reverse('courses:glossariy') + '?q=cpu')
        self.assertEqual(r.context['jami'], 1)

    def test_media_kutubxona(self):
        r = self.client.get(reverse('courses:media'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "CPU qanday ishlaydi")
        self.assertContains(r, "1-dars xaritasi")
        r = self.client.get(reverse('courses:media') + '?turi=video')
        self.assertNotContains(r, "1-dars xaritasi")
        r = self.client.get(reverse('courses:media'))
        self.assertContains(r, "youtube-nocookie.com/embed/abcdefghijk")
        r = self.client.get(reverse('courses:media') + '?turi=audio')
        self.assertEqual(len(r.context['sahifa'].object_list), 0)

    def test_qidiruv(self):
        r = self.client.get(reverse('courses:qidiruv') + '?q=mantiqiy')
        self.assertEqual([m.pk for m in r.context['natijalar']['mavzular']], [self.m.pk])
        r = self.client.get(reverse('courses:qidiruv') + '?q=bios')
        self.assertEqual(len(r.context['natijalar']['atamalar']), 1)
        r = self.client.get(reverse('courses:qidiruv') + '?q=a')
        self.assertEqual(r.context['natijalar'], {})

    def test_menyuda_bosh_havola_yoq(self):
        r = self.client.get(reverse('courses:glossariy'))
        self.assertContains(r, reverse('courses:media'))
        self.assertNotContains(r, 'class="nav-link" href="#"')

    def test_sitemap_va_robots(self):
        r = self.client.get('/sitemap.xml')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, self.m.get_absolute_url())
        self.assertContains(self.client.get('/robots.txt'), 'Sitemap: http://testserver/sitemap.xml')
