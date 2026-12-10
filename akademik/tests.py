from django.contrib.auth.models import User
from django.test import TestCase

from accounts.models import Profil
from superadmin.models import AdminRuxsati

from .models import MAKS_TALABA, Fan, Guruh, Yonalish

PAROL = 'Kuchli-Parol-2026'


def talaba(login):
    u = User.objects.create_user(login, password=PAROL, last_name='Testov', first_name=login)
    return Profil.objects.create(user=u, rol='talaba', guruh='X', kurs=1, tasdiqlangan=True)


def oqituvchi(login):
    u = User.objects.create_user(login, password=PAROL, last_name='Ustoz', first_name=login)
    Profil.objects.create(user=u, rol='oqituvchi', tasdiqlangan=True)
    return u


class OquvJarayoniTest(TestCase):
    def setUp(self):
        Yonalish.objects.all().delete()          # migratsiya qo'shgan boshlang'ich yo'nalishsiz
        self.client.force_login(User.objects.create_superuser('boss', 'b@e.uz', PAROL))
        self.y = Yonalish.objects.create(nomi="Kompyuter tizimlari")
        self.o = oqituvchi('ustoz1')

    def guruh_post(self, nomi, talabalar, pk=None, **kw):
        url = f'/superadmin/kontent/guruhlar/{pk}/' if pk else '/superadmin/kontent/guruhlar/yangi/'
        data = {'nomi': nomi, 'yonalish': self.y.pk, 'kurs': 1, 'rahbar': self.o.pk,
                'oqituvchilar': [self.o.pk], 'talabalar': [p.pk for p in talabalar], **kw}
        return self.client.post(url, data)

    def test_sahifalar_ochiladi(self):
        g = Guruh.objects.create(nomi='KT-21', yonalish=self.y)
        f = Fan.objects.create(nomi='Tarmoqlar', yonalish=self.y)
        for kalit, pk in (('yonalishlar', self.y.pk), ('yonalish_fanlari', f.pk), ('guruhlar', g.pk)):
            for url in (f'/superadmin/kontent/{kalit}/', f'/superadmin/kontent/{kalit}/yangi/',
                        f'/superadmin/kontent/{kalit}/{pk}/', f'/superadmin/kontent/{kalit}/{pk}/ochirish/'):
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_yonalish_va_fan_oqituvchi_bilan(self):
        r = self.client.post('/superadmin/kontent/yonalishlar/yangi/',
                             {'nomi': 'Elektrotexnika', 'kodi': '123', 'faol': 'on', 'oqituvchilar': [self.o.pk]})
        self.assertEqual(r.status_code, 302)
        y = Yonalish.objects.get(nomi='Elektrotexnika')
        self.assertEqual(list(y.oqituvchilar.all()), [self.o])
        o2 = oqituvchi('ustoz2')
        r = self.client.post('/superadmin/kontent/yonalish_fanlari/yangi/',
                             {'yonalish': y.pk, 'nomi': 'Elektr zanjirlari', 'oqituvchilar': [o2.pk]})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(list(Fan.objects.get().oqituvchilar.all()), [o2])
        self.assertIn(o2, y.oqituvchilar.all())          # fan o'qituvchisi yo'nalishga ham qo'shiladi

    def test_guruh_shakllantirish(self):
        t = [talaba(f't{i}') for i in range(3)]
        r = self.guruh_post('KT-21', t, kurs=2)
        self.assertEqual(r.status_code, 302)
        g = Guruh.objects.get()
        self.assertEqual(g.rahbar, self.o)
        self.assertEqual(g.talabalar.count(), 3)
        t[0].refresh_from_db()
        self.assertEqual((t[0].guruh, t[0].kurs), ('KT-21', 2))
        # Talabani chiqarish va nomini o'zgartirish
        self.guruh_post('KT-22', t[1:], pk=g.pk, kurs=2)
        t[0].refresh_from_db(); t[1].refresh_from_db()
        self.assertIsNone(t[0].oquv_guruhi)
        self.assertEqual(t[1].guruh, 'KT-22')

    def test_guruhga_35_dan_ortiq_emas(self):
        t = [talaba(f't{i}') for i in range(MAKS_TALABA + 1)]
        r = self.guruh_post('KT-21', t)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, f"(tanlangan: {MAKS_TALABA + 1})")
        self.assertFalse(Guruh.objects.exists())
        self.assertEqual(self.guruh_post('KT-21', t[:MAKS_TALABA]).status_code, 302)

    def test_yonalishga_35_dan_ortiq_emas(self):
        t = [talaba(f't{i}') for i in range(MAKS_TALABA + 1)]
        self.guruh_post('KT-21', t[:30])
        r = self.guruh_post('KT-22', t[30:])            # 30 + 6 = 36
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "(saqlansa 36 ta bo")
        self.assertEqual(self.guruh_post('KT-22', t[30:35]).status_code, 302)   # 35 — mumkin
        # Guruhdagi talabani boshqa guruhga ko'chirish yo'nalish sonini oshirmaydi
        self.assertEqual(self.guruh_post('KT-22', t[29:35], pk=Guruh.objects.get(nomi='KT-22').pk).status_code, 302)

    def test_foydalanuvchi_formasida_guruh_toliq(self):
        g = Guruh.objects.create(nomi='KT-21', yonalish=self.y, kurs=3)
        for i in range(MAKS_TALABA):
            p = talaba(f't{i}')
            p.oquv_guruhi = g
            p.save()
        data = {'rol': 'talaba', 'last_name': 'Yangi', 'first_name': 'Talaba', 'username': 'yangi',
                'guruh': 'kt-21', 'kurs': '1', 'is_active': 'on', 'parol1': PAROL, 'parol2': PAROL}
        r = self.client.post('/superadmin/foydalanuvchilar/yangi/', data)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "(tanlangan: 36)")
        self.assertFalse(User.objects.filter(username='yangi').exists())
        Profil.objects.filter(user__username='t0').update(oquv_guruhi=None)
        r = self.client.post('/superadmin/foydalanuvchilar/yangi/', data)
        self.assertEqual(r.status_code, 302)
        p = Profil.objects.get(user__username='yangi')
        self.assertEqual((p.oquv_guruhi, p.guruh, p.kurs), (g, 'KT-21', 3))

    def test_ruxsatsiz_admin_kira_olmaydi(self):
        a = User.objects.create_user('adm', password=PAROL)
        AdminRuxsati.objects.create(user=a, ruxsatlar=['kontent'])
        self.client.force_login(a)
        self.assertRedirects(self.client.get('/superadmin/kontent/guruhlar/'), '/superadmin/')
        AdminRuxsati.objects.filter(user=a).update(ruxsatlar=['oquv_jarayoni'])
        self.assertEqual(self.client.get('/superadmin/kontent/guruhlar/').status_code, 200)


class BoshlangichYonalishTest(TestCase):
    def test_yonalish_va_9_fan_1000_soat(self):
        y = Yonalish.objects.get(kodi='30610403')
        self.assertEqual(y.nomi, 'Kompyuter tarmoqlari va IT-servis')
        self.assertEqual((y.fanlar.count(), sum(f.soat for f in y.fanlar.all())), (9, 1000))
