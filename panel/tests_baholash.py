import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from core.fan_xizmat import barcha_fanlar, fan_malumoti
from core.models import BahoTopshirigi, FanResursi, KasbFani
from courses.models import BaholashIndikatori, Modul, OqitishNatijasi


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class BaholashPanelTest(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser('bosh', password='x-Parol-123'))
        self.fan = KasbFani.objects.get(nom='Elektrotexnika va elektronika')
        self.fm = fan_malumoti(self.fan)
        self.ind = self.fm.natijalar[0].indikatorlar[0]
        self.url = reverse('panel:baholash_indikator', args=[self.fan.pk, self.ind.kalit])

    def maydonlar(self, **qoshimcha):
        d = {f'b{b}-kriteriya': m for _, b, m in self.ind.kriteriyalar}
        d.update(qoshimcha)
        return d

    def test_sahifalar_ochiladi(self):
        self.assertContains(self.client.get(reverse('panel:baholash')), self.fan.nom)
        self.assertContains(self.client.get(reverse('panel:baholash_fan', args=[self.fan.pk])), self.url)
        for fan in barcha_fanlar():
            for n in fan.natijalar:
                for i in n.indikatorlar[:1]:
                    r = self.client.get(reverse('panel:baholash_indikator', args=[fan.pk, i.kalit]))
                    self.assertEqual(r.status_code, 200, fan.nom)

    def test_kriteriya_tahriri_va_topshiriq_saytda_chiqadi(self):
        r = self.client.post(self.url, self.maydonlar(**{
            'b5-kriteriya': 'Yangilangan kriteriya', 'b5-topshiriq': 'Sxema tuzing',
            'b5-havola': 'https://example.com/video',
            'b4-fayl': SimpleUploadedFile('topshiriq.pdf', b'%PDF-1.4'),
        }))
        self.assertRedirects(r, reverse('panel:baholash_fan', args=[self.fan.pk]))
        self.assertEqual(BahoTopshirigi.objects.filter(fan=self.fan).count(), 2)
        self.client.logout()
        for yol in (f'/fan/{self.fm.slug}/natija/1/',
                    f'/fan/{self.fm.slug}/mavzu/{self.ind.mavzular[0].tartib}/baholash/'):
            sayt = self.client.get(yol)
            for matn in ('Yangilangan kriteriya', 'Sxema tuzing', 'https://example.com/video', 'Topshiriq fayli'):
                self.assertContains(sayt, matn)
            self.assertNotContains(sayt, self.url)          # mehmonga tahrirlash tugmasi ko'rinmaydi

    def test_maydonlar_boshatilsa_topshiriq_ochadi(self):
        self.client.post(self.url, self.maydonlar(**{'b3-topshiriq': 'Vaqtinchalik'}))
        self.assertEqual(BahoTopshirigi.objects.count(), 1)
        self.client.post(self.url, self.maydonlar())
        self.assertEqual(BahoTopshirigi.objects.count(), 0)

    def test_xavfli_fayl_va_havola_rad_etiladi(self):
        for yomon in ({'b5-havola': 'javascript:alert(1)'}, {'b5-havola': 'ftp://example.com/x'},
                      {'b5-fayl': SimpleUploadedFile('x.html', b'<script>')}):
            self.assertEqual(self.client.post(self.url, self.maydonlar(**yomon)).status_code, 200)
        self.assertEqual(BahoTopshirigi.objects.count(), 0)

    def test_modulli_fan_kriteriyasi_tahrirlanadi(self):
        modul = Modul.joriy() or Modul.objects.create(modul_nomi='Kompyuter tizimlari')
        natija = OqitishNatijasi.objects.create(modul=modul, raqami=9, matni='Natija')
        ind = BaholashIndikatori.objects.create(natija=natija, kodi='9.1', matni='Indikator')
        fan = KasbFani.objects.get(modul_ulangan=True)
        url = reverse('panel:baholash_indikator', args=[fan.pk, str(ind.pk)])
        self.client.post(url, {'b5-kriteriya': 'Mukammal bajaradi', 'b2-kriteriya': 'Bajara olmaydi'})
        self.assertEqual(sorted(ind.kriteriyalar.values_list('baho', flat=True)), [2, 5])
        self.client.post(url, {'b5-kriteriya': 'Mukammal bajaradi'})
        self.assertEqual(list(ind.kriteriyalar.values_list('baho', flat=True)), [5])

    def test_talaba_ozgartira_olmaydi(self):
        self.client.force_login(User.objects.create_user('talaba1', password='x-Parol-123'))
        self.client.post(self.url, self.maydonlar(**{'b5-topshiriq': 'x'}))
        self.assertEqual(BahoTopshirigi.objects.count(), 0)

    def test_tepada_turgan_fan_yoziladi(self):
        def sarlavha(nom):
            html = self.client.get(reverse(nom)).content.decode()
            return html.split('class="pf-title">')[1].split('</h1>')[0]

        self.assertNotIn('Kompyuter tizimlari', sarlavha('panel:javoblar'))     # fan tanlanmagan
        self.client.get(reverse('panel:baholash_fan', args=[self.fan.pk]))
        for nom in ('panel:javoblar', 'panel:talabalar', 'panel:bosh', 'panel:resurslar'):
            self.assertIn(self.fan.nom, sarlavha(nom), nom)
        self.assertIn('Kompyuter tizimlari', sarlavha('panel:mavzular'))          # modul sahifasi

    def test_mavzuga_bitta_topshiriq_modulli_fan(self):
        from courses.models import AmaliyMashq, Mavzu
        modul = Modul.joriy() or Modul.objects.create(modul_nomi='Kompyuter tizimlari')
        natija = OqitishNatijasi.objects.create(modul=modul, raqami=9, matni='Natija')
        ind = BaholashIndikatori.objects.create(natija=natija, kodi='9.1', matni='Indikator')
        mavzu = Mavzu.objects.create(indikator=ind, tartib=900, nomi='Sinov mavzusi')
        fan = KasbFani.objects.get(modul_ulangan=True)
        url = reverse('panel:topshiriq_mavzu', args=[fan.pk, str(mavzu.pk)])
        self.assertContains(self.client.get(reverse('panel:bosh')), url)
        self.client.post(url, {})                                   # bo'sh — qabul qilinmaydi
        self.assertFalse(AmaliyMashq.objects.exists())
        r = self.client.post(url, {'fayl': SimpleUploadedFile('t.pdf', b'%PDF-1.4')})
        self.assertRedirects(r, url)
        self.client.post(url, {'havola': 'https://example.com/a'})  # ikkinchi saqlash — o'sha topshiriq
        mashq = AmaliyMashq.objects.get()
        self.assertTrue(mashq.fayl)
        self.assertEqual((mashq.turi, mashq.mavzu, mashq.havola), ('amaliy', mavzu, 'https://example.com/a'))
        self.client.post(reverse('panel:mavzu_topshirigini_ochirish', args=[fan.pk, str(mavzu.pk)]))
        self.assertFalse(AmaliyMashq.objects.exists())

    def test_mavzuga_bitta_topshiriq_modulsiz_fan(self):
        mavzu = self.fm.mavzular[0]
        url = reverse('panel:topshiriq_mavzu', args=[self.fan.pk, mavzu.kalit])
        daraxt = self.client.get(reverse('panel:bosh'), {'fan': self.fan.pk})
        self.assertContains(daraxt, url)
        self.assertEqual(daraxt.context['kurs_fani'], self.fan)     # tepada tanlangan fan yoziladi
        for yomon in ({'havola': 'javascript:alert(1)'}, {'fayl': SimpleUploadedFile('x.html', b'<script>')}):
            self.assertEqual(self.client.post(url, yomon).status_code, 200)
        self.assertFalse(FanResursi.objects.exists())
        self.client.post(url, {'fayl': SimpleUploadedFile('t.pdf', b'%PDF-1.4'), 'havola': 'https://example.com/a'})
        self.client.post(url, {'fayl': SimpleUploadedFile('y.pdf', b'%PDF-1.4'), 'havola': 'https://example.com/b'})
        self.assertEqual(FanResursi.objects.count(), 2)             # bitta fayl va bitta havola
        self.client.logout()
        sayt = self.client.get(f'/fan/{self.fm.slug}/mavzu/{mavzu.tartib}/')
        self.assertContains(sayt, 'https://example.com/b')
        self.client.force_login(User.objects.get(username='bosh'))
        self.client.post(reverse('panel:mavzu_topshirigini_ochirish', args=[self.fan.pk, mavzu.kalit]))
        self.assertFalse(FanResursi.objects.exists())
