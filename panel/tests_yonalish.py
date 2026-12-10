from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profil
from akademik.models import Yonalish
from core.fan_xizmat import fan_malumoti
from core.models import BahoTopshirigi, KasbFani


def oqituvchi(login):
    u = User.objects.create_user(login, password='x-Parol-123')
    Profil.objects.update_or_create(user=u, defaults={'rol': 'oqituvchi', 'tasdiqlangan': True})
    return User.objects.get(pk=u.pk)


class OqituvchiYonalishTest(TestCase):
    def setUp(self):
        self.y = Yonalish.objects.create(kodi='111', nomi='Sinov yo’nalishi')
        self.boshqa_fan = KasbFani.objects.get(nom='Elektrotexnika va elektronika')   # boshqa yo'nalishniki
        self.u = oqituvchi('ustoz')
        self.y.oqituvchilar.add(self.u)
        self.client.force_login(self.u)

    def tanlash(self):
        self.client.post(reverse('panel:yonalish'), {'yonalish': self.y.pk})

    def test_avval_yonalish_tanlanadi(self):
        self.assertRedirects(self.client.get(reverse('panel:fanlar')), reverse('panel:yonalish'))
        self.assertRedirects(self.client.get(reverse('panel:bosh')), reverse('panel:yonalish'))
        self.assertContains(self.client.get(reverse('panel:yonalish')), 'Sinov yo')
        self.tanlash()
        self.assertEqual(self.client.get(reverse('panel:fanlar')).status_code, 200)

    def test_biriktirilmagan_oqituvchi_fan_qosha_olmaydi(self):
        self.client.force_login(oqituvchi('yangi'))
        self.assertContains(self.client.get(reverse('panel:yonalish')), 'hali yo')
        self.client.post(reverse('panel:fan_yangi'), {'yonalish': self.y.pk, 'nom': 'X', 'soat': 1, 'tartib': 1})
        self.assertFalse(KasbFani.objects.filter(nom='X').exists())

    def test_begona_yonalish_faniga_kira_olmaydi(self):
        self.tanlash()
        pk = self.boshqa_fan.pk
        for url in (reverse('panel:fan', args=[pk]), reverse('panel:fan_ochirish', args=[pk]),
                    reverse('panel:tarkib', args=[pk]), reverse('panel:tarkib_yangi', args=[pk, 'natija']),
                    reverse('panel:baholash_fan', args=[pk]), reverse('panel:baholash_indikator', args=[pk, 'i1'])):
            self.assertEqual(self.client.post(url).status_code, 404, url)
        self.assertNotContains(self.client.get(reverse('panel:fanlar')), self.boshqa_fan.nom)
        # begona yo'nalishga fan qo'shib bo'lmaydi
        self.client.post(reverse('panel:fan_yangi'),
                         {'yonalish': self.boshqa_fan.yonalish_id, 'nom': 'Begona', 'soat': 1, 'tartib': 1})
        self.assertFalse(KasbFani.objects.filter(nom='Begona').exists())

    def test_oqituvchi_fan_natija_indikator_mavzu_qoshadi_va_saytda_chiqadi(self):
        self.tanlash()
        r = self.client.post(reverse('panel:fan_yangi'),
                             {'yonalish': self.y.pk, 'nom': 'Maxsus fanim', 'soat': 40, 'tartib': 20, 'faol': 'on'})
        fan = KasbFani.objects.get(nom='Maxsus fanim')
        self.assertRedirects(r, reverse('panel:tarkib', args=[fan.pk]))

        def qosh(qism, **d):
            r = self.client.post(reverse('panel:tarkib_yangi', args=[fan.pk, qism]), d)
            self.assertRedirects(r, reverse('panel:tarkib', args=[fan.pk]))
            fan.refresh_from_db()

        qosh('natija', nom='Sxemalarni o‘qiydi')
        nid = fan.panel['natijalar'][0]['id']
        qosh('indikator', natija=nid, matn='Belgilarni farqlash')
        qosh('mavzu', natija=nid, nom='Shartli belgilar', turi='amaliy', soat=4)

        fm = fan_malumoti(fan)
        ind = fm.natijalar[0].indikatorlar[0]
        self.assertEqual((ind.kodi, ind.mavzular[0].nomi, ind.mavzular[0].turi), ('1.1', 'Shartli belgilar', 'amaliy'))
        sayt = self.client.get(f'/fan/{fm.slug}/natija/1/')
        self.assertContains(sayt, 'Belgilarni farqlash')
        self.assertContains(sayt, 'Shartli belgilar')

        # tahrirlash
        mid = fan.panel['mavzular'][0]['id']
        self.client.post(reverse('panel:tarkib_tahrir', args=[fan.pk, 'mavzu', mid]),
                         {'natija': nid, 'nom': 'Yangi nom', 'turi': 'nazariy', 'soat': 2})
        fan.refresh_from_db()
        self.assertEqual(fan.panel['mavzular'][0]['nom'], 'Nazariy: Yangi nom')

        # natija o'chsa — indikator, mavzu va topshiriqlar ham o'chadi, matn maydonidan qaytib chiqmaydi
        BahoTopshirigi.objects.create(fan=fan, indikator=ind.kalit, baho=5, topshiriq='x')
        self.client.post(reverse('panel:tarkib_ochirish', args=[fan.pk, 'natija', nid]))
        fan.refresh_from_db()
        fm = fan_malumoti(fan)
        self.assertEqual((fm.natijalar, fm.mavzular), ([], []))
        self.assertFalse(BahoTopshirigi.objects.filter(fan=fan).exists())
