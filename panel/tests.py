import shutil
import tempfile
from pathlib import Path

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Profil
from courses.models import (
    Adabiyot, BaholashIndikatori, BaholashKriteriyasi, ImtihonTalabi, Material, Mavzu, Modul, OqitishNatijasi,
)
from courses.tests import sintetik_dastur

PAROL = 'Kuchli-Parol-2026'
MEDIA = tempfile.mkdtemp()


def foydalanuvchi(login, rol, tasdiq=True):
    u = User.objects.create_user(login, password=PAROL, first_name=login)
    Profil.objects.create(user=u, rol=rol, tasdiqlangan=tasdiq, guruh='KT-1', kurs=1)
    return u


class KirishHuquqiTest(TestCase):
    def test_mehmon_kirish_sahifasiga(self):
        r = self.client.get(reverse('panel:bosh'))
        self.assertRedirects(r, reverse('accounts:kirish') + '?next=/oqituvchi/')

    def test_talaba_kira_olmaydi(self):
        foydalanuvchi('t1', 'talaba')
        self.client.login(username='t1', password=PAROL)
        self.assertRedirects(self.client.get(reverse('panel:bosh')), reverse('accounts:kabinet'))

    def test_tasdiqlanmagan_oqituvchi_kira_olmaydi(self):
        foydalanuvchi('o1', 'oqituvchi', tasdiq=False)
        self.client.login(username='o1', password=PAROL)
        self.assertRedirects(self.client.get(reverse('panel:bosh')), reverse('accounts:kabinet'))

    def test_tasdiqlangan_oqituvchi_kiradi(self):
        foydalanuvchi('o2', 'oqituvchi')
        self.client.login(username='o2', password=PAROL)
        self.assertEqual(self.client.get(reverse('panel:bosh')).status_code, 200)


@override_settings(MEDIA_ROOT=MEDIA)
class OqituvchiJarayoniTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        foydalanuvchi('oqit', 'oqituvchi')
        self.client.login(username='oqit', password=PAROL)

    def test_noldan_dastur_tuzish(self):
        # 1. Natija pasportsiz qo'shilmaydi
        self.assertRedirects(self.client.get(reverse('panel:natija_yangi')), reverse('panel:pasport'))

        # 2. Pasport
        r = self.client.post(reverse('panel:pasport'), {
            'modul_nomi': "Kompyuter tizimlari", 'mutaxassislik_kodi': '30610403',
            'nazariy_soat': 2, 'amaliy_soat': 2, 'laboratoriya_soat': 0, 'ishlab_chiqarish_soat': 0, 'mustaqil_soat': 1,
        })
        self.assertRedirects(r, reverse('panel:bosh'))
        self.assertEqual(Modul.joriy().modul_nomi, "Kompyuter tizimlari")

        # 3. Natija -> indikatorga o'tish
        r = self.client.post(reverse('panel:natija_yangi'), {'raqami': 1, 'matni': "Xavfsizlikka rioya qiladi.", 'va_indikator': '1'})
        natija = OqitishNatijasi.objects.get(raqami=1)
        self.assertRedirects(r, reverse('panel:indikator_yangi') + f'?natija={natija.pk}')
        r = self.client.get(reverse('panel:indikator_yangi') + f'?natija={natija.pk}')
        self.assertContains(r, 'value="1.1"')                      # kod avtomatik taklif

        # Takroriy natija raqami rad etiladi
        r = self.client.post(reverse('panel:natija_yangi'), {'raqami': 1, 'matni': "Boshqa"})
        self.assertContains(r, "allaqachon mavjud")

        # 4. Indikator + 4 kriteriya
        r = self.client.post(reverse('panel:indikator_yangi'), {
            'natija': natija.pk, 'kodi': '1.1', 'matni': "Qoidalarni qo'llash",
            'k5': "A'lo", 'k4': "Yaxshi", 'k3': "Qoniqarli", 'k2': "Qoniqarsiz", 'va_mavzu': '1',
        })
        ind = BaholashIndikatori.objects.get(kodi='1.1')
        self.assertRedirects(r, reverse('panel:mavzu_yangi') + f'?indikator={ind.pk}')
        self.assertEqual(ind.kriteriyalar.count(), 4)

        # Noto'g'ri kod (natijaga mos emas)
        r = self.client.post(reverse('panel:indikator_yangi'), {'natija': natija.pk, 'kodi': '2.1', 'matni': 'x'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(BaholashIndikatori.objects.filter(kodi='2.1').exists())

        # Kriteriyani bo'shatish — o'chiriladi
        self.client.post(reverse('panel:indikator', args=[ind.pk]), {
            'natija': natija.pk, 'kodi': '1.1', 'matni': "Qoidalarni qo'llash", 'k5': "A'lo", 'k4': "Yaxshi", 'k3': "Qoniqarli", 'k2': '',
        })
        self.assertEqual(ind.kriteriyalar.count(), 3)

        # 5. Mavzu (bayon bilan)
        r = self.client.post(reverse('panel:mavzu_yangi'), {
            'indikator': ind.pk, 'tartib': 1, 'mashgulot_turi': 'nazariy', 'soat': 2,
            'nomi': "Mehnat muhofazasi", 'holati': 'qoralama',
            'maqsad': "Maqsad", 'reja': "1. Band\n2. Band", 'bayon': '<p>Bayon</p><script>x</script>', 'nazorat_savollari': "1?",
        })
        mavzu = Mavzu.objects.get(tartib=1)
        self.assertRedirects(r, reverse('panel:mavzu', args=[mavzu.pk]))
        self.assertEqual(mavzu.bayon, '<p>Bayon</p>')
        r = self.client.get(reverse('panel:mavzu', args=[mavzu.pk]))
        self.assertContains(r, 'boy_matn.js')
        self.assertContains(r, 'Yangi material qo')

        # 6. Material: fayl va havola
        r = self.client.post(reverse('panel:material_qoshish', args=[mavzu.pk]), {
            'turi': 'taqdimot', 'sarlavha': "Taqdimot", 'tartib': 1,
            'fayl': SimpleUploadedFile('dars.pptx', b'x' * 100),
        })
        self.assertRedirects(r, reverse('panel:mavzu', args=[mavzu.pk]) + '#materiallar', fetch_redirect_response=False)
        self.client.post(reverse('panel:material_qoshish', args=[mavzu.pk]), {
            'turi': 'video', 'sarlavha': "Video", 'tartib': 2, 'havola': 'https://youtube.com/watch?v=1',
        })
        self.assertEqual(mavzu.materiallar.count(), 2)
        # Taqiqlangan kengaytma
        r = self.client.post(reverse('panel:material_qoshish', args=[mavzu.pk]), {
            'turi': 'qoshimcha', 'sarlavha': "Virus", 'tartib': 3, 'fayl': SimpleUploadedFile('a.exe', b'x'),
        })
        self.assertEqual(r.status_code, 200)
        self.assertEqual(mavzu.materiallar.count(), 2)
        # O'chirish
        m = mavzu.materiallar.get(turi='video')
        self.client.post(reverse('panel:material_ochirish', args=[m.pk]))
        self.assertEqual(mavzu.materiallar.count(), 1)

        # 6a. Glossariy
        self.client.post(reverse('panel:atama_qoshish', args=[mavzu.pk]), {
            'atama': 'Kesh', 'inglizcha': 'Cache', 'tarifi': "Tezkor bufer xotira",
        })
        r = self.client.post(reverse('panel:atama_qoshish', args=[mavzu.pk]), {'atama': '', 'tarifi': ''})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(mavzu.atamalar.count(), 1)
        self.assertContains(self.client.get(f'/mavzu/{mavzu.slug}/glossariy/'), 'Kesh')
        self.client.post(reverse('panel:atama_ochirish', args=[mavzu.atamalar.get().pk]))
        self.assertEqual(mavzu.atamalar.count(), 0)

        # 7. Holatni almashtirish
        self.client.post(reverse('panel:mavzu_holat', args=[mavzu.pk]))
        mavzu.refresh_from_db()
        self.assertEqual(mavzu.holati, 'tayyor')

        # 8. Ro'yxatlar va sahifalar
        self.client.post(reverse('panel:royxat', args=['imtihon']), {'turi': 'nazariy', 'tartib': 1, 'matni': "Talab"})
        self.client.post(reverse('panel:royxat', args=['adabiyot']), {'turi': 'asosiy', 'tartib': 1, 'matni': "Kitob", 'havola': ''})
        self.assertEqual((ImtihonTalabi.objects.count(), Adabiyot.objects.count()), (1, 1))
        a = Adabiyot.objects.get()
        self.client.post(reverse('panel:royxat_tahrir', args=['adabiyot', a.pk]), {'ochirish': '1'})
        self.assertEqual(Adabiyot.objects.count(), 0)
        for url in ('panel:bosh', 'panel:mavzular', 'panel:import', 'panel:pasport'):
            self.assertEqual(self.client.get(reverse(url)).status_code, 200, url)
        self.assertEqual(self.client.get(reverse('panel:mavzular') + '?natija=1&turi=nazariy&holat=tayyor&q=Mehnat').context['mavzular'].count(), 1)

        # 9. O'chirish: natija -> indikatorlar o'chadi, mavzu qoladi
        r = self.client.get(reverse('panel:natija_ochirish', args=[natija.pk]))
        self.assertContains(r, "o&#x27;chirilmaydi")
        self.client.post(reverse('panel:natija_ochirish', args=[natija.pk]))
        self.assertFalse(BaholashIndikatori.objects.exists())
        self.assertFalse(BaholashKriteriyasi.objects.exists())
        mavzu.refresh_from_db()
        self.assertIsNone(mavzu.indikator)
        self.assertEqual(Material.objects.count(), 1)

    def test_excel_import_brauzer_orqali(self):
        papka = Path(tempfile.mkdtemp())
        try:
            fayl = papka / 'dastur.xlsx'
            sintetik_dastur(fayl)
            with open(fayl, 'rb') as fh:
                r = self.client.post(reverse('panel:import'), {'fayl': SimpleUploadedFile('dastur.xlsx', fh.read())})
            self.assertContains(r, "QURUQ REJIM")
            self.assertEqual(Mavzu.objects.count(), 0)             # hali yozilmagan
            r = self.client.post(reverse('panel:import'), {'tasdiqlash': '1'})
            self.assertContains(r, "Import yakunlandi")
            self.assertEqual(Mavzu.objects.count(), 48)
            self.assertEqual(OqitishNatijasi.objects.count(), 5)
            # Shablon yuklab olish
            r = self.client.get(reverse('panel:shablon'))
            self.assertEqual(r.status_code, 200)
            self.assertIn('attachment', r['Content-Disposition'])
            # Noto'g'ri format
            r = self.client.post(reverse('panel:import'), {'fayl': SimpleUploadedFile('a.csv', b'x')})
            self.assertContains(r, "Faqat .xlsx")
        finally:
            shutil.rmtree(papka, ignore_errors=True)


@override_settings(MEDIA_ROOT=MEDIA)
class ResurslarMarkaziTest(TestCase):
    def setUp(self):
        foydalanuvchi('oqit', 'oqituvchi')
        self.client.login(username='oqit', password=PAROL)
        self.m = Mavzu.objects.create(tartib=1, nomi="Protsessor tuzilishi")
        self.url = lambda b: reverse('panel:resurs_bolim', args=[self.m.pk, b])

    def test_jadval_va_barcha_bolimlar(self):
        from courses.bolimlar import BOLIMLAR
        r = self.client.get(reverse('panel:resurs_jadval'))
        self.assertEqual(r.status_code, 200)
        for b in BOLIMLAR:
            self.assertContains(r, self.url(b['slug']))
            self.assertEqual(self.client.get(self.url(b['slug'])).status_code, 200, b['slug'])
        self.assertEqual(self.client.get(self.url('yoq')).status_code, 404)

    def test_kop_fayl_va_tahrir(self):
        r = self.client.post(self.url('media'), {
            'amal': 'kop_fayl', 'turi': 'video',
            'fayllar': [SimpleUploadedFile('dars_1.mp4', b'x' * 50), SimpleUploadedFile('dars_2.mp3', b'x' * 50),
                        SimpleUploadedFile('virus.exe', b'x')],
        })
        self.assertRedirects(r, self.url('media'))
        self.assertEqual(self.m.materiallar.count(), 2)
        self.assertTrue(self.m.materiallar.filter(sarlavha='dars 1', turi='video').exists())
        # Boshqa bo'lim turi qabul qilinmaydi -> birinchi tur
        self.client.post(self.url('taqdimot'), {'amal': 'kop_fayl', 'turi': 'video',
                                                'fayllar': [SimpleUploadedFile('slayd.pptx', b'x')]})
        self.assertEqual(self.m.materiallar.get(sarlavha='slayd').turi, 'taqdimot')
        # Tahrirlash
        mat = self.m.materiallar.get(sarlavha='dars 1')
        self.client.post(self.url('media') + f'?tahrir=material-{mat.pk}', {
            'amal': 'material', 'tahrir': f'material-{mat.pk}', 'turi': 'video', 'sarlavha': "1-video dars", 'tartib': 1,
        })
        mat.refresh_from_db()
        self.assertEqual(mat.sarlavha, "1-video dars")
        self.assertTrue(mat.fayl)
        # O'chirish
        self.client.post(self.url('media'), {'amal': 'ochirish', 'obyekt': f'material-{mat.pk}'})
        self.assertFalse(Material.objects.filter(pk=mat.pk).exists())

    def test_glossariy_ommaviy(self):
        self.client.post(self.url('glossariy'), {
            'amal': 'atama_ommaviy',
            'matn': "RAM — tezkor xotira\nWi-Fi — simsiz tarmoq\nBIOS - asosiy tizim\nCPU: protsessor",
        })
        self.assertEqual(sorted(self.m.atamalar.values_list('atama', flat=True)), ['BIOS', 'CPU', 'RAM', 'Wi-Fi'])
        r = self.client.post(self.url('glossariy'), {'amal': 'atama_ommaviy', 'matn': "ajratuvchisiz qator"})
        self.assertContains(r, "ajratuvchi topilmadi")
        self.assertContains(self.client.get(f'/mavzu/{self.m.slug}/glossariy/'), 'Wi-Fi')

    def test_amaliy_mashq_va_test(self):
        self.client.post(self.url('baholash'), {
            'amal': 'mashq', 'turi': 'amaliy', 'sarlavha': "Kompyuterni yig'ish", 'tartib': 1,
            'topshiriq': "Tizim blokini yig'ing", 'bajarish_tartibi': "Korpusni oching\nPlatani o'rnating",
        })
        r = self.client.post(self.url('baholash'), {
            'amal': 'mashq', 'turi': 'test', 'sarlavha': "1-savol", 'tartib': 2,
            'topshiriq': "RAM nima?", 'variantlar': "Tezkor xotira\nProtsessor", 'togri_javob': 5,
        })
        self.assertEqual(r.status_code, 200)                       # noto'g'ri variant raqami
        self.client.post(self.url('baholash'), {
            'amal': 'mashq', 'turi': 'test', 'sarlavha': "1-savol", 'tartib': 2,
            'topshiriq': "RAM nima?", 'variantlar': "Tezkor xotira\nProtsessor", 'togri_javob': 1,
        })
        self.assertEqual(self.m.mashqlar.count(), 2)
        r = self.client.get(f'/mavzu/{self.m.slug}/baholash/')
        self.assertContains(r, "Platani o&#x27;rnating")
        # O'qituvchi to'g'ri variantni belgilangan holda ko'radi (data-togri sahifaga chiqmaydi)
        self.assertContains(r, 'test-variant is-ok')
        self.assertNotContains(r, 'data-togri')

    def test_url_havolalar(self):
        r = self.client.post(self.url('media'), {
            'amal': 'kop_fayl', 'turi': 'video',
            'havolalar': "https://www.youtube.com/watch?v=dQw4w9WgXcQ\nProtsessor videosi | youtu.be/abcdefghijk",
        })
        self.assertRedirects(r, self.url('media'))
        self.assertEqual(self.m.materiallar.count(), 2)
        v = self.m.materiallar.get(sarlavha='Protsessor videosi')
        self.assertEqual((v.havola, v.youtube_id), ('https://youtu.be/abcdefghijk', 'abcdefghijk'))
        self.assertTrue(self.m.materiallar.filter(sarlavha='youtube.com').exists())
        r = self.client.post(self.url('media'), {'amal': 'kop_fayl', 'turi': 'video', 'havolalar': "bu havola emas"})
        self.assertContains(r, "noto&#x27;g&#x27;ri")
        # Fayl va havola birga
        self.client.post(self.url('media'), {'amal': 'kop_fayl', 'turi': 'video', 'havolalar': "https://example.com/v",
                                             'fayllar': [SimpleUploadedFile('dars.mp4', b'x')]})
        self.assertEqual(self.m.materiallar.count(), 4)
        # Bo'sh yuborilsa — xabar, hech narsa qo'shilmaydi
        self.client.post(self.url('media'), {'amal': 'kop_fayl', 'turi': 'video', 'havolalar': ''})
        self.assertEqual(self.m.materiallar.count(), 4)
        self.assertContains(self.client.get(f'/mavzu/{self.m.slug}/media/'), 'youtube-nocookie.com/embed/abcdefghijk')
        # Atama va mashq havolasi
        self.client.post(self.url('glossariy'), {'amal': 'atama', 'atama': 'RAM', 'tarifi': 'Xotira',
                                                 'havola': 'https://uz.wikipedia.org/wiki/RAM'})
        self.assertContains(self.client.get(f'/mavzu/{self.m.slug}/glossariy/'), 'https://uz.wikipedia.org/wiki/RAM')
        self.client.post(self.url('baholash'), {'amal': 'mashq', 'turi': 'amaliy', 'sarlavha': 'Simulyator',
                                                'topshiriq': 'Bajaring', 'tartib': 1, 'havola': 'https://example.com/sim'})
        self.assertContains(self.client.get(f'/mavzu/{self.m.slug}/baholash/'), 'https://example.com/sim')

    def test_kop_ochirish_va_almashtirish(self):
        self.client.post(self.url('media'), {'amal': 'kop_fayl', 'turi': 'video', 'fayllar': [
            SimpleUploadedFile('a.mp4', b'x'), SimpleUploadedFile('b.mp4', b'x'), SimpleUploadedFile('c.mp4', b'x')]})
        self.client.post(self.url('taqdimot'), {'amal': 'kop_fayl', 'turi': 'taqdimot',
                                                'fayllar': [SimpleUploadedFile('s.pptx', b'x')]})
        self.assertEqual(self.m.materiallar.count(), 4)
        a, b = self.m.materiallar.filter(turi='video')[:2]
        yol = Path(a.fayl.path)
        self.assertTrue(yol.exists())
        r = self.client.post(self.url('media'), {'amal': 'ochirish_kop', 'tur': 'material', 'rejim': 'tanlangan',
                                                 'tanlangan': [a.pk, b.pk]})
        self.assertRedirects(r, self.url('media'))
        self.assertEqual(self.m.materiallar.filter(turi='video').count(), 1)
        self.assertFalse(yol.exists())                                  # fayl diskdan ham o'chdi
        # Boshqa bo'limdagi material shu bo'lim orqali o'chirilmaydi
        s = self.m.materiallar.get(turi='taqdimot')
        self.client.post(self.url('media'), {'amal': 'ochirish_kop', 'tur': 'material', 'rejim': 'tanlangan', 'tanlangan': [s.pk]})
        self.assertTrue(Material.objects.filter(pk=s.pk).exists())
        # Almashtirish: eski video o'chadi, yangisi qoladi, taqdimotga tegilmaydi
        self.client.post(self.url('media'), {'amal': 'kop_fayl', 'turi': 'video', 'almashtirish': '1',
                                             'havolalar': 'https://youtu.be/abcdefghijk'})
        self.assertEqual(list(self.m.materiallar.filter(turi='video').values_list('havola', flat=True)),
                         ['https://youtu.be/abcdefghijk'])
        self.assertTrue(Material.objects.filter(pk=s.pk).exists())
        # Hammasini o'chirish (glossariy)
        self.client.post(self.url('glossariy'), {'amal': 'atama_ommaviy', 'matn': "A — 1\nB — 2"})
        self.client.post(self.url('glossariy'), {'amal': 'ochirish_kop', 'tur': 'atama', 'rejim': 'hammasi'})
        self.assertEqual(self.m.atamalar.count(), 0)
        self.assertContains(self.client.get(self.url('media')), 'Tanlanganlarni o')
