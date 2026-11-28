from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Profil
from .permissions import OQITUVCHI_GURUHI

PAROL = 'Kuchli-Parol-2026'


def qolda_tasdiq():
    from core.models import SaytMalumoti
    s = SaytMalumoti.load()
    s.oqituvchi_avto_tasdiq = False
    s.save()


def royxat_malumoti(rol='talaba', **qoshimcha):
    data = {
        'rol': rol, 'last_name': "Aliyev", 'first_name': "Vali", 'otasining_ismi': "G'ani",
        'telefon': '+998 90 000 00 00', 'username': f'{rol}_1', 'email': f'{rol}@example.uz',
        'password1': PAROL, 'password2': PAROL, 'rozilik': 'on',
    }
    if rol == 'talaba':
        data.update({'guruh': 'KT-21', 'kurs': '2'})
    else:
        data.update({'lavozim': "Informatika o'qituvchisi"})
    data.update(qoshimcha)
    return data


class RoyxatdanOtishTest(TestCase):
    def test_sahifalar_ochiladi(self):
        for url in ('accounts:kirish', 'accounts:royxat'):
            r = self.client.get(reverse(url))
            self.assertEqual(r.status_code, 200)
            self.assertContains(r, 'name="rol"')

    def test_talaba_royxatdan_otadi_va_kiradi(self):
        r = self.client.post(reverse('accounts:royxat'), royxat_malumoti('talaba'))
        self.assertRedirects(r, reverse('accounts:kabinet'))
        user = User.objects.get(username='talaba_1')
        self.assertEqual(user.profil.rol, 'talaba')
        self.assertEqual((user.profil.guruh, user.profil.kurs), ('KT-21', 2))
        self.assertTrue(user.profil.tasdiqlangan)
        self.assertFalse(user.is_staff)
        r = self.client.get(reverse('accounts:kabinet'))
        self.assertContains(r, "Talaba kabineti")
        self.assertContains(r, "Aliyev Vali G&#x27;ani")

    def test_talaba_guruhsiz_otolmaydi(self):
        r = self.client.post(reverse('accounts:royxat'), royxat_malumoti('talaba', guruh='', kurs=''))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Talaba uchun guruhni kiriting")
        self.assertFalse(User.objects.exists())

    def test_parollar_mos_kelmasa(self):
        r = self.client.post(reverse('accounts:royxat'), royxat_malumoti('talaba', password2='boshqa-parol-1'))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_takroriy_email(self):
        self.client.post(reverse('accounts:royxat'), royxat_malumoti('talaba'))
        self.client.post(reverse('accounts:chiqish'))
        r = self.client.post(reverse('accounts:royxat'), royxat_malumoti('talaba', username='boshqa'))
        self.assertContains(r, "elektron pochta bilan hisob allaqachon mavjud")

    def test_oqituvchi_avtomatik_tasdiqlanadi(self):
        r = self.client.post(reverse('accounts:royxat'), royxat_malumoti('oqituvchi'))
        self.assertRedirects(r, reverse('panel:bosh'))
        user = User.objects.get(username='oqituvchi_1')
        self.assertTrue(user.profil.tasdiqlangan)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.groups.filter(name=OQITUVCHI_GURUHI).exists())
        self.assertEqual(self.client.get(reverse('panel:bosh')).status_code, 200)
        self.assertEqual(self.client.get('/admin/courses/mavzu/').status_code, 200)
        self.assertEqual(self.client.get('/admin/auth/user/').status_code, 403)

    def test_oqituvchi_tasdiq_kutadi(self):
        qolda_tasdiq()
        self.client.post(reverse('accounts:royxat'), royxat_malumoti('oqituvchi'))
        user = User.objects.get(username='oqituvchi_1')
        self.assertEqual(user.profil.rol, 'oqituvchi')
        self.assertFalse(user.profil.tasdiqlangan)
        self.assertFalse(user.is_staff)
        r = self.client.get(reverse('accounts:kabinet'))
        self.assertContains(r, "tasdiqlanishi kutilmoqda")
        self.assertEqual(self.client.get('/admin/').status_code, 302)   # panelga kira olmaydi


class KirishTest(TestCase):
    def setUp(self):
        self.client.post(reverse('accounts:royxat'), royxat_malumoti('talaba'))
        self.client.post(reverse('accounts:chiqish'))

    def test_togri_rol_bilan_kirish(self):
        r = self.client.post(reverse('accounts:kirish'),
                             {'rol': 'talaba', 'username': 'talaba_1', 'password': PAROL})
        self.assertRedirects(r, reverse('accounts:kabinet'))

    def test_notogri_rol_bilan_kirish_rad_etiladi(self):
        r = self.client.post(reverse('accounts:kirish'),
                             {'rol': 'oqituvchi', 'username': 'talaba_1', 'password': PAROL})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "«Talaba» sifatida ro&#x27;yxatdan o&#x27;tgan")
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_notogri_parol(self):
        r = self.client.post(reverse('accounts:kirish'),
                             {'rol': 'talaba', 'username': 'talaba_1', 'password': 'xato'})
        self.assertContains(r, "Login yoki parol noto&#x27;g&#x27;ri")

    def test_next_parametri(self):
        r = self.client.post(reverse('accounts:kirish') + '?next=/kabinet/profil/',
                             {'rol': 'talaba', 'username': 'talaba_1', 'password': PAROL, 'next': '/kabinet/profil/'})
        self.assertRedirects(r, '/kabinet/profil/')

    def test_kabinet_kirishsiz_yopiq(self):
        r = self.client.get(reverse('accounts:kabinet'))
        self.assertRedirects(r, reverse('accounts:kirish') + '?next=/kabinet/')

    def test_chiqish_faqat_post(self):
        self.client.login(username='talaba_1', password=PAROL)
        self.assertEqual(self.client.get(reverse('accounts:chiqish')).status_code, 405)
        self.client.post(reverse('accounts:chiqish'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_profil_va_parol(self):
        self.client.login(username='talaba_1', password=PAROL)
        r = self.client.post(reverse('accounts:profil'), {
            'last_name': 'Karimov', 'first_name': 'Vali', 'otasining_ismi': '', 'email': 'yangi@example.uz',
            'telefon': '', 'guruh': 'KT-22', 'kurs': '3',
        })
        self.assertRedirects(r, reverse('accounts:kabinet'))
        p = Profil.objects.get(user__username='talaba_1')
        self.assertEqual((p.user.last_name, p.guruh, p.kurs), ('Karimov', 'KT-22', 3))
        r = self.client.post(reverse('accounts:parol'), {
            'old_password': PAROL, 'new_password1': 'Yangi-Parol-2027', 'new_password2': 'Yangi-Parol-2027',
        })
        self.assertRedirects(r, reverse('accounts:kabinet'))
        self.assertEqual(self.client.get(reverse('accounts:kabinet')).status_code, 200)   # sessiya saqlangan


class AdminPanelTest(TestCase):
    def test_bosh_sahifa_statistika_va_tartib(self):
        admin = User.objects.create_superuser('boss', 'b@b.uz', PAROL)
        self.client.force_login(admin)
        self.client.post(reverse('accounts:chiqish'))
        self.client.post(reverse('accounts:royxat'), royxat_malumoti('talaba'))
        self.client.post(reverse('accounts:chiqish'))
        self.client.force_login(admin)
        r = self.client.get('/admin/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'rtr-kpis')
        self.assertContains(r, "Yangi foydalanuvchilar")
        self.assertContains(r, "avtomatik tasdiqlanadi")
        self.assertContains(r, 'css/admin.css')
        self.assertEqual(r.context['dashboard']['talabalar'], 1)
        tartib = [a['app_label'] for a in r.context['app_list']]
        self.assertEqual(tartib[:4], ['core', 'courses', 'accounts', 'auth'])
        modellar = [m['object_name'] for m in r.context['app_list'][1]['models']]
        self.assertEqual(modellar[:3], ['Modul', 'OqitishNatijasi', 'BaholashIndikatori'])

    def test_oqituvchi_admin_statistikani_kormaydi(self):
        self.client.post(reverse('accounts:royxat'), royxat_malumoti('oqituvchi'))
        r = self.client.get('/admin/')
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.context['dashboard'])


class OqituvchiHuquqlariTest(TestCase):
    def setUp(self):
        qolda_tasdiq()

    def test_tasdiqlangach_panel_ochiladi(self):
        self.client.post(reverse('accounts:royxat'), royxat_malumoti('oqituvchi'))
        p = Profil.objects.get(user__username='oqituvchi_1')
        p.tasdiqlangan = True
        p.save()
        p.user.refresh_from_db()
        self.assertTrue(p.user.is_staff)
        self.assertTrue(p.user.groups.filter(name=OQITUVCHI_GURUHI).exists())
        self.assertTrue(p.user.has_perm('courses.change_mavzu'))
        self.assertFalse(p.user.has_perm('core.change_saytmalumoti'))
        self.assertFalse(p.user.has_perm('auth.change_user'))

        self.assertEqual(self.client.get('/admin/courses/mavzu/').status_code, 200)
        self.assertEqual(self.client.get('/admin/auth/user/').status_code, 403)

        p.tasdiqlangan = False
        p.save()
        p.user.refresh_from_db()
        self.assertFalse(p.user.is_staff)

    def test_guruh_mavjud(self):
        g = Group.objects.get(name=OQITUVCHI_GURUHI)
        self.assertTrue(g.permissions.filter(codename='add_material').exists())

    def test_superuser_profilsiz(self):
        admin = User.objects.create_superuser('boss', 'b@b.uz', PAROL)
        r = self.client.post(reverse('accounts:kirish'), {'rol': 'oqituvchi', 'username': 'boss', 'password': PAROL})
        self.assertRedirects(r, reverse('superadmin:bosh'))
        admin.refresh_from_db()
        self.assertTrue(admin.profil.faol_oqituvchi)
        self.assertTrue(admin.is_superuser and admin.is_staff)
        self.assertEqual(self.client.get('/admin/accounts/profil/').status_code, 200)
