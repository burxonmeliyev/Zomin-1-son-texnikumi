"""Xavfsizlik testlari: sarlavhalar, CSP, kirish cheklovi, ruxsatlar, redirect, fayllar."""

import re

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from accounts.models import Profil
from core.xavfsizlik import xavfsiz_yol

User = get_user_model()
LOCMEM = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'xavfsizlik-test'}}


@override_settings(CACHES=LOCMEM)
class SarlavhalarTest(TestCase):
    def test_xavfsizlik_sarlavhalari(self):
        r = self.client.get(reverse('core:home'))
        csp = r.headers['Content-Security-Policy']
        self.assertIn("script-src 'self' 'nonce-", csp)
        self.assertIn("object-src 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertNotIn("'unsafe-eval'", csp)
        self.assertEqual(r.headers['X-Frame-Options'], 'DENY')
        self.assertEqual(r.headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(r.headers['Referrer-Policy'], 'strict-origin-when-cross-origin')
        self.assertIn('camera=()', r.headers['Permissions-Policy'])
        self.assertEqual(r.headers['Cross-Origin-Opener-Policy'], 'same-origin')

    def test_inline_skriptlar_nonce_bilan(self):
        r = self.client.get(reverse('core:home'))
        nonce = re.search(r"'nonce-([^']+)'", r.headers['Content-Security-Policy']).group(1)
        html = r.content.decode()
        for teg in re.findall(r'<script\b[^>]*>', html):
            if 'src=' not in teg:
                self.assertIn(f'nonce="{nonce}"', teg)

    def test_nonce_har_sorovda_yangi(self):
        a = self.client.get('/').headers['Content-Security-Policy']
        b = self.client.get('/').headers['Content-Security-Policy']
        self.assertNotEqual(a, b)

    def test_inline_hodisa_atributlari_yoq(self):
        for url in ('/', '/blog/', '/dastur/', reverse('accounts:kirish'), reverse('accounts:royxat')):
            html = self.client.get(url).content.decode()
            self.assertIsNone(re.search(r'\son(click|submit|change|load|error|input)\s*=', html), url)

    def test_kirgan_foydalanuvchi_sahifasi_keshlanmaydi(self):
        u = User.objects.create_user('t1', password='Kuchli-parol-123')
        self.client.force_login(u)
        r = self.client.get(reverse('accounts:kabinet'))
        self.assertIn('no-store', r.headers.get('Cache-Control', ''))

    def test_talaba_javob_fayllari_toglridan_ochilmaydi(self):
        self.assertEqual(self.client.get('/media/topshiriqlar/1/abc/hisobot.pdf').status_code, 404)

    def test_robots_txt(self):
        r = self.client.get('/robots.txt')
        self.assertContains(r, 'Disallow: /superadmin/')
        self.assertContains(r, 'Disallow: /media/topshiriqlar/')


class RedirectTest(TestCase):
    def test_tashqi_manzilga_qaytarilmaydi(self):
        req = RequestFactory().get('/')
        for yomon in ('//evil.com', '/\\evil.com', 'https://evil.com/x', '\\\\evil.com', 'javascript:alert(1)'):
            self.assertEqual(xavfsiz_yol(req, yomon, '/xavfsiz/'), '/xavfsiz/', yomon)
        self.assertEqual(xavfsiz_yol(req, '/kabinet/?a=1', '/x/'), '/kabinet/?a=1')


@override_settings(CACHES=LOCMEM)
class KirishCheklovTest(TestCase):
    def setUp(self):
        cache.clear()
        self.u = User.objects.create_user('ali', password='Kuchli-parol-123')
        Profil.objects.filter(user=self.u).update(rol=Profil.Rol.TALABA)
        self.url = reverse('accounts:kirish')

    def _kir(self, parol):
        return self.client.post(self.url, {'username': 'ali', 'password': parol, 'rol': 'talaba'})

    def test_besh_xatodan_keyin_blok(self):
        for _ in range(5):
            self.assertEqual(self._kir('notogri').status_code, 200)
        r = self._kir('Kuchli-parol-123')            # to'g'ri parol ham blok paytida qabul qilinmaydi
        self.assertContains(r, 'Juda ko')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_togri_kirish_ishlaydi_va_sanagich_tozalanadi(self):
        for _ in range(3):
            self._kir('notogri')
        r = self._kir('Kuchli-parol-123')
        self.assertEqual(r.status_code, 302)
        self.assertIn('_auth_user_id', self.client.session)

    @override_settings(XAVFSIZLIK={'ROYXAT_IP_SOAT': 0})
    def test_royxat_cheklovi(self):
        r = self.client.post(reverse('accounts:royxat'), {'username': 'yangi'})
        self.assertEqual(r.status_code, 429)


@override_settings(CACHES=LOCMEM)
class RuxsatlarTest(TestCase):
    """Himoyalangan bo'limlarga mehmon va talaba kira olmasligi."""

    HIMOYALANGAN = [
        '/kabinet/', '/kabinet/profil/', '/kabinet/parol/',
        '/oqituvchi/', '/oqituvchi/pasport/', '/oqituvchi/mavzular/', '/oqituvchi/mavzu/yangi/',
        '/oqituvchi/javoblar/', '/oqituvchi/talabalar/', '/oqituvchi/import/', '/oqituvchi/resurslar/',
        '/talaba/mavzular/', '/talaba/testlar/', '/talaba/topshiriqlar/', '/talaba/baholarim/',
        '/talaba/javob/1/fayl/',
        '/superadmin/', '/superadmin/foydalanuvchilar/', '/superadmin/foydalanuvchilar/eksport/',
        '/superadmin/kontent/mavzular/', '/superadmin/sozlamalar/', '/superadmin/zaxira/', '/superadmin/jurnal/',
    ]
    FAQAT_XODIM = [u for u in HIMOYALANGAN if u.startswith(('/oqituvchi/', '/superadmin/'))]

    def test_mehmon_kirish_sahifasiga_yuboriladi(self):
        for url in self.HIMOYALANGAN:
            r = self.client.get(url)
            self.assertIn(r.status_code, (302, 404), url)
            if r.status_code == 302:
                self.assertIn(reverse('accounts:kirish'), r.url, url)

    def test_talaba_xodim_bolimlariga_kira_olmaydi(self):
        u = User.objects.create_user('talaba1', password='Kuchli-parol-123')
        Profil.objects.filter(user=u).update(rol=Profil.Rol.TALABA)
        self.client.force_login(u)
        for url in self.FAQAT_XODIM:
            self.assertNotEqual(self.client.get(url).status_code, 200, url)

    def test_ochirish_get_bilan_bajarilmaydi(self):
        """Holat o'zgartiruvchi amallar faqat POST + CSRF bilan."""
        u = User.objects.create_user('talaba2', password='Kuchli-parol-123')
        self.client.force_login(u)
        self.assertNotEqual(self.client.get('/talaba/mavzu/1/organildi/').status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:chiqish')).status_code, 405)

    def test_csrf_himoyasi(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True)
        r = c.post(reverse('accounts:kirish'), {'username': 'x', 'password': 'y', 'rol': 'talaba'})
        self.assertEqual(r.status_code, 403)


class FaylTest(TestCase):
    def test_svg_yuklab_bolmaydi(self):
        from courses.models import Material
        maydon = Material._meta.get_field('fayl')
        svg = SimpleUploadedFile('x.svg', b'<svg onload="alert(1)"/>', content_type='image/svg+xml')
        with self.assertRaises(ValidationError):
            for v in maydon.validators:
                v(svg)
        for v in maydon.validators:
            v(SimpleUploadedFile('x.pdf', b'%PDF-1.4', content_type='application/pdf'))

    def test_html_tozalagich(self):
        from courses.sanitize import html_tozalash
        toza = html_tozalash('<p onclick="x()">a</p><script>alert(1)</script><a href="javascript:alert(1)">b</a>'
                             '<img src=x onerror=alert(1)><iframe src="//e.com"></iframe>')
        for yomon in ('onclick', '<script', 'javascript:', 'onerror', '<iframe'):
            self.assertNotIn(yomon, toza)
