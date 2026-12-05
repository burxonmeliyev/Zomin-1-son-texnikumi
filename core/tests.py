from datetime import timedelta

from django.contrib.auth import get_user_model
from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from superadmin.models import AdminRuxsati

from .models import BlogPost

User = get_user_model()


class BlogTest(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser('boss', 'b@x.uz', 'parol12345')
        self.admin = User.objects.create_user('admin1', password='parol12345')
        AdminRuxsati.objects.create(user=self.admin, ruxsatlar=['blog'])
        self.kontentchi = User.objects.create_user('admin2', password='parol12345')
        AdminRuxsati.objects.create(user=self.kontentchi, ruxsatlar=['kontent'])
        self.oddiy = User.objects.create_user('talaba', password='parol12345')

    def _post(self, **kw):
        d = {'sarlavha': "Yangi o'quv yili", 'matn': '<p>Salom</p>'}
        d.update(kw)
        return BlogPost.objects.create(**d)

    def test_slug_va_tozalash(self):
        a = self._post(matn='<p>ok</p><script>alert(1)</script>')
        b = self._post()
        self.assertEqual(a.slug, 'yangi-oquv-yili')
        self.assertEqual(b.slug, 'yangi-oquv-yili-2')
        self.assertNotIn('script', a.matn)

    def test_bosh_sahifada_faqat_chop_etilganlar(self):
        self._post(sarlavha="Ko'rinadigan post")
        self._post(sarlavha="Qoralama post", holati='qoralama')
        self._post(sarlavha="Kelajakdagi post", chop_sanasi=timezone.now() + timedelta(days=2))
        r = self.client.get(reverse('core:home'))
        self.assertContains(r, "Ko&#x27;rinadigan post")
        self.assertNotContains(r, "Qoralama post")
        self.assertNotContains(r, "Kelajakdagi post")
        self.assertNotContains(r, 'Yangi post')       # mehmon uchun tugma yo'q

    def test_qoralama_faqat_boshqaruvchiga(self):
        p = self._post(holati='qoralama')
        self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 200)

    def test_blog_ruxsatli_admin_qosha_oladi(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('superadmin:kontent_yangi', args=['blog']), {
            'sarlavha': 'Admin posti', 'matn': '<p>Matn</p>', 'holati': 'chop', 'qisqacha': '',
        })
        self.assertEqual(r.status_code, 302)
        p = BlogPost.objects.get(sarlavha='Admin posti')
        self.assertEqual(p.muallif, self.admin)
        self.assertEqual(self.client.post(reverse('superadmin:kontent_ochirish', args=['blog', p.pk])).status_code, 302)
        self.assertFalse(BlogPost.objects.exists())

    def test_blog_ruxsati_bilan_boshqa_kontent_yopiq(self):
        self.client.force_login(self.admin)
        self.client.get(reverse('superadmin:kontent', args=['mavzular']))
        r = self.client.post(reverse('superadmin:kontent_yangi', args=['adabiyotlar']), {'matn': 'x'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.url, reverse('superadmin:bosh'))

    def test_ruxsatsiz_admin_va_oddiy_foydalanuvchi(self):
        url = reverse('superadmin:kontent_yangi', args=['blog'])
        for u in (self.kontentchi, self.oddiy):
            self.client.force_login(u)
            self.client.post(url, {'sarlavha': 'X', 'matn': 'y', 'holati': 'chop'})
        self.assertFalse(BlogPost.objects.exists())

    def test_superadmin(self):
        self.client.force_login(self.superadmin)
        self.assertEqual(self.client.get(reverse('superadmin:kontent', args=['blog'])).status_code, 200)
        r = self.client.post(reverse('superadmin:kontent_yangi', args=['blog']),
                             {'sarlavha': 'Boss posti', 'matn': 'Matn', 'holati': 'chop'})
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get(reverse('core:blog')), 'Boss posti')
        self.assertContains(self.client.get(reverse('core:home')), 'Yangi post')


class OqituvchilarSlaydShouTest(TestCase):
    """Bosh sahifadagi o'qituvchilar slayd-shousi va ularni panelda qo'shish."""

    def setUp(self):
        import shutil
        import tempfile

        from django.test import override_settings
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        sozlama = override_settings(MEDIA_ROOT=self.media)
        sozlama.enable()
        self.addCleanup(sozlama.disable)
        self.boss = User.objects.create_superuser('boss', 'b@x.uz', 'parol12345')

    def _rasm(self):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        b = BytesIO()
        Image.new('RGB', (20, 20), '#2563EB').save(b, 'PNG')
        return SimpleUploadedFile('ustoz.png', b.getvalue(), content_type='image/png')

    def test_superadmin_qoshadi_va_bosh_sahifada_korinadi(self):
        from .models import Oqituvchi

        self.client.force_login(self.boss)
        r = self.client.post('/superadmin/kontent/oqituvchilar/yangi/', {
            'fish': "Karimov Jasur", 'lavozim': "Kompyuter tizimlari o'qituvchisi", 'rasm': self._rasm(),
            'fan': "Kompyuter tizimlari", 'tajriba': 7, 'tartib': 1, 'faol': 'on',
        })
        self.assertRedirects(r, '/superadmin/kontent/oqituvchilar/')
        o = Oqituvchi.objects.get()
        self.assertTrue(o.rasm.name.startswith('oqituvchilar/'))
        Oqituvchi.objects.create(fish="Yashirin Ustoz", lavozim="Usta", faol=False)

        self.client.logout()
        r = self.client.get('/')
        self.assertContains(r, 'id="oqituvchilar"')
        self.assertContains(r, "Karimov Jasur")
        self.assertContains(r, "Kompyuter tizimlari o&#x27;qituvchisi")
        self.assertContains(r, o.rasm.url)
        self.assertContains(r, 'js/slayd.js')
        self.assertNotContains(r, "Yashirin Ustoz")
        self.assertNotContains(r, "O'qituvchi qo'shish")

        # O'chirilsa — rasm fayli ham diskdan o'chadi
        from django.core.files.storage import default_storage
        nom = o.rasm.name
        self.client.force_login(self.boss)
        self.client.post(f'/superadmin/kontent/oqituvchilar/{o.pk}/ochirish/')
        self.assertFalse(Oqituvchi.objects.filter(pk=o.pk).exists())
        self.assertFalse(default_storage.exists(nom))

    def test_oqituvchisiz_bosh_sahifada_bosh_kartochkalar(self):
        r = self.client.get('/')
        self.assertContains(r, 'id="oqituvchilar"')
        self.assertContains(r, "Tez orada")

    def test_bosh_bannerda_muassasa_nomi_va_rasm(self):
        r = self.client.get('/')
        self.assertContains(r, 'class="bosh-hero"')
        self.assertContains(r, 'img/hero-talim.svg')

    def test_boshqaruvchiga_oqituvchi_qoshish_tugmasi(self):
        self.client.force_login(self.boss)
        r = self.client.get('/')
        self.assertContains(r, '/superadmin/kontent/oqituvchilar/yangi/')

    def test_admin_faqat_ruxsat_bilan(self):
        from .models import Oqituvchi

        ruxsatli = User.objects.create_user('adm1', password='parol12345')
        AdminRuxsati.objects.create(user=ruxsatli, ruxsatlar=['oqituvchilar'])
        ruxsatsiz = User.objects.create_user('adm2', password='parol12345')
        AdminRuxsati.objects.create(user=ruxsatsiz, ruxsatlar=['blog'])
        malumot = {'fish': "Aliyev Bobur", 'lavozim': "Katta o'qituvchi", 'tartib': 2, 'faol': 'on'}

        self.client.force_login(ruxsatsiz)
        self.assertRedirects(self.client.get('/superadmin/kontent/oqituvchilar/'), '/superadmin/')
        self.client.post('/superadmin/kontent/oqituvchilar/yangi/', malumot)
        self.assertFalse(Oqituvchi.objects.exists())

        self.client.force_login(ruxsatli)
        self.assertEqual(self.client.get('/superadmin/kontent/oqituvchilar/').status_code, 200)
        self.client.post('/superadmin/kontent/oqituvchilar/yangi/', malumot)
        self.assertEqual(Oqituvchi.objects.get().bosh_harflar, 'AB')
        self.assertContains(self.client.get('/'), '/superadmin/kontent/oqituvchilar/yangi/')


class TilTest(TestCase):
    """Sayt tillari: o'zbekcha (standart), ruscha, inglizcha."""

    def test_standart_ozbekcha_brauzer_tili_hisobga_olinmaydi(self):
        r = self.client.get(reverse('core:home'), HTTP_ACCEPT_LANGUAGE='ru')
        self.assertContains(r, '<html lang="uz"')
        self.assertContains(r, 'Bosh sahifa')

    def test_navbarda_til_tanlagich(self):
        r = self.client.get(reverse('core:home'))
        self.assertContains(r, 'action="/til/setlang/"')
        for kod in ('uz', 'ru', 'en'):
            self.assertContains(r, f'name="language" value="{kod}"')

    def test_til_almashtirish(self):
        for kod, matn in (('en', 'Home'), ('ru', 'Главная')):
            r = self.client.post('/til/setlang/', {'language': kod, 'next': '/blog/'})
            self.assertRedirects(r, '/blog/', fetch_redirect_response=False)
            self.assertEqual(self.client.cookies['til'].value, kod)
            sahifa = self.client.get('/blog/')
            self.assertContains(sahifa, f'<html lang="{kod}"')
            self.assertContains(sahifa, matn)

    def test_til_parametri_va_hreflang(self):
        r = self.client.get(reverse('core:home') + '?til=en')
        self.assertContains(r, '<html lang="en"')
        self.assertContains(r, 'hreflang="ru"')
        self.assertContains(r, 'All rights reserved.')

    def test_python_xabarlari_tarjima_qilinadi(self):
        from django.utils import translation
        from courses.models import Mavzu
        with translation.override('ru'):
            self.assertEqual(str(Mavzu.MashgulotTuri.NAZARIY.label), 'Теоретическое')
        with translation.override('en'):
            self.assertEqual(str(Mavzu.MashgulotTuri.NAZARIY.label), 'Theoretical')


class BoshlangichMalumotTest(TestCase):
    """data/boshlangich_malumot.json toza bazaga yuklanadi va shaxsiy ma'lumot saqlamaydi."""

    FAYL = settings.BASE_DIR / 'data' / 'boshlangich_malumot.json'

    def test_yuklanadi(self):
        from django.core.management import call_command
        from courses.models import Mavzu
        call_command('loaddata', str(self.FAYL), verbosity=0)
        self.assertGreater(Mavzu.objects.count(), 0)

    def test_shaxsiy_malumot_yoq(self):
        import re
        matn = self.FAYL.read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'@gmail|\+998|pbkdf2|"password"', matn))
