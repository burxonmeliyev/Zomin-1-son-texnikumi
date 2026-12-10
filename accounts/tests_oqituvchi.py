"""O'qituvchiga yo'nalish va guruh biriktirish: ro'yxatdan o'tishda va super admin panelida."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from akademik.models import Guruh, Yonalish

from .tests import PAROL, royxat_malumoti


class OqituvchiBiriktirishTest(TestCase):
    def setUp(self):
        self.y = Yonalish.objects.get(kodi='30610403')
        self.boshqa = Yonalish.objects.create(nomi="Boshqa yo'nalish")
        self.g = Guruh.objects.create(nomi='KT-21', yonalish=self.y)
        self.g2 = Guruh.objects.create(nomi='BQ-11', yonalish=self.boshqa)

    def royxat(self, **kw):
        return self.client.post(reverse('accounts:royxat'), royxat_malumoti('oqituvchi', **kw))

    def test_royxatda_yonalish_va_guruh_biriktiriladi(self):
        self.assertContains(self.client.get(reverse('accounts:royxat')), 'name="oqituvchi_guruhlari"')
        self.assertEqual(self.royxat(oqituvchi_yonalishlar=[self.y.pk], oqituvchi_guruhlari=[self.g.pk]).status_code, 302)
        u = User.objects.get(username='oqituvchi_1')
        self.assertEqual((list(u.yonalishlar.all()), list(u.oqitadigan_guruhlar.all())), ([self.y], [self.g]))

    def test_royxatda_yonalish_va_guruh_majburiy(self):
        for kw, maydon in (({'oqituvchi_yonalishlar': []}, 'oqituvchi_yonalishlar'),
                           ({'oqituvchi_yonalishlar': [self.y.pk]}, 'oqituvchi_guruhlari'),
                           ({'oqituvchi_yonalishlar': [self.y.pk], 'oqituvchi_guruhlari': [self.g2.pk]},
                            'oqituvchi_guruhlari')):
            r = self.royxat(**kw)
            self.assertIn(maydon, r.context['form'].errors, kw)
        self.assertFalse(User.objects.filter(username='oqituvchi_1').exists())

    def test_guruhi_yoq_yonalishda_guruh_talab_qilinmaydi(self):
        self.g.delete()
        self.assertEqual(self.royxat(oqituvchi_yonalishlar=[self.y.pk]).status_code, 302)

    def test_superadmin_biriktiradi_va_ozgartiradi(self):
        self.client.force_login(User.objects.create_superuser('boss', 'b@e.uz', PAROL))
        data = {'rol': 'oqituvchi', 'last_name': 'Ustoz', 'first_name': 'Bir', 'username': 'ustoz',
                'parol1': PAROL, 'parol2': PAROL, 'is_active': 'on', 'tasdiqlangan': 'on',
                'oqituvchi_yonalishlar': [self.y.pk], 'oqituvchi_guruhlari': [self.g2.pk]}
        self.assertEqual(self.client.post(reverse('superadmin:foydalanuvchi_yangi'), data).status_code, 302)
        u = User.objects.get(username='ustoz')
        self.assertEqual(set(u.yonalishlar.all()), {self.y, self.boshqa})       # guruh yo'nalishi ham qo'shiladi
        self.assertEqual(list(u.oqitadigan_guruhlar.all()), [self.g2])

        url = reverse('superadmin:foydalanuvchi', args=[u.pk])
        self.assertEqual(self.client.get(url).context['form']['oqituvchi_guruhlari'].value(), [self.g2.pk])
        data.update({'parol1': '', 'parol2': '', 'oqituvchi_yonalishlar': [self.y.pk], 'oqituvchi_guruhlari': []})
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual((list(u.yonalishlar.all()), list(u.oqitadigan_guruhlar.all())), ([self.y], []))
