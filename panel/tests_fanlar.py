from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import KasbFani


class OqituvchiFanlarTest(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser('bosh', password='x-Parol-123'))

    def test_royxatda_barcha_fanlar_chiqadi(self):
        r = self.client.get(reverse('panel:fanlar'))
        for fan in KasbFani.objects.all():
            self.assertContains(r, reverse('panel:fan_ochirish', args=[fan.pk]))

    def test_qoshish_tahrirlash_ochirish(self):
        maydonlar = {'nom': 'Sinov fani', 'soat': 30, 'tartib': 10, 'faol': 'on'}
        r = self.client.post(reverse('panel:fan_yangi'), maydonlar)
        fan = KasbFani.objects.get(nom='Sinov fani')
        self.assertRedirects(r, reverse('panel:tarkib', args=[fan.pk]))
        self.client.post(reverse('panel:fan', args=[fan.pk]), {**maydonlar, 'soat': 44})
        fan.refresh_from_db()
        self.assertEqual(fan.soat, 44)
        self.assertContains(self.client.get(reverse('panel:fan_ochirish', args=[fan.pk])), 'Sinov fani')
        self.assertTrue(KasbFani.objects.filter(pk=fan.pk).exists())     # GET o'chirmaydi
        self.client.post(reverse('panel:fan_ochirish', args=[fan.pk]))
        self.assertFalse(KasbFani.objects.filter(pk=fan.pk).exists())

    def test_tahrirlash_panel_malumotini_saqlaydi(self):
        fan = KasbFani.objects.get(nom='Elektrotexnika va elektronika')
        panel = fan.panel
        self.client.post(reverse('panel:fan', args=[fan.pk]),
                         {'nom': fan.nom, 'soat': fan.soat, 'tartib': fan.tartib, 'faol': 'on', 'tavsif': fan.tavsif})
        fan.refresh_from_db()
        self.assertEqual(fan.panel, panel)

    def test_talaba_kira_olmaydi(self):
        self.client.force_login(User.objects.create_user('talaba1', password='x-Parol-123'))
        fan = KasbFani.objects.first()
        self.client.post(reverse('panel:fan_ochirish', args=[fan.pk]))
        self.assertTrue(KasbFani.objects.filter(pk=fan.pk).exists())

    def test_admin_fanlar_sahifasi_toqqizta_fanni_korsatadi(self):
        r = self.client.get('/superadmin/kontent/fanlar/', follow=True)
        for fan in KasbFani.objects.all():
            self.assertContains(r, reverse('superadmin:kontent_ochirish', args=['kasb_fanlari', fan.pk]))
