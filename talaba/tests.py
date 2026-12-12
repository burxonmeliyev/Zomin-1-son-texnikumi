import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profil
from akademik.models import Guruh, Yonalish
from courses.models import AmaliyMashq, BaholashIndikatori, Modul, Mavzu, OqitishNatijasi

from .models import MavzuHolati, TestUrinish, TopshiriqJavobi, foizdan_baho

PAROL = 'Kuchli-Parol-2026'
MEDIA = tempfile.mkdtemp()
H = TopshiriqJavobi.Holat


def asosiy_yonalish():
    return Yonalish.objects.get_or_create(nomi="Kompyuter tizimlari")[0]


def foydalanuvchi(login, rol, **qoshimcha):
    """Talaba standart holda dastur biriktirilgan yo'nalishdagi KT-21 guruhiga kiritiladi."""
    u = User.objects.create_user(login, password=PAROL, first_name=login.title(), last_name='Testov')
    guruh = qoshimcha.get('oquv_guruhi')
    if guruh is None and rol == 'talaba':
        guruh = Guruh.objects.get_or_create(nomi='KT-21', defaults={'yonalish': asosiy_yonalish(), 'kurs': 2})[0]
    Profil.objects.create(user=u, rol=rol, tasdiqlangan=True, guruh=qoshimcha.get('guruh', 'KT-21'), kurs=2,
                          oquv_guruhi=guruh)
    return u


def dastur():
    modul = Modul.objects.create(modul_nomi="Kompyuter tizimlari")
    modul.yonalishlar.add(asosiy_yonalish())
    n = OqitishNatijasi.objects.create(modul=modul, raqami=1, matni="Kompyuterni yig'adi")
    ind = BaholashIndikatori.objects.create(natija=n, kodi='1.1', matni="Qismlarni ajratadi")
    m1 = Mavzu.objects.create(indikator=ind, tartib=1, nomi="Protsessor", bayon="<p>Bayon</p>")
    m2 = Mavzu.objects.create(indikator=ind, tartib=2, nomi="Xotira")
    AmaliyMashq.objects.create(mavzu=m1, turi='test', sarlavha="1-savol", topshiriq="CPU nima?",
                               variantlar="Protsessor\nMonitor\nSichqoncha", togri_javob=1, tartib=1)
    AmaliyMashq.objects.create(mavzu=m1, turi='test', sarlavha="2-savol", topshiriq="RAM nima?",
                               variantlar="Doimiy xotira\nTezkor xotira", togri_javob=2, tartib=2)
    amaliy = AmaliyMashq.objects.create(mavzu=m1, turi='amaliy', sarlavha="Protsessorni o'rnating",
                                        topshiriq="Protsessorni platada o'rnating", ball=10)
    return m1, m2, amaliy


class HuquqTest(TestCase):
    def setUp(self):
        self.m1, self.m2, self.amaliy = dastur()

    def test_mehmon_kirishga_yonaltiriladi(self):
        for url in (reverse('talaba:mavzular'), reverse('talaba:testlar'), reverse('talaba:topshiriqlar')):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302)
            self.assertIn(reverse('accounts:kirish'), r['Location'])

    def test_oqituvchi_talaba_sahifasiga_kirmaydi(self):
        foydalanuvchi('oqit', 'oqituvchi')
        self.client.login(username='oqit', password=PAROL)
        self.assertRedirects(self.client.get(reverse('talaba:mavzular')), reverse('panel:talabalar'))

    def test_talaba_oqituvchi_paneliga_kirmaydi(self):
        foydalanuvchi('tal', 'talaba')
        self.client.login(username='tal', password=PAROL)
        for nom in ('panel:javoblar', 'panel:talabalar'):
            self.assertRedirects(self.client.get(reverse(nom)), reverse('accounts:kabinet'))

    def test_boshqa_talaba_test_natijasini_kora_olmaydi(self):
        a = foydalanuvchi('ali', 'talaba')
        foydalanuvchi('vali', 'talaba')
        u = TestUrinish.objects.create(user=a, mavzu=self.m1, togri=1, jami=2, foiz=50)
        self.client.login(username='vali', password=PAROL)
        self.assertEqual(self.client.get(reverse('talaba:test_natija', args=[u.pk])).status_code, 404)


class TalabaJarayoniTest(TestCase):
    def setUp(self):
        self.m1, self.m2, self.amaliy = dastur()
        self.u = foydalanuvchi('talaba1', 'talaba')
        self.client.login(username='talaba1', password=PAROL)

    def test_bosh_sahifa(self):
        r = self.client.get(reverse('accounts:kabinet'))
        self.assertContains(r, "Talaba kabineti")
        self.assertContains(r, "O'qishni boshlang")
        self.assertContains(r, "1-mavzu. Protsessor")
        self.assertContains(r, "Protsessorni o&#x27;rnating")      # navbatdagi topshiriq

    def test_mavzu_ochilganda_holat_yoziladi(self):
        self.client.get(self.m1.get_absolute_url())
        self.client.get(reverse('courses:mavzu_bolim', args=[self.m1.slug, 'media']))
        h = MavzuHolati.objects.get(user=self.u, mavzu=self.m1)
        self.assertEqual(h.korilgan_bolimlar, ['media'])
        self.assertIsNone(h.organilgan)
        # Bosh sahifa endi "davom ettirish"ni ko'rsatadi
        self.assertContains(self.client.get(reverse('accounts:kabinet')), "O'qishni davom ettiring")

    def test_organdim_belgisi(self):
        url = reverse('talaba:mavzu_organildi', args=[self.m1.pk])
        r = self.client.post(url, {'keyingi': self.m1.get_absolute_url()})
        self.assertRedirects(r, self.m1.get_absolute_url())
        self.assertIsNotNone(MavzuHolati.objects.get(user=self.u, mavzu=self.m1).organilgan)
        r = self.client.get(reverse('talaba:mavzular'))
        self.assertContains(r, "Takrorlash")
        self.assertEqual(r.context['hisobot']['organilgan'], 1)
        self.assertEqual(r.context['hisobot']['foiz'], 50)
        # Qayta bosilsa — belgi olib tashlanadi
        self.client.post(url)
        self.assertIsNone(MavzuHolati.objects.get(user=self.u, mavzu=self.m1).organilgan)
        # GET bilan o'zgartirib bo'lmaydi
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_mavzular_filtri(self):
        self.client.post(reverse('talaba:mavzu_organildi', args=[self.m1.pk]))
        r = self.client.get(reverse('talaba:mavzular') + '?holat=yangi')
        self.assertEqual(r.context['topildi'], 1)
        self.assertContains(r, "Xotira")
        self.assertNotContains(r, "1. Protsessor")

    def test_baholash_bolimida_test_javobi_oshkor_emas(self):
        r = self.client.get(reverse('courses:mavzu_bolim', args=[self.m1.slug, 'baholash']))
        self.assertNotContains(r, 'data-togri')
        self.assertContains(r, reverse('talaba:test', args=[self.m1.slug]))
        self.assertContains(r, reverse('talaba:topshiriq', args=[self.amaliy.pk]))

    def test_mehmonga_togri_javob_oshkor_emas(self):
        self.client.logout()
        r = self.client.get(reverse('courses:mavzu_bolim', args=[self.m1.slug, 'baholash']))
        self.assertContains(r, "CPU nima?")
        self.assertNotContains(r, 'data-togri')
        self.assertNotContains(r, 'is-ok')
        self.assertContains(r, reverse('accounts:kirish'))
        self.assertNotContains(r, 'tl-learn')

    def test_oqituvchi_togri_javobni_koradi(self):
        foydalanuvchi('oqit', 'oqituvchi')
        self.client.login(username='oqit', password=PAROL)
        r = self.client.get(reverse('courses:mavzu_bolim', args=[self.m1.slug, 'baholash']))
        self.assertContains(r, 'test-variant is-ok')

    def test_test_topshirish(self):
        url = reverse('talaba:test', args=[self.m1.slug])
        savollar = list(self.m1.mashqlar.filter(turi='test').order_by('tartib'))
        self.assertContains(self.client.get(url), "CPU nima?")

        # Bitta savolga javob berilmasa — ogohlantirish, saqlanmaydi
        r = self.client.post(url, {f'savol-{savollar[0].pk}': '1'})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context['xatolar'])
        self.assertEqual(TestUrinish.objects.count(), 0)

        # "Shunday topshirish" — 1/2 to'g'ri
        r = self.client.post(url, {f'savol-{savollar[0].pk}': '1', 'baribir': '1'})
        u = TestUrinish.objects.get()
        self.assertRedirects(r, reverse('talaba:test_natija', args=[u.pk]))
        self.assertEqual((u.togri, u.jami, u.foiz, u.baho), (1, 2, 50, 2))

        # Hammasi to'g'ri
        self.client.post(url, {f'savol-{savollar[0].pk}': '1', f'savol-{savollar[1].pk}': '2'})
        self.assertEqual(TestUrinish.objects.order_by('-sana').first().foiz, 100)
        r = self.client.get(reverse('talaba:testlar'))
        self.assertEqual(r.context['mavzular'][0].natija, {'foiz': 100, 'soni': 2})
        r = self.client.get(reverse('talaba:test_natija', args=[u.pk]))
        self.assertContains(r, "sizning javobingiz")

    def test_notogri_variant_raqami_hisoblanmaydi(self):
        url = reverse('talaba:test', args=[self.m1.slug])
        s = list(self.m1.mashqlar.filter(turi='test'))
        self.client.post(url, {f'savol-{s[0].pk}': '99', f'savol-{s[1].pk}': 'abc', 'baribir': '1'})
        u = TestUrinish.objects.get()
        self.assertEqual((u.togri, u.javoblar), (0, {}))

    def test_testsiz_mavzu(self):
        MavzuHolati.objects.create(user=self.u, mavzu=self.m1, organilgan=timezone.now())
        r = self.client.get(reverse('talaba:test', args=[self.m2.slug]))
        self.assertRedirects(r, reverse('talaba:testlar'))

    def test_barcha_mavzular_ochiq_va_resurslar_korinadi(self):
        r = self.client.get(self.m2.get_absolute_url())
        self.assertEqual(r.status_code, 200)
        r = self.client.get(self.m1.get_absolute_url())
        self.assertTemplateUsed(r, 'talaba/mavzu.html')
        self.assertContains(r, "<p>Bayon</p>", html=True)
        self.assertContains(r, reverse('talaba:topshiriq', args=[self.amaliy.pk]))

    def test_foizdan_baho(self):
        self.assertEqual([foizdan_baho(x) for x in (100, 86, 85, 71, 70, 56, 55, 0)], [5, 5, 4, 4, 3, 3, 2, 2])


@override_settings(MEDIA_ROOT=MEDIA)
class TestSozlamalariTest(TestCase):
    """Urinishlar cheklovi, aralashtirish, javoblarni ko'rsatish va vaqt cheklovi."""

    def setUp(self):
        from core.models import SaytMalumoti
        self.m1, self.m2, self.amaliy = dastur()
        self.u = foydalanuvchi('ali', 'talaba')
        self.client.login(username='ali', password=PAROL)
        self.url = reverse('talaba:test', args=[self.m1.slug])
        self.s = list(self.m1.mashqlar.filter(turi='test').order_by('tartib'))
        self.sayt = SaytMalumoti.load()

    def _sozla(self, **kw):
        for k, v in kw.items():
            setattr(self.sayt, k, v)
        self.sayt.save()

    def _topshir(self, a='2', b='1'):
        self.client.get(self.url)
        return self.client.post(self.url, {f'savol-{self.s[0].pk}': a, f'savol-{self.s[1].pk}': b})

    def test_urinishlar_cheklovi(self):
        self._sozla(test_urinish_limiti=2)
        self._topshir()
        self._topshir()
        self.assertEqual(TestUrinish.objects.count(), 2)
        oxirgi = TestUrinish.objects.order_by('-sana').first()
        self.assertRedirects(self.client.get(self.url), reverse('talaba:test_natija', args=[oxirgi.pk]))
        self._topshir()
        self.assertEqual(TestUrinish.objects.count(), 2)
        r = self.client.get(reverse('talaba:test_natija', args=[oxirgi.pk]))
        self.assertFalse(r.context['qayta_mumkin'])

    def test_cheksiz_urinish(self):
        self._sozla(test_urinish_limiti=0)
        for _ in range(5):
            self._topshir()
        self.assertEqual(TestUrinish.objects.count(), 5)

    def test_togri_javob_urinishlar_tugagach_korinadi(self):
        self._sozla(test_urinish_limiti=2, test_javoblarni_korsatish='tugagach')
        self._topshir()
        u = TestUrinish.objects.get()
        r = self.client.get(reverse('talaba:test_natija', args=[u.pk]))
        self.assertFalse(r.context['javoblar_ochiq'])
        self.assertNotContains(r, 'test-variant is-ok')
        self._topshir()
        r = self.client.get(reverse('talaba:test_natija', args=[u.pk]))
        self.assertTrue(r.context['javoblar_ochiq'])
        self.assertContains(r, 'test-variant is-ok')

    def test_100_foizda_javoblar_ochiq(self):
        self._sozla(test_javoblarni_korsatish='tugagach')
        self._topshir('1', '2')
        u = TestUrinish.objects.get()
        self.assertTrue(self.client.get(reverse('talaba:test_natija', args=[u.pk])).context['javoblar_ochiq'])

    def test_hech_qachon_korsatilmaydi(self):
        self._sozla(test_urinish_limiti=1, test_javoblarni_korsatish='yoq')
        self._topshir()
        u = TestUrinish.objects.get()
        self.assertFalse(self.client.get(reverse('talaba:test_natija', args=[u.pk])).context['javoblar_ochiq'])

    def test_aralashtirish_baholashni_buzmaydi(self):
        self._sozla(test_aralashtirish=True, test_urinish_limiti=0)
        r = self.client.get(self.url)
        # Variant qiymati — asl raqam: aralashtirilgan bo'lsa ham to'g'ri baholanadi
        qiymatlar = sorted(n for s in r.context['savollar'] for n, _ in s.variantlar_tartibi)
        self.assertEqual(qiymatlar, [1, 1, 2, 2, 3])
        self.client.post(self.url, {f'savol-{self.s[0].pk}': '1', f'savol-{self.s[1].pk}': '2'})
        self.assertEqual(TestUrinish.objects.get().foiz, 100)

    def test_sahifa_yangilansa_tartib_saqlanadi(self):
        self._sozla(test_aralashtirish=True)
        a = [(s.pk, s.variantlar_tartibi) for s in self.client.get(self.url).context['savollar']]
        b = [(s.pk, s.variantlar_tartibi) for s in self.client.get(self.url).context['savollar']]
        self.assertEqual(a, b)

    def test_vaqt_tugasa_javobsiz_ham_qabul_qilinadi(self):
        self._sozla(test_vaqti=1)
        r = self.client.get(self.url)
        self.assertEqual(r.context['qolgan_soniya'], 60)
        sessiya = self.client.session
        sessiya[f'test_{self.m1.pk}']['boshlangan'] -= 75    # limit 60 s, zaxira 30 s ichida
        sessiya.save()
        self.client.post(self.url, {f'savol-{self.s[0].pk}': '1'})
        u = TestUrinish.objects.get()
        self.assertEqual((u.togri, u.jami), (1, 2))
        self.assertGreaterEqual(u.sarflangan_vaqt, 75)

    def test_kechikkan_javoblar_hisoblanmaydi(self):
        self._sozla(test_vaqti=1)
        self.client.get(self.url)
        sessiya = self.client.session
        sessiya[f'test_{self.m1.pk}']['boshlangan'] -= 600
        sessiya.save()
        self.client.post(self.url, {f'savol-{self.s[0].pk}': '1', f'savol-{self.s[1].pk}': '2'})
        u = TestUrinish.objects.get()
        self.assertEqual((u.togri, u.foiz, u.javoblar), (0, 0, {}))

    def test_muddati_otgan_sessiya_urinish_sifatida_yoziladi(self):
        self._sozla(test_vaqti=1, test_urinish_limiti=1)
        self.client.get(self.url)
        sessiya = self.client.session
        sessiya[f'test_{self.m1.pk}']['boshlangan'] -= 600
        sessiya.save()
        r = self.client.get(self.url)
        u = TestUrinish.objects.get()
        self.assertEqual(u.foiz, 0)
        self.assertRedirects(r, reverse('talaba:test_natija', args=[u.pk]))
        # Urinishlar tugagan — test qayta ochilmaydi
        self.assertRedirects(self.client.get(self.url), reverse('talaba:test_natija', args=[u.pk]))


class TopshiriqJarayoniTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.m1, self.m2, self.amaliy = dastur()
        self.talaba = foydalanuvchi('talaba1', 'talaba')
        self.oqit = foydalanuvchi('oqit', 'oqituvchi')
        self.url = reverse('talaba:topshiriq', args=[self.amaliy.pk])

    def _yuborish(self, **data):
        self.client.login(username='talaba1', password=PAROL)
        return self.client.post(self.url, data)

    def test_bosh_javob_qabul_qilinmaydi(self):
        r = self._yuborish(matn='   ')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(TopshiriqJavobi.objects.exists())

    def test_test_savoli_topshiriq_sifatida_ochilmaydi(self):
        self.client.login(username='talaba1', password=PAROL)
        test = self.m1.mashqlar.filter(turi='test').first()
        self.assertEqual(self.client.get(reverse('talaba:topshiriq', args=[test.pk])).status_code, 404)

    def test_toliq_jarayon(self):
        # 1. Talaba fayl bilan yuboradi
        fayl = SimpleUploadedFile('hisobot.pdf', b'%PDF-1.4 test', content_type='application/pdf')
        r = self._yuborish(matn="Protsessor o'rnatildi", fayl=fayl)
        self.assertRedirects(r, self.url)
        j = TopshiriqJavobi.objects.get()
        self.assertEqual((j.holati, j.urinish), (H.YUBORILGAN, 1))
        self.assertTrue(j.fayl.name.startswith(f'topshiriqlar/{self.talaba.pk}/'))

        # Fayl egasiga ochiq, boshqa talabaga yopiq
        fayl_url = reverse('talaba:javob_fayli', args=[j.pk])
        self.assertEqual(self.client.get(fayl_url).status_code, 200)
        foydalanuvchi('boshqa', 'talaba')
        self.client.login(username='boshqa', password=PAROL)
        self.assertEqual(self.client.get(fayl_url).status_code, 404)

        # 2. O'qituvchi ro'yxatda ko'radi va qaytaradi (izohsiz qaytarib bo'lmaydi)
        self.client.login(username='oqit', password=PAROL)
        r = self.client.get(reverse('panel:javoblar'))
        self.assertContains(r, "Protsessorni o&#x27;rnating")
        self.assertEqual(r.context['tekshiruv_kutilmoqda'], 1)
        self.assertEqual(self.client.get(fayl_url).status_code, 200)
        javob_url = reverse('panel:javob', args=[j.pk])
        r = self.client.post(javob_url, {'qaytarish': '1', 'izoh': ''})
        self.assertEqual(r.status_code, 200)
        r = self.client.post(javob_url, {'qaytarish': '1', 'izoh': "Sxema yetishmaydi"})
        self.assertRedirects(r, reverse('panel:javoblar'))
        j.refresh_from_db()
        self.assertEqual(j.holati, H.QAYTARILGAN)

        # 3. Talaba izohni ko'radi va qayta yuboradi
        self.client.login(username='talaba1', password=PAROL)
        self.assertContains(self.client.get(self.url), "Sxema yetishmaydi")
        self.assertContains(self.client.get(reverse('accounts:kabinet')), "qayta ishlashga qaytarildi")
        self._yuborish(matn="Sxema qo'shildi")
        j.refresh_from_db()
        self.assertEqual((j.holati, j.urinish, j.matn), (H.YUBORILGAN, 2, "Sxema qo'shildi"))
        self.assertTrue(j.fayl)                   # eski fayl saqlanib qoldi

        # 4. O'qituvchi baholaydi: baho majburiy, ball chegarasi
        self.client.login(username='oqit', password=PAROL)
        self.assertEqual(self.client.post(javob_url, {'baholash': '1', 'izoh': 'x'}).status_code, 200)
        self.assertEqual(self.client.post(javob_url, {'baholash': '1', 'baho': '5', 'ball': '11'}).status_code, 200)
        r = self.client.post(javob_url, {'baholash': '1', 'baho': '5', 'ball': '9', 'izoh': "Barakalla"})
        self.assertRedirects(r, reverse('panel:javoblar'))
        j.refresh_from_db()
        self.assertEqual((j.holati, j.baho, j.ball, j.baholagan), (H.BAHOLANGAN, 5, 9, self.oqit))

        # O'zlashtirish jadvali
        r = self.client.get(reverse('panel:talabalar'))
        bu = next(u for u in r.context['talabalar'] if u.pk == self.talaba.pk)
        self.assertEqual((bu.orta_baho, bu.javob_soni), (5, 1))
        self.assertEqual(self.client.get(reverse('panel:talaba', args=[self.talaba.pk])).status_code, 200)

        # 5. Talaba bahoni ko'radi; baholangan javobni o'zgartira olmaydi
        self.client.login(username='talaba1', password=PAROL)
        r = self.client.get(reverse('talaba:baholarim'))
        self.assertContains(r, "Barakalla")
        self.assertEqual(r.context['hisobot']['orta_baho'], 5)
        self._yuborish(matn="o'zgartirish")
        j.refresh_from_db()
        self.assertEqual(j.matn, "Sxema qo'shildi")

    def test_ruxsat_etilmagan_fayl(self):
        fayl = SimpleUploadedFile('virus.exe', b'MZ', content_type='application/octet-stream')
        r = self._yuborish(matn='x', fayl=fayl)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(TopshiriqJavobi.objects.exists())

    def test_javob_ochirilsa_fayl_ham_ochadi(self):
        fayl = SimpleUploadedFile('a.txt', b'salom', content_type='text/plain')
        self._yuborish(fayl=fayl)
        j = TopshiriqJavobi.objects.get()
        storage, nom = j.fayl.storage, j.fayl.name
        self.assertTrue(storage.exists(nom))
        j.delete()
        self.assertFalse(storage.exists(nom))


class RoyxatdaYonalishTest(TestCase):
    """Talaba yo'nalishni ro'yxatdan o'tishda tanlaydi va faqat shu bo'yicha kiradi."""

    def setUp(self):
        self.y = asosiy_yonalish()
        self.boshqa = Yonalish.objects.create(nomi="Elektrotexnika")

    def forma(self, **qoshimcha):
        from accounts.forms import RoyxatForm
        data = {'rol': 'talaba', 'last_name': 'Aliyev', 'first_name': 'Vali', 'guruh': 'KT-21', 'kurs': 2,
                'username': 'vali', 'password1': 'Kuchli-parol-71', 'password2': 'Kuchli-parol-71', 'rozilik': 'on'}
        data.update(qoshimcha)
        return RoyxatForm(data)

    def test_yonalish_royxatdan_keyin_tanlanadi(self):
        form = self.forma()
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse('accounts:kabinet')), self.boshqa.nomi)
        r = self.client.post(reverse('talaba:yonalish'), {'yonalish': self.boshqa.pk})
        self.assertRedirects(r, reverse('talaba:fanlar'))
        # ikkinchi marta o'zgartira olmaydi
        self.client.post(reverse('talaba:yonalish'), {'yonalish': self.y.pk})
        self.assertEqual(Profil.objects.get(user=user).yonalish, self.boshqa)

    def test_tanlangan_yonalish_boyicha_kiradi(self):
        from talaba.yonalish import talaba_holati
        Modul.objects.create(modul_nomi="Dastur").yonalishlar.add(self.y)
        form = self.forma(yonalish=self.y.pk)
        self.assertTrue(form.is_valid(), form.errors)
        profil = form.save().profil
        self.assertTrue(talaba_holati(profil).ruxsat)
        profil.yonalish = self.boshqa
        self.assertFalse(talaba_holati(profil).ruxsat)


class YonalishCheklovTest(TestCase):
    """Talaba faqat o'ziga biriktirilgan yo'nalish dasturiga kira oladi."""

    YOPIQ_SAHIFALAR = ('talaba:mavzular', 'talaba:testlar', 'talaba:topshiriqlar',
                       'talaba:baholarim')

    def setUp(self):
        self.m1, self.m2, self.amaliy = dastur()
        self.boshqa = Yonalish.objects.create(nomi="Elektrotexnika")
        self.boshqa_guruh = Guruh.objects.create(nomi='ET-11', yonalish=self.boshqa)

    def kirish(self, login, **kw):
        foydalanuvchi(login, 'talaba', **kw)
        self.client.login(username=login, password=PAROL)

    def yopiq(self, matn):
        for nom in self.YOPIQ_SAHIFALAR:
            r = self.client.get(reverse(nom))
            self.assertEqual(r.status_code, 403, nom)
            self.assertContains(r, matn, status_code=403)
        for url in (self.m1.get_absolute_url(), reverse('talaba:test', args=[self.m1.slug]),
                    reverse('talaba:topshiriq', args=[self.amaliy.pk])):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        # POST ham yopiq: test topshirib bo'lmaydi
        r = self.client.post(reverse('talaba:test', args=[self.m1.slug]), {'baribir': '1'})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(TestUrinish.objects.exists())
        # Kabinet ochiladi, lekin dastur o'rniga izoh ko'rsatiladi; profil ochiq
        r = self.client.get(reverse('accounts:kabinet'))
        self.assertContains(r, matn)
        self.assertNotContains(r, self.m1.nomi)
        self.assertEqual(self.client.get(reverse('accounts:profil')).status_code, 200)

    def test_dasturda_faqat_oz_yonalishi(self):
        self.kirish('vali', oquv_guruhi=self.boshqa_guruh)
        oz = Yonalish.objects.get(nomi="Kompyuter tizimlari")
        r = self.client.get(reverse('courses:dastur'))
        self.assertContains(r, reverse('courses:dastur_yonalish', args=[self.boshqa.pk]))
        self.assertNotContains(r, reverse('courses:dastur_yonalish', args=[oz.pk]))
        self.assertEqual(self.client.get(reverse('courses:dastur_yonalish', args=[oz.pk])).status_code, 404)

    def test_oz_yonalishi_talabasi_kiradi(self):
        self.kirish('ali')
        for nom in ('courses:dastur',) + self.YOPIQ_SAHIFALAR:
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200, nom)
        self.assertEqual(self.client.get(self.m1.get_absolute_url()).status_code, 200)
        self.assertContains(self.client.get(reverse('accounts:kabinet')), "Kompyuter tizimlari")

    def test_boshqa_yonalish_talabasi_kirmaydi(self):
        self.kirish('vali', oquv_guruhi=self.boshqa_guruh)
        self.yopiq("Bu dastur sizning yo")

    def test_guruhsiz_talaba_kirmaydi(self):
        u = foydalanuvchi('guruhsiz', 'talaba')
        Profil.objects.filter(user=u).update(oquv_guruhi=None)
        self.client.login(username='guruhsiz', password=PAROL)
        self.yopiq("belgilanmagan")

    def test_faol_bolmagan_yonalish(self):
        Yonalish.objects.filter(nomi="Kompyuter tizimlari").update(faol=False)
        self.kirish('ali')
        self.yopiq("vaqtincha yopiq")

    def test_dastur_yonalishga_biriktirilmagan(self):
        Modul.joriy().yonalishlar.clear()
        self.kirish('ali')
        self.yopiq("hali tayyor emas")

    def test_ikki_yonalishga_biriktirilgan_dastur(self):
        Modul.joriy().yonalishlar.add(self.boshqa)
        self.kirish('vali', oquv_guruhi=self.boshqa_guruh)
        self.assertEqual(self.client.get(reverse('talaba:mavzular')).status_code, 200)

    def test_oqituvchi_va_mehmonga_cheklov_yoq(self):
        self.assertEqual(self.client.get(reverse('courses:dastur')).status_code, 200)
        foydalanuvchi('ustoz', 'oqituvchi')
        self.client.login(username='ustoz', password=PAROL)
        self.assertEqual(self.client.get(self.m1.get_absolute_url()).status_code, 200)


class FanKetmaKetligiTest(TestCase):
    """Modulsiz fan: talaba o'z yo'nalishi fanlarini ko'radi va darslarni birin-ketin o'qiydi."""

    def setUp(self):
        from core.models import KasbFani
        self.y = Yonalish.objects.create(nomi="Sinov yonalishi")
        self.fan = KasbFani.objects.create(yonalish=self.y, nom="Ketma ket fan", soat=4, panel={'mavzular': [
            {'id': 'm1', 'nom': 'Nazariy: Birinchi dars', 'soat': 2},
            {'id': 'm2', 'nom': 'Amaliy: Ikkinchi dars', 'soat': 2},
        ]})
        u = foydalanuvchi('ketma', 'talaba')
        Profil.objects.filter(user=u).update(oquv_guruhi=None, yonalish=self.y)
        self.client.login(username='ketma', password=PAROL)

    def test_fan_darslari_hammasi_ochiq(self):
        from core.fan_xizmat import fan_malumoti
        bir, ikki = [m.url for m in fan_malumoti(self.fan).mavzular]
        fan_url = reverse('talaba:fan', args=[self.fan.pk])
        self.assertContains(self.client.get(reverse('accounts:kabinet')), "Ketma ket fan")
        self.assertContains(self.client.get(reverse('talaba:fanlar')), "Ketma ket fan")
        r = self.client.get(fan_url)
        self.assertContains(r, bir)
        self.assertContains(r, ikki)
        self.assertContains(self.client.get(ikki), "keyingi darsga")
        r = self.client.post(reverse('talaba:fan_mavzu_organildi', args=[self.fan.pk, 1]))
        self.assertRedirects(r, ikki)

    def test_begona_yonalish_fani_royxatda_yoq(self):
        from core.models import KasbFani
        begona = KasbFani.objects.exclude(yonalish=self.y).first()
        self.assertNotContains(self.client.get(reverse('talaba:fanlar')), begona.nom)
        self.assertEqual(self.client.get(reverse('talaba:fan', args=[begona.pk])).status_code, 404)


class OqituvchiJoylaganiKorinadiTest(TestCase):
    """O'qituvchi joylamaguncha talabada test ham, topshiriq ham, baho ham ko'rinmaydi."""

    def setUp(self):
        from akademik.models import Yonalish
        from core.models import FanResursi, KasbFani
        self.FanResursi = FanResursi
        yonalish = Yonalish.objects.create(nomi="Sinov yo'nalishi")
        modul = Modul.objects.create(modul_nomi="Kompyuter tizimlari")
        modul.yonalishlar.add(yonalish)
        n = OqitishNatijasi.objects.create(modul=modul, raqami=1, matni="Yig'adi")
        ind = BaholashIndikatori.objects.create(natija=n, kodi='1.1', matni="Qismlar")
        self.mavzu = Mavzu.objects.create(indikator=ind, tartib=1, nomi="Protsessor mavzusi")
        KasbFani.objects.update(yonalish=yonalish, faol=True)
        self.fan = KasbFani.objects.filter(modul_ulangan=False).first()
        if self.fan is None:
            self.fan = KasbFani.objects.create(nom="Elektrotexnika fani", yonalish=yonalish, tartib=9)
        self.fan.panel = {
            'natijalar': [{'id': 'n1', 'raqam': 1, 'nom': "Natija"}],
            'indikatorlar': [{'id': 'i1', 'natija': 'n1', 'matn': "Zanjir indikatori"}],
        }
        self.fan.save()
        self.test_savoli = AmaliyMashq.objects.create(
            mavzu=self.mavzu, turi='test', sarlavha="1-savol", topshiriq="?", variantlar="a\nb",
            togri_javob=1, joylangan=False)
        self.topshiriq = AmaliyMashq.objects.create(
            mavzu=self.mavzu, turi='amaliy', sarlavha="Yashirin topshiriq", topshiriq="?", joylangan=False)
        user = User.objects.create_user('nodir', password='Parol12345!x')
        Profil.objects.update_or_create(user=user, defaults={'yonalish': yonalish})
        self.client.force_login(user)

    def test_joylanmaguncha_hech_narsa_korinmaydi(self):
        r = self.client.get(reverse('talaba:testlar'))
        self.assertEqual(r.context['guruhlar'], [])
        r = self.client.get(reverse('talaba:topshiriqlar'))
        self.assertEqual(r.context['guruhlar'], [])
        self.assertNotContains(r, "Yashirin topshiriq")
        r = self.client.get(reverse('accounts:kabinet'))
        self.assertEqual(r.context['vazifalar'], [])
        self.assertNotContains(r, "Yashirin topshiriq")
        self.assertEqual(self.client.get(reverse('talaba:topshiriq', args=[self.topshiriq.pk])).status_code, 404)
        self.assertRedirects(self.client.get(reverse('talaba:test', args=[self.mavzu.slug])),
                             reverse('talaba:testlar'))
        r = self.client.get(reverse('talaba:baholarim'))
        self.assertContains(r, "Hozircha baholar yo")

    def test_joylangani_fan_va_mavzu_bilan_chiqadi(self):
        AmaliyMashq.objects.update(joylangan=True)
        self.FanResursi.objects.create(fan=self.fan, indikator='i1', bolim='test', sarlavha="Zanjir testi",
                                       havola="https://example.com/t")
        r = self.client.get(reverse('talaba:testlar'))
        self.assertContains(r, "Protsessor mavzusi")
        self.assertContains(r, self.fan.nom)
        self.assertContains(r, "Zanjir testi")
        self.assertContains(r, "Zanjir indikatori")
        r = self.client.get(reverse('talaba:topshiriqlar'))
        self.assertContains(r, "Yashirin topshiriq")
        r = self.client.get(reverse('accounts:kabinet'))
        self.assertContains(r, "Yashirin topshiriq")
        self.assertContains(r, "Zanjir testi")

    def test_oqituvchi_saqlasa_korinadi(self):
        from panel.forms import MashqForm
        forma = MashqForm({'turi': 'amaliy', 'sarlavha': "Yashirin topshiriq", 'topshiriq': "?", 'tartib': 1},
                          mavzu=self.mavzu, instance=self.topshiriq)
        self.assertTrue(forma.is_valid(), forma.errors)
        forma.save()
        self.topshiriq.refresh_from_db()
        self.assertTrue(self.topshiriq.joylangan)
