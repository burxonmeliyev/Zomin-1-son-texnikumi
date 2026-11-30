from datetime import timedelta

from django.contrib.auth import get_user_model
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
