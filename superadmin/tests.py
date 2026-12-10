from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Profil
from core.models import SaytMalumoti

PAROL = 'Kuchli-Parol-2026'


def yarat(login, rol='talaba', **kw):
    u = User.objects.create_user(login, password=PAROL, first_name=login.title(), last_name='Testov', **kw)
    Profil.objects.create(user=u, rol=rol, guruh='KT-21' if rol == 'talaba' else '', kurs=1 if rol == 'talaba' else None,
                          tasdiqlangan=(rol == 'talaba'))
    return u


class HuquqTest(TestCase):
    def test_faqat_superadmin(self):
        self.assertRedirects(self.client.get('/superadmin/'), '/kirish/?next=/superadmin/')
        yarat('t1')
        self.client.login(username='t1', password=PAROL)
        self.assertRedirects(self.client.get('/superadmin/'), reverse('accounts:kabinet'))
        o = yarat('o1', 'oqituvchi')
        o.profil.tasdiqlangan = True
        o.profil.save()
        self.client.login(username='o1', password=PAROL)
        self.assertRedirects(self.client.get('/superadmin/foydalanuvchilar/'), reverse('accounts:kabinet'))


class SuperadminTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('boss', 'boss@e.uz', PAROL)
        self.client.force_login(self.admin)

    def test_sahifalar_ochiladi(self):
        t = yarat('ali')
        for url in ('/superadmin/', '/superadmin/foydalanuvchilar/', '/superadmin/foydalanuvchilar/yangi/',
                    f'/superadmin/foydalanuvchilar/{t.pk}/', f'/superadmin/foydalanuvchilar/{t.pk}/parol/',
                    f'/superadmin/foydalanuvchilar/{t.pk}/ochirish/', '/superadmin/sozlamalar/', '/superadmin/zaxira/',
                    '/superadmin/foydalanuvchilar/?rol=talaba&holat=faol&q=ali&guruh=KT-21',
                    '/superadmin/foydalanuvchilar/?rol=admin', '/superadmin/foydalanuvchilar/?holat=kutilmoqda'):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        r = self.client.get('/superadmin/foydalanuvchilar/?rol=talaba&q=ali')
        self.assertEqual(r.context['sahifa'].paginator.count, 1)

    def test_foydalanuvchi_qoshish_va_tahrirlash(self):
        r = self.client.post('/superadmin/foydalanuvchilar/yangi/', {
            'rol': 'oqituvchi', 'last_name': 'Karimov', 'first_name': 'Jasur', 'username': 'jasur',
            'lavozim': "Informatika o'qituvchisi", 'tasdiqlangan': 'on', 'is_active': 'on',
            'parol1': PAROL, 'parol2': PAROL,
        })
        self.assertRedirects(r, '/superadmin/foydalanuvchilar/')
        u = User.objects.get(username='jasur')
        self.assertTrue(u.check_password(PAROL))
        self.assertTrue(u.profil.faol_oqituvchi)
        self.assertTrue(u.is_staff)

        # Talaba qilib o'zgartirish: guruh majburiy
        r = self.client.post(f'/superadmin/foydalanuvchilar/{u.pk}/', {
            'rol': 'talaba', 'last_name': 'Karimov', 'first_name': 'Jasur', 'username': 'jasur', 'is_active': 'on',
        })
        self.assertContains(r, "guruhni kiriting")
        self.client.post(f'/superadmin/foydalanuvchilar/{u.pk}/', {
            'rol': 'talaba', 'last_name': 'Karimov', 'first_name': 'Jasur', 'username': 'jasur',
            'guruh': 'KT-22', 'kurs': '2', 'is_active': 'on',
        })
        u.refresh_from_db()
        self.assertEqual((u.profil.rol, u.profil.guruh), ('talaba', 'KT-22'))
        self.assertFalse(u.is_staff)
        self.assertTrue(u.check_password(PAROL))             # parol bo'sh — o'zgarmagan

        # Band login
        r = self.client.post('/superadmin/foydalanuvchilar/yangi/', {
            'rol': 'talaba', 'last_name': 'A', 'first_name': 'B', 'username': 'JASUR', 'guruh': 'X', 'kurs': '1',
            'is_active': 'on', 'parol1': PAROL, 'parol2': PAROL,
        })
        self.assertContains(r, "Bu login band")

    def test_oziga_zarar_bera_olmaydi(self):
        r = self.client.post(f'/superadmin/foydalanuvchilar/{self.admin.pk}/', {
            'rol': 'oqituvchi', 'last_name': 'Boss', 'first_name': 'Boss', 'username': 'boss',
        })
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active and self.admin.is_superuser)   # disabled maydonlar
        self.assertRedirects(self.client.get(f'/superadmin/foydalanuvchilar/{self.admin.pk}/ochirish/'),
                             '/superadmin/foydalanuvchilar/')
        self.client.post(f'/superadmin/foydalanuvchilar/{self.admin.pk}/bloklash/')
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_ommaviy_va_tezkor_amallar(self):
        a, b = yarat('a1'), yarat('b1')
        o = yarat('o1', 'oqituvchi')
        self.client.post('/superadmin/foydalanuvchilar/', {'amal': 'bloklash', 'tanlangan': [a.pk, b.pk, self.admin.pk]})
        self.assertEqual(User.objects.filter(is_active=False).count(), 2)
        self.assertTrue(User.objects.get(pk=self.admin.pk).is_active)
        self.client.post(f'/superadmin/foydalanuvchilar/{a.pk}/faollashtirish/')
        self.assertTrue(User.objects.get(pk=a.pk).is_active)
        self.client.post(f'/superadmin/foydalanuvchilar/{o.pk}/tasdiqlash/')
        o.refresh_from_db()
        self.assertTrue(o.profil.tasdiqlangan and o.is_staff)
        self.client.post('/superadmin/foydalanuvchilar/', {'amal': 'ochirish', 'tanlangan': [b.pk]})
        self.assertFalse(User.objects.filter(pk=b.pk).exists())

    def test_parol_tiklash(self):
        t = yarat('ali')
        r = self.client.post(f'/superadmin/foydalanuvchilar/{t.pk}/parol/', {'tasodifiy': 'on'})
        yangi = r.context['yangi']
        self.assertEqual(len(yangi), 10)
        t.refresh_from_db()
        self.assertTrue(t.check_password(yangi))
        r = self.client.post(f'/superadmin/foydalanuvchilar/{t.pk}/parol/', {'parol1': 'Yangi-Parol-77', 'parol2': 'Yangi-Parol-77'})
        self.assertRedirects(r, '/superadmin/foydalanuvchilar/')
        t.refresh_from_db()
        self.assertTrue(t.check_password('Yangi-Parol-77'))

    def test_sozlamalar_va_royxat_yopish(self):
        sayt = SaytMalumoti.load()
        data = {f.name: getattr(sayt, f.name) for f in SaytMalumoti._meta.fields
                if f.name not in ('id', 'logotip', 'muallif_rasmi', 'hero_rasm')}
        data = {k: ('' if v is None else v) for k, v in data.items()}
        data.pop('oqituvchi_avto_tasdiq')
        data.pop('royxatdan_otish_ochiq')          # checkbox yuborilmasa — False
        data['muassasa_qisqa_nomi'] = "Yangi nom"
        r = self.client.post('/superadmin/sozlamalar/', data)
        self.assertRedirects(r, '/superadmin/sozlamalar/')
        sayt = SaytMalumoti.load()
        self.assertEqual(sayt.muassasa_qisqa_nomi, "Yangi nom")
        self.assertFalse(sayt.royxatdan_otish_ochiq)
        self.assertFalse(sayt.oqituvchi_avto_tasdiq)
        self.client.logout()
        self.assertRedirects(self.client.get('/royxatdan-otish/'), '/kirish/')
        self.assertNotContains(self.client.get('/kirish/'), 'href="/royxatdan-otish/')

    def test_zaxira_yuklab_olish(self):
        r = self.client.post('/superadmin/zaxira/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertTrue(b''.join(r.streaming_content).startswith(b'SQLite format 3'))

    def test_toliq_zaxira_zip(self):
        import io
        import zipfile
        r = self.client.post('/superadmin/zaxira/', {'tur': 'toliq'})
        self.assertIn('.zip', r['Content-Disposition'])
        z = zipfile.ZipFile(io.BytesIO(b''.join(r.streaming_content)))
        self.assertTrue(z.read('db.sqlite3').startswith(b'SQLite format 3'))


class KontentBoshqaruvTest(TestCase):
    """Super admin paneli orqali o'quv kontentini to'liq boshqarish."""

    def setUp(self):
        from courses.models import Modul
        self.admin = User.objects.create_superuser('boss', 'b@b.uz', PAROL)
        self.client.force_login(self.admin)
        self.Modul = Modul

    def test_natija_pasportsiz_ochilmaydi(self):
        r = self.client.get(reverse('superadmin:kontent_yangi', args=['natijalar']))
        self.assertRedirects(r, reverse('superadmin:modul'))

    def test_toliq_crud_va_jurnal(self):
        from courses.models import ImtihonTalabi, OqitishNatijasi
        from superadmin.models import AmalJurnali
        # Modul pasporti
        r = self.client.post(reverse('superadmin:modul'), {
            'modul_nomi': "Kompyuter tizimlari", 'nazariy_soat': 10, 'amaliy_soat': 20, 'laboratoriya_soat': 0,
            'ishlab_chiqarish_soat': 0, 'mustaqil_soat': 5,
        })
        self.assertRedirects(r, reverse('superadmin:modul'))
        self.assertEqual(self.Modul.joriy().modul_nomi, "Kompyuter tizimlari")
        # Natija qo'shish
        r = self.client.post(reverse('superadmin:kontent_yangi', args=['natijalar']), {'raqami': 1, 'matni': "Birinchi natija"})
        self.assertRedirects(r, reverse('superadmin:kontent', args=['natijalar']))
        n = OqitishNatijasi.objects.get()
        # Tahrirlash
        r = self.client.post(reverse('superadmin:kontent_tahrir', args=['natijalar', n.pk]),
                             {'raqami': 1, 'matni': "Yangilangan natija", 'davom': '1'})
        self.assertRedirects(r, reverse('superadmin:kontent_tahrir', args=['natijalar', n.pk]))
        n.refresh_from_db()
        self.assertEqual(n.matni, "Yangilangan natija")
        # Imtihon talablari: ikki yozuv + ommaviy o'chirish
        for i in (1, 2):
            self.client.post(reverse('superadmin:kontent_yangi', args=['imtihon']), {'turi': 'nazariy', 'tartib': i, 'matni': f"Talab {i}"})
        self.assertEqual(ImtihonTalabi.objects.count(), 2)
        r = self.client.get(reverse('superadmin:kontent', args=['imtihon']) + '?q=Talab 2')
        self.assertEqual(r.context['sahifa'].paginator.count, 1)
        self.client.post(reverse('superadmin:kontent', args=['imtihon']),
                         {'amal': 'ochirish', 'tanlangan': list(ImtihonTalabi.objects.values_list('pk', flat=True))})
        self.assertFalse(ImtihonTalabi.objects.exists())
        # Bitta o'chirish (tasdiq sahifasi + POST)
        url = reverse('superadmin:kontent_ochirish', args=['natijalar', n.pk])
        self.assertContains(self.client.get(url), "butunlay o'chirilsinmi")
        self.client.post(url)
        self.assertFalse(OqitishNatijasi.objects.exists())
        # Jurnal: o'chirilganlarning hech qanday yozuvi qolmaydi, qolganlari turadi
        self.assertEqual(list(AmalJurnali.objects.values_list('bolim', flat=True).distinct()), ["Modul pasporti"])
        self.assertContains(self.client.get(reverse('superadmin:jurnal')), "Modul pasporti")

    def test_ochirilgan_foydalanuvchi_jurnalda_qolmaydi(self):
        from superadmin.models import AmalJurnali, jurnalga_yoz
        bir, ikki, qoladi = yarat('bir'), yarat('ikki'), yarat('qoladi')
        for u in (bir, ikki, qoladi):
            AmalJurnali.objects.create(amal='qoshish', bolim="Foydalanuvchilar", obyekt=u.username,
                                       havola=reverse('superadmin:foydalanuvchi', args=[u.pk]))
            AmalJurnali.objects.create(amal='ozgartirish', bolim="Foydalanuvchilar", obyekt=f"{u.username} — parol yangilandi")
        self.client.post(reverse('superadmin:foydalanuvchi_ochirish', args=[bir.pk]))
        self.client.post(reverse('superadmin:foydalanuvchilar'), {'amal': 'ochirish', 'tanlangan': [ikki.pk]})
        self.assertEqual(sorted(AmalJurnali.objects.values_list('obyekt', flat=True)),
                         ['qoladi', 'qoladi — parol yangilandi'])

    def test_qidiruv_va_eksport(self):
        yarat('qidirilgan')
        r = self.client.get(reverse('superadmin:qidiruv') + '?q=qidiril')
        self.assertContains(r, 'qidirilgan')
        r = self.client.get(reverse('superadmin:foydalanuvchilar_eksport'))
        self.assertEqual(r['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn('qidirilgan', r.content.decode('utf-8'))

    def test_notogri_bolim_404(self):
        self.assertEqual(self.client.get('/superadmin/kontent/yoq/').status_code, 404)

class AdminRuxsatlariTest(TestCase):
    """Super admin admin/super admin tayinlaydi; admin faqat belgilangan ruxsatlar bilan ishlaydi."""

    def setUp(self):
        self.boss = User.objects.create_superuser('boss', 'boss@e.uz', PAROL)
        self.client.force_login(self.boss)

    def _admin_yarat(self, ruxsatlar, login='adm', tasdiq=True):
        maydonlar = {
            'rol': 'admin', 'last_name': 'Admin', 'first_name': 'Ali', 'username': login,
            'is_active': 'on', 'parol1': PAROL, 'parol2': PAROL, 'ruxsatlar': ruxsatlar,
        }
        if tasdiq:
            maydonlar['ruxsat_tasdiq'] = 'on'
        return self.client.post('/superadmin/foydalanuvchilar/yangi/', maydonlar)

    def test_ruxsatlar_royxati_korinadi(self):
        r = self.client.get('/superadmin/foydalanuvchilar/yangi/?rol=admin')
        self.assertContains(r, 'name="ruxsatlar" value="foyd_bloklash"')
        self.assertContains(r, "Belgilangan ruxsatlarni tekshirdim va tasdiqlayman")
        self.assertEqual(r.context['form']['rol'].value(), 'admin')

    def test_tasdiqsiz_va_bosh_ruxsat_saqlanmaydi(self):
        r = self._admin_yarat([])
        self.assertContains(r, "kamida bitta ruxsatni belgilang")
        r = self._admin_yarat(['zaxira'], tasdiq=False)
        self.assertContains(r, "tasdiqlash belgisini")
        self.assertFalse(User.objects.filter(username='adm').exists())

    def test_admin_tayinlash_va_cheklangan_kirish(self):
        from superadmin.models import AdminRuxsati

        self.assertRedirects(self._admin_yarat(['foyd_bloklash']), '/superadmin/foydalanuvchilar/')
        adm = User.objects.get(username='adm')
        yozuv = AdminRuxsati.objects.get(user=adm)
        # Bog'liq ruxsat (ro'yxatni ko'rish) avtomatik qo'shiladi
        self.assertEqual(yozuv.ruxsatlar, ['foyd_korish', 'foyd_bloklash'])
        self.assertEqual(yozuv.tasdiqlagan, self.boss)
        self.assertFalse(adm.is_superuser)

        talaba, boshqa_admin = yarat('ali'), User.objects.create_superuser('boss2', 'b2@e.uz', PAROL)
        self.client.force_login(adm)
        self.assertEqual(self.client.get('/superadmin/').status_code, 200)
        self.assertEqual(self.client.get('/superadmin/foydalanuvchilar/').status_code, 200)
        for url in ('/superadmin/zaxira/', '/superadmin/sozlamalar/', '/superadmin/jurnal/',
                    '/superadmin/foydalanuvchilar/yangi/', f'/superadmin/foydalanuvchilar/{talaba.pk}/ochirish/',
                    '/superadmin/kontent/mavzular/'):
            self.assertRedirects(self.client.get(url), '/superadmin/', msg_prefix=url)
        # Talabani bloklay oladi, super adminni — yo'q
        self.client.post(f'/superadmin/foydalanuvchilar/{talaba.pk}/bloklash/')
        self.client.post(f'/superadmin/foydalanuvchilar/{boshqa_admin.pk}/bloklash/')
        self.client.post('/superadmin/foydalanuvchilar/', {'amal': 'bloklash', 'tanlangan': [boshqa_admin.pk]})
        self.client.post('/superadmin/foydalanuvchilar/', {'amal': 'ochirish', 'tanlangan': [talaba.pk]})
        self.assertFalse(User.objects.get(pk=talaba.pk).is_active)
        self.assertTrue(User.objects.get(pk=boshqa_admin.pk).is_active)
        self.assertTrue(User.objects.filter(pk=talaba.pk).exists())

    def test_admin_admin_tayinlay_olmaydi(self):
        self._admin_yarat(['foyd_qoshish'])
        self.client.force_login(User.objects.get(username='adm'))
        r = self.client.get('/superadmin/foydalanuvchilar/yangi/?rol=admin')
        self.assertEqual([k for k, _ in r.context['form'].fields['rol'].choices], ['talaba', 'oqituvchi'])
        r = self.client.post('/superadmin/foydalanuvchilar/yangi/', {
            'rol': 'superadmin', 'last_name': 'X', 'first_name': 'Y', 'username': 'hack',
            'is_active': 'on', 'parol1': PAROL, 'parol2': PAROL,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username='hack').exists())
        self.assertRedirects(self.client.get(f'/superadmin/foydalanuvchilar/{self.boss.pk}/'),
                             '/superadmin/foydalanuvchilar/')

    def test_super_admin_qoshish_ruxsat_ozgartirish_bloklash_ochirish(self):
        from superadmin.models import AdminRuxsati

        r = self.client.post('/superadmin/foydalanuvchilar/yangi/', {
            'rol': 'superadmin', 'last_name': 'Bosh', 'first_name': 'Ikkinchi', 'username': 'boss2',
            'is_active': 'on', 'parol1': PAROL, 'parol2': PAROL,
        })
        self.assertRedirects(r, '/superadmin/foydalanuvchilar/')
        self.assertTrue(User.objects.get(username='boss2').is_superuser)

        self._admin_yarat(['zaxira'])
        adm = User.objects.get(username='adm')
        # Ruxsatlarni o'zgartirish
        self.client.post(f'/superadmin/foydalanuvchilar/{adm.pk}/', {
            'rol': 'admin', 'last_name': 'Admin', 'first_name': 'Ali', 'username': 'adm', 'is_active': 'on',
            'ruxsatlar': ['jurnal', 'sozlamalar'], 'ruxsat_tasdiq': 'on',
        })
        self.assertEqual(AdminRuxsati.objects.get(user=adm).ruxsatlar, ['sozlamalar', 'jurnal'])
        r = self.client.get('/superadmin/foydalanuvchilar/?rol=admin')
        self.assertEqual([u.username for u in r.context['sahifa']], ['adm'])
        self.assertContains(r, "Admin · 2 ruxsat")
        # Bloklash -> kira olmaydi
        self.client.post(f'/superadmin/foydalanuvchilar/{adm.pk}/bloklash/')
        self.assertFalse(User.objects.get(pk=adm.pk).is_active)
        self.client.logout()
        self.assertFalse(self.client.login(username='adm', password=PAROL))
        # O'chirish
        self.client.force_login(self.boss)
        self.client.post(f'/superadmin/foydalanuvchilar/{adm.pk}/ochirish/')
        self.assertFalse(User.objects.filter(pk=adm.pk).exists())
        self.assertFalse(AdminRuxsati.objects.exists())

    def test_admin_kirish_formasi_va_yonaltirish(self):
        self._admin_yarat(['jurnal'])
        self.client.logout()
        r = self.client.post('/kirish/', {'username': 'adm', 'password': PAROL, 'rol': 'talaba'})
        self.assertRedirects(r, '/superadmin/', fetch_redirect_response=False)

    def test_faqat_qoshish_ruxsati_parol_blok_tasdiqni_ozgartirmaydi(self):
        self._admin_yarat(['foyd_qoshish'])
        t = yarat('ali')
        self.client.force_login(User.objects.get(username='adm'))
        r = self.client.post(f'/superadmin/foydalanuvchilar/{t.pk}/', {
            'rol': 'talaba', 'last_name': 'Testov', 'first_name': 'Ali', 'username': 'ali',
            'guruh': 'KT-21', 'kurs': '1', 'parol1': 'Yangi-Parol-777', 'parol2': 'Yangi-Parol-777',
        })   # is_active yuborilmadi — bloklashga urinish
        self.assertRedirects(r, '/superadmin/foydalanuvchilar/')
        t.refresh_from_db()
        self.assertTrue(t.is_active)
        self.assertTrue(t.check_password(PAROL))
        self.client.post('/superadmin/foydalanuvchilar/yangi/', {
            'rol': 'oqituvchi', 'last_name': 'K', 'first_name': 'J', 'username': 'jasur',
            'tasdiqlangan': 'on', 'is_active': 'on', 'parol1': PAROL, 'parol2': PAROL,
        })
        j = User.objects.get(username='jasur')
        self.assertFalse(j.profil.tasdiqlangan or j.is_staff)
        self.assertTrue(j.is_active)


class NotogriParametrTest(TestCase):
    """Noto'g'ri GET/POST qiymatlari 500 emas, oddiy javob berishi kerak."""

    def setUp(self):
        self.client.force_login(User.objects.create_superuser('boss2', 'b2@e.uz', PAROL))

    def test_filtr_qiymati_notogri(self):
        for url in ('/superadmin/kontent/indikatorlar/?natija=abc', '/superadmin/kontent/yonalishlar/?faol=abc',
                    '/superadmin/kontent/guruhlar/?kurs=x', '/oqituvchi/indikator/yangi/?natija=abc'):
            self.assertIn(self.client.get(url).status_code, (200, 302), url)

    def test_keyingi_nisbiy_qiymat(self):
        r = self.client.post('/superadmin/foydalanuvchilar/', {'amal': 'bloklash', 'keyingi': 'abc'})
        self.assertRedirects(r, '/superadmin/foydalanuvchilar/', fetch_redirect_response=False)
