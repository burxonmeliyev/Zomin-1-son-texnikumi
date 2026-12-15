"""Resurslar markazi: yo'nalish → fan → natija → indikator → resurslar (ko'rish va yuklash)."""

import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Profil
from akademik.models import Yonalish
from courses.models import BaholashIndikatori, Material, Mavzu, Modul, OqitishNatijasi

from .models import FanResursi, KasbFani

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class ResurslarMarkaziTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        cls.y = Yonalish.objects.create(nomi="Sinov yo'nalishi")
        cls.boshqa = Yonalish.objects.create(nomi="Boshqa yo'nalish")
        cls.fan = KasbFani.objects.create(yonalish=cls.y, nom="Sinov fani", soat=10, panel={
            'natijalar': [{'id': 'n1', 'raqam': 1, 'nom': "Birinchi natija"},
                          {'id': 'n2', 'raqam': 2, 'nom': "Indikatorsiz natija"}],
            'indikatorlar': [{'id': 'i1', 'natija': 'n1', 'matn': "Birinchi indikator"}],
            'mavzular': [{'id': 'm1', 'nom': "Nazariy: Birinchi dars", 'soat': 2, 'natija': 'n1'}],
        })
        cls.oqituvchi = User.objects.create_superuser('boss', 'b@example.com', 'parol12345!')

    def _url(self, nom, *args):
        return reverse(nom, args=args)

    def test_zanjir_korish(self):
        for url, matn in [
            (self._url('core:resurslar'), "Sinov yo&#x27;nalishi"),
            (self._url('core:resurs_yonalish', self.y.pk), "Sinov fani"),
            (self._url('core:resurs_fan', self.fan.pk), "Birinchi natija"),
            (self._url('core:resurs_natija', self.fan.pk, 1), "Birinchi indikator"),
            (self._url('core:resurs_natija', self.fan.pk, 2), "natija-2"),
            (self._url('core:resurs_indikator', self.fan.pk, 'i1'), "talim-texnologiyalari"),
            (self._url('core:resurs_indikator', self.fan.pk, 'natija-2'), "talim-texnologiyalari"),
        ]:
            r = self.client.get(url)
            self.assertContains(r, matn, msg_prefix=url)

    def test_notogri_kalit_va_yopiq_fan_404(self):
        self.assertEqual(self.client.get(self._url('core:resurs_indikator', self.fan.pk, 'yoq')).status_code, 404)
        self.fan.faol = False
        self.fan.save()
        self.assertEqual(self.client.get(self._url('core:resurs_fan', self.fan.pk)).status_code, 404)

    def test_mehmon_yuklay_olmaydi(self):
        url = self._url('panel:resurs_indikator', self.fan.pk, 'i1')
        r = self.client.post(url, {'bolim': 'media', 'havolalar': 'https://example.com'})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(FanResursi.objects.exists())

    def test_yuklash_korinish_ochirish(self):
        self.client.force_login(self.oqituvchi)
        url = self._url('panel:resurs_indikator', self.fan.pk, 'i1')
        self.client.post(url, {
            'bolim': 'media', 'havolalar': "Dars videosi | https://example.com/v",
            'fayllar': [SimpleUploadedFile('sxema_1.pdf', b'%PDF-1.4'), SimpleUploadedFile('zarar.exe', b'x')],
        })
        self.assertEqual(sorted(FanResursi.objects.values_list('sarlavha', flat=True)), ["Dars videosi", "sxema 1"])
        self.client.logout()
        r = self.client.get(self._url('core:resurs_indikator', self.fan.pk, 'i1') + '?bolim=media')
        self.assertContains(r, "Dars videosi")
        self.assertNotContains(r, 'name="obyekt"')

        self.client.force_login(self.oqituvchi)
        pdf = FanResursi.objects.get(sarlavha="sxema 1")
        yol, ombor = pdf.fayl.name, pdf.fayl.storage
        self.client.post(url, {'bolim': 'media', 'amal': 'ochirish', 'obyekt': str(pdf.pk)})
        self.assertFalse(FanResursi.objects.filter(pk=pdf.pk).exists())
        self.assertFalse(ombor.exists(yol))

    def test_begona_yonalish_oqituvchiga_yopiq(self):
        u = User.objects.create_user('ustoz', password='parol12345!')
        Profil.objects.update_or_create(user=u, defaults={'rol': Profil.Rol.OQITUVCHI, 'tasdiqlangan': True})
        self.boshqa.oqituvchilar.add(u)
        self.client.force_login(u)
        self.assertEqual(self.client.get(self._url('panel:resurs_fan', self.fan.pk)).status_code, 404)
        self.assertEqual(self.client.get(self._url('panel:resurs_yonalish', self.y.pk)).status_code, 404)

    def test_oqituvchi_zanjiri(self):
        self.client.force_login(self.oqituvchi)
        for url in [self._url('panel:resurslar'), self._url('panel:resurs_yonalish', self.y.pk),
                    self._url('panel:resurs_fan', self.fan.pk), self._url('panel:resurs_natija', self.fan.pk, 1),
                    self._url('panel:resurs_indikator', self.fan.pk, 'i1') + '?bolim=baholash']:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_modul_fanida_mavzu_resurslari_ham_chiqadi(self):
        fan = KasbFani.objects.filter(modul_ulangan=True).first()
        natija, _ = OqitishNatijasi.objects.get_or_create(modul=Modul.joriy() or Modul.objects.create(modul_nomi='M'), raqami=9, defaults={'matni': "N"})
        ind = BaholashIndikatori.objects.create(natija=natija, kodi='9.1', matni="Indikator")
        mavzu = Mavzu.objects.create(indikator=ind, tartib=999, nomi="Sinov mavzusi")
        material = Material.objects.create(mavzu=mavzu, turi='video', sarlavha="Mavzu videosi",
                                           havola='https://example.com/m')
        fan.faol, fan.yonalish = True, self.y
        fan.save()
        r = self.client.get(self._url('core:resurs_indikator', fan.pk, material.mavzu.indikator_id) + '?bolim=media')
        self.assertContains(r, material.sarlavha)

    def test_dars_sahifasidan_yuklash_va_sayt_ichida_korish(self):
        from core.fan_xizmat import fan_slugi
        dars_url = reverse('core:fan_mavzu', args=[fan_slugi(self.fan), 1])
        yuklash_url = self._url('panel:resurs_indikator', self.fan.pk, 'mavzu-m1')

        self.assertNotContains(self.client.get(dars_url), yuklash_url)       # mehmonga tugma yo'q
        self.client.force_login(self.oqituvchi)
        self.assertContains(self.client.get(dars_url), f'{yuklash_url}?bolim=media')
        self.assertContains(self.client.get(yuklash_url + '?bolim=media'), dars_url)   # «Dars sahifasida ko'rish»

        self.client.post(yuklash_url, {'bolim': 'media', 'havolalar': (
            "Video | https://example.com/dars.mp4\nSahifa | https://example.com/maqola\n"
            "Vimeo | https://vimeo.com/123456\nIchki | https://localhost/kirish/")})
        self.assertEqual(FanResursi.objects.filter(indikator='mavzu-m1').count(), 4)
        self.client.logout()
        r = self.client.get(dars_url)
        self.assertContains(r, '<video controls preload="metadata" src="https://example.com/dars.mp4">', html=False)
        self.assertContains(r, 'src="https://example.com/maqola"')
        self.assertContains(r, 'data-tola-och')                             # «To'liq ekran» tugmasi
        self.assertContains(r, 'data-tola-chiq')
        self.assertContains(r, 'https://player.vimeo.com/video/123456')
        self.assertNotContains(r, 'src="https://localhost/kirish/"')        # o'z sayti oynaga olinmaydi
        self.assertNotContains(r, 'allow-forms')
        self.assertIn("frame-src 'self' https:", r['Content-Security-Policy'])
        r = self.client.get(reverse('core:fan_mavzu_bolim', args=[fan_slugi(self.fan), 1, 'media']))
        self.assertContains(r, 'https://example.com/dars.mp4')

    def test_html_dars_sahifasi_sandboxda_ochiladi(self):
        from django.http import HttpResponse
        from django.test import RequestFactory

        from core.fan_xizmat import fan_slugi
        from core.xavfsizlik import XavfsizlikSarlavhalariMiddleware

        self.client.force_login(self.oqituvchi)
        self.client.post(self._url('panel:resurs_indikator', self.fan.pk, 'i1'), {
            'bolim': 'baholash', 'fayllar': SimpleUploadedFile('interaktiv_test.html', b'<script>1</script>')})
        r = FanResursi.objects.get(bolim='baholash')
        self.client.logout()
        sahifa = self.client.get(reverse('core:fan_mavzu', args=[fan_slugi(self.fan), 1]))
        self.assertContains(sahifa, f'<iframe src="{r.fayl.url}"')
        self.assertContains(sahifa, 'sandbox="allow-scripts allow-popups allow-modals"')

        # Fayl to'g'ridan-to'g'ri ochilsa ham sayt manbasidan ajratilgan (allow-same-origin yo'q)
        mw = XavfsizlikSarlavhalariMiddleware(lambda req: HttpResponse('<p>x</p>', content_type='text/html'))
        csp = mw(RequestFactory().get(r.fayl.url))['Content-Security-Policy']
        self.assertIn('sandbox allow-scripts', csp)
        self.assertNotIn('allow-same-origin', csp)
        self.assertNotIn('allow-forms', csp)
        self.assertIn("form-action 'none'", csp)

    def test_modulli_fan_darsida_yuklash_tugmasi(self):
        fan = KasbFani.objects.filter(modul_ulangan=True).first() or KasbFani.objects.create(
            nom="Modul fani", soat=10, modul_ulangan=True)
        fan.faol, fan.yonalish = True, self.y
        fan.save()
        natija, _ = OqitishNatijasi.objects.get_or_create(
            modul=Modul.joriy() or Modul.objects.create(modul_nomi='M'), raqami=9, defaults={'matni': "N"})
        mavzu = Mavzu.objects.create(indikator=BaholashIndikatori.objects.create(natija=natija, kodi='9.1', matni="I"),
                                     tartib=998, nomi="Modul darsi")
        yuklash = reverse('panel:resurs_bolim', args=[mavzu.pk, 'media'])
        self.assertNotContains(self.client.get(mavzu.get_absolute_url()), yuklash)
        self.client.force_login(self.oqituvchi)
        self.assertContains(self.client.get(mavzu.get_absolute_url()), yuklash)
        self.assertContains(self.client.get(reverse('courses:mavzu_bolim', args=[mavzu.slug, 'media'])), yuklash)
