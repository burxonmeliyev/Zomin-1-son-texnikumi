"""Fan sahifalari: har bir fan sahifasi ochiladi, natijalar faqat shu fanga tegishli, raqamlar mos keladi."""

import json

from django.test import TestCase
from django.urls import reverse

from courses.models import BaholashIndikatori, Mavzu, Modul, OqitishNatijasi
from courses.statistika import yuklama_segmentlari

from .fan_xizmat import barcha_fanlar, fan_malumoti, fan_slug_xaritasi
from .models import KasbFani

PANEL = {
    'soat': {'nazariy': 20, 'amaliy': 20, 'mustaqil': 10},
    'natijalar': [{'id': 'n1', 'raqam': 1, 'nom': 'Birinchi natija'}, {'id': 'n2', 'raqam': 2, 'nom': 'Ikkinchi natija'}],
    'indikatorlar': [{'id': 'i1', 'natija': 'n1', 'matn': 'Indikator A', 'ball': 5},
                     {'id': 'i2', 'natija': 'n2', 'matn': 'Indikator B', 'ball': 5}],
    'mavzular': [
        {'id': 'm1', 'nom': 'Nazariy: Kirish', 'soat': 10, 'natija': 'n1', 'holat': 'tayyor'},
        {'id': 'm2', 'nom': 'Amaliy: Mashq', 'soat': 20, 'natija': 'n1', 'holat': 'qoralama'},
        {'id': 'm3', 'nom': 'Nazariy: Davomi', 'soat': 10, 'natija': 'n2', 'holat': 'qoralama'},
        {'id': 'm4', 'nom': "Mustaqil ta'lim: Referat", 'soat': 10, 'natija': 'n2', 'holat': 'qoralama'},
    ],
    'resurslar': [{'id': 'r1', 'tur': 'havola', 'nom': 'Foydali', 'url': 'https://example.com'},
                  {'id': 'r2', 'tur': 'havola', 'nom': 'Xavfli', 'url': 'javascript:alert(1)'}],
}


class FanSahifalariTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Migratsiya 9 ta fanni yaratgan: ikkitasiga ma'lumot beramiz, bittasi modulli, qolganlari bo'sh
        cls.fanlar = list(KasbFani.objects.order_by('tartib', 'id'))
        cls.modulli = next(f for f in cls.fanlar if f.modul_ulangan)
        cls.json_fan = next(f for f in cls.fanlar if not f.modul_ulangan)
        cls.json_fan.soat = 40
        cls.json_fan.panel = PANEL
        cls.json_fan.save()
        cls.json_fan2 = [f for f in cls.fanlar if not f.modul_ulangan][1]
        cls.json_fan2.soat = 10
        cls.json_fan2.panel = {'soat': {'nazariy': 10}, 'natijalar': [{'id': 'x', 'raqam': 1, 'nom': 'Boshqa fan natijasi'}],
                               'mavzular': [{'id': 'y', 'nom': 'Nazariy: Boshqa', 'soat': 10, 'natija': 'x'}]}
        cls.json_fan2.save()

        modul = Modul.objects.create(modul_nomi="Test moduli", nazariy_soat=4, amaliy_soat=6, mustaqil_soat=2)
        n = OqitishNatijasi.objects.create(modul=modul, raqami=1, matni="Modul natijasi")
        ind = BaholashIndikatori.objects.create(natija=n, kodi='1.1', matni='Modul indikatori')
        for i, (t, s) in enumerate([('nazariy', 4), ('amaliy', 6), ('mustaqil', 2)], 1):
            Mavzu.objects.create(tartib=i, nomi=f'Modul mavzusi {i}', indikator=ind, mashgulot_turi=t, soat=s)
        cls.modulli.soat = 10
        cls.modulli.save()

    # ---- hamma fan sahifasi ochiladi ----
    def test_barcha_fan_va_natija_sahifalari_200(self):
        fanlar = barcha_fanlar()
        self.assertEqual(len(fanlar), len(self.fanlar))
        for f in fanlar:
            with self.subTest(fan=f.nom):
                self.assertEqual(self.client.get(f.url).status_code, 200)
                for n in f.natijalar:
                    self.assertEqual(self.client.get(f.natija_url(n.raqami)).status_code, 200)
                for m in f.mavzular:
                    r = self.client.get(m.url, follow=True)
                    self.assertEqual(r.status_code, 200)

    def test_bosh_sahifa_200_va_barcha_fan_oynalari_bir_xil(self):
        r = self.client.get(reverse('core:home'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="fanIchki"')
        qismlar = None
        for f in barcha_fanlar():
            with self.subTest(fan=f.nom):
                o = self.client.get(f.url + '?oyna=1')
                self.assertEqual(o.status_code, 200)
                self.assertNotContains(o, '<html')
                # barcha fanlarda bir xil bo'limlar
                belgilar = [x for x in ('class="kpis', 'id="natijalar"', 'id="tarkib"', 'id="yuklama"',
                                        'id="tayyorlik"', 'id="haqida"', 'id="muassasa"') if x in o.content.decode()]
                qismlar = qismlar or belgilar
                self.assertEqual(belgilar, qismlar)
        self.assertEqual(len(qismlar), 7)

    def test_pasportda_modul_qatorida_fan_nomi(self):
        for f in barcha_fanlar():
            with self.subTest(fan=f.nom):
                html = self.client.get(f.url + '?oyna=1').content.decode()
                self.assertRegex(html, r'<dt>Fan / modul</dt><dd>' + __import__('re').escape(f.nom.replace("'", '&#x27;')) + '</dd>')
                self.assertIn('akademik soat', html)

    def test_apostroflar_yagona(self):
        fan = self.json_fan
        fan.panel = {**fan.panel, 'natijalar': [{'id': 'n1', 'raqam': 1, 'nom': 'Qo’shimcha o’rnatadi'}]}
        fan.save()
        self.assertEqual(fan_malumoti(fan).natijalar[0].matni, "Qo'shimcha o'rnatadi")

    def test_bosh_fanlar_bor_bolsin_bosh_holat(self):
        KasbFani.objects.create(nom='Yangi sinov fani', soat=10, tartib=100)
        bosh = next(f for f in barcha_fanlar() if f.nom == 'Yangi sinov fani')
        r = self.client.get(bosh.url)
        self.assertContains(r, "Hozircha mavzular qo'shilmagan")

    # ---- natijalar faqat shu fanga tegishli ----
    def test_natija_faqat_shu_fanga_tegishli(self):
        a = fan_malumoti(self.json_fan)
        b = fan_malumoti(self.json_fan2)
        r = self.client.get(a.natija_url(1))
        self.assertContains(r, 'Birinchi natija')
        self.assertNotContains(r, 'Boshqa fan natijasi')
        self.assertNotContains(r, 'Nazariy: Boshqa')
        r = self.client.get(b.natija_url(1))
        self.assertContains(r, 'Boshqa fan natijasi')
        self.assertNotContains(r, 'Birinchi natija')

    def test_natija_mavzulari_faqat_shu_natijaniki(self):
        a = fan_malumoti(self.json_fan)
        self.assertEqual([m.nomi for m in a.natija(1).mavzular], ['Kirish', 'Mashq'])
        self.assertEqual([m.nomi for m in a.natija(2).mavzular], ['Davomi', 'Referat'])

    # ---- soat va hisoblar ----
    def test_soatlar_yigindisi(self):
        a = fan_malumoti(self.json_fan)
        s = a.mavzu_soatlari
        self.assertEqual((s['nazariy'], s['amaliy'], s['mustaqil']), (20, 20, 10))
        self.assertEqual(a.auditoriya_soat, 40)
        self.assertEqual(a.auditoriya_soat, a.soat)          # kartadagi soat = auditoriya soati
        self.assertEqual(a.jami_soat, 50)
        self.assertEqual(a.yuklama['jami'], 50)
        self.assertEqual(a.ogohlantirishlar, [])              # reja va mavzular mos
        self.assertEqual(a.natija(1).soatlar['jami'], 30)
        self.assertEqual(a.natija(2).soatlar['mustaqil'], 10)

    def test_har_mavzu_bitta_indikatorga_biriktiriladi(self):
        for f in barcha_fanlar():
            if f.modul:
                continue
            for n in f.natijalar:
                with self.subTest(fan=f.nom, natija=n.raqami):
                    if n.indikatorlar:
                        yigindi = sorted(m.tartib for i in n.indikatorlar for m in i.mavzular)
                        self.assertEqual(yigindi, sorted(m.tartib for m in n.mavzular))   # yo'qolmaydi, takrorlanmaydi

    def test_mazmunan_yaqin_indikatorga_biriktiriladi_va_ac_prefiks_olinadi(self):
        fan = self.json_fan2
        fan.panel = {'natijalar': [{'id': 'n', 'raqam': 1, 'nom': 'Natija'}],
                     'indikatorlar': [{'id': 'a', 'natija': 'n', 'matn': 'AC1.1 Qurilmalarni farqlash'},
                                      {'id': 'b', 'natija': 'n', 'matn': 'AC1.2 Operatsion tizimdan foydalanish'}],
                     'mavzular': [{'nom': 'Nazariy: Kompyuter qurilmalari', 'soat': 2, 'natija': 'n'},
                                  {'nom': 'Amaliy: Operatsion tizim interfeysi', 'soat': 2, 'natija': 'n'},
                                  {'nom': 'Amaliy: Boshqa mavzu', 'soat': 2, 'natija': 'n'}]}
        fan.save()
        n = fan_malumoti(fan).natijalar[0]
        self.assertEqual([i.matni for i in n.indikatorlar], ['Qurilmalarni farqlash', 'Operatsion tizimdan foydalanish'])
        self.assertEqual([[m.tartib for m in i.mavzular] for i in n.indikatorlar], [[1], [2, 3]])

    def test_natija_sahifasida_indikator_ichida_mavzu_va_kriteriya_bloki(self):
        a = fan_malumoti(self.json_fan)
        html = self.client.get(a.natija_url(1)).content.decode()
        self.assertIn('Kirish', html)
        self.assertEqual(html.count('class="criteria"'), 1)        # indikator ichida (kriteriya hali kiritilmagan holati)
        self.assertIn('hali kiritilmagan', html)

    def test_barcha_mavzu_va_7_bolim_sahifalari_200(self):
        """Har bir fanning har bir mavzusi va uning 7 bo'limi ochiladi; sarlavhada aynan shu fan va mavzu."""
        from courses.bolimlar import BOLIMLAR
        jami = 0
        for f in barcha_fanlar():
            for m in f.mavzular:
                r = self.client.get(m.url, follow=True)
                self.assertEqual(r.status_code, 200, m.url)
                if not f.modul:
                    self.assertEqual(len(r.context['bolimlar']), 7)
                    self.assertContains(r, f'{f.nom}'.replace("'", "&#x27;"))
                for b in BOLIMLAR:
                    url = (m.url if f.modul else m.url) + b['slug'] + '/'
                    if f.modul:
                        continue            # modulli fanning bo'limlari courses testlarida
                    r = self.client.get(url)
                    self.assertEqual(r.status_code, 200, url)
                    self.assertEqual(r.context['bolim']['slug'], b['slug'])
                    jami += 1
        self.assertGreater(jami, 0)

    def test_mavzu_bolim_404_va_modulli_fan_yonaltirish(self):
        a = fan_malumoti(self.json_fan)
        self.assertEqual(self.client.get(a.mavzular[0].url + 'yoq-bolim/').status_code, 404)
        m = fan_malumoti(self.modulli).mavzular[0]
        r = self.client.get(f"/fan/{fan_malumoti(self.modulli).slug}/mavzu/{m.tartib}/baholash/")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], f"/mavzu/{Mavzu.objects.get(tartib=m.tartib).slug}/baholash/")

    def test_mavzu_sahifasida_natija_va_indikator_havolasi(self):
        a = fan_malumoti(self.json_fan)
        html = self.client.get(a.mavzular[0].url).content.decode()
        self.assertIn('1-natija', html)
        self.assertIn('Indikator:', html)
        self.assertIn(f'href="{a.natija_url(1)}', html)

    def test_tayyorlik_bazadan_hisoblanadi(self):
        a = fan_malumoti(self.json_fan)
        self.assertEqual((a.mavzu_soni, a.tayyor_soni, a.tayyor_foiz), (4, 1, 25))
        mavzu = Mavzu.objects.first()
        self.assertEqual(fan_malumoti(self.modulli).tayyor_soni, 0)
        self.assertEqual(fan_malumoti(self.modulli).mavzu_soni, Mavzu.objects.count())
        self.assertTrue(mavzu)

    def test_reja_va_mavzu_farqi_ogohlantiriladi_lekin_oʻzgarmaydi(self):
        fan = self.json_fan2
        fan.panel = {**fan.panel, 'soat': {'nazariy': 30}}
        fan.save()
        self.addCleanup(lambda: None)
        f = fan_malumoti(fan)
        self.assertTrue(any('Nazariy' in o for o in f.ogohlantirishlar))
        fan.refresh_from_db()
        self.assertEqual(fan.panel['mavzular'][0]['soat'], 10)   # ma'lumot o'zgarmagan

    def test_modulli_fan_hisobi_bazadan(self):
        f = fan_malumoti(self.modulli)
        self.assertTrue(f.modul)
        self.assertEqual((f.auditoriya_soat, f.mustaqil_soat, f.jami_soat), (10, 2, 12))
        self.assertEqual(f.mavzu_soni, 3)

    def test_karta_va_ichki_raqamlar_bir_xil(self):
        r = self.client.get(reverse('core:home'))
        import re
        xom = re.search(r'data-fanlar="([^"]*)"', r.content.decode()).group(1)
        from html import unescape
        karta = {x['id']: x for x in json.loads(unescape(xom))}
        for f in barcha_fanlar():
            with self.subTest(fan=f.nom):
                k = karta[f.pk]
                self.assertEqual((k['mavzu'], k['natija'], k['soat'], k['tayyor']),
                                 (f.mavzu_soni, f.natija_soni, f.soat, f.tayyor_soni))

    # ---- marshrutlar ----
    def test_eski_natija_manzili_yonaltiriladi(self):
        r = self.client.get('/dastur/natija/1/')
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r['Location'], fan_malumoti(self.modulli).natija_url(1))
        self.assertEqual(self.client.get('/dastur/natija/99/').status_code, 404)

    def test_notogri_manzillar_404(self):
        self.assertEqual(self.client.get('/fan/yoq-fan/').status_code, 404)
        a = fan_malumoti(self.json_fan)
        self.assertEqual(self.client.get(f'/fan/{a.slug}/natija/99/').status_code, 404)
        self.assertEqual(self.client.get(f'/fan/{a.slug}/mavzu/99/').status_code, 404)

    def test_sarlavha_va_breadcrumb_dinamik(self):
        a = fan_malumoti(self.json_fan)
        r = self.client.get(a.natija_url(2))
        self.assertContains(r, f'<title>2-natija — {a.nom}')
        self.assertContains(r, f'href="{a.url}"')
        self.assertContains(r, '2-natija</li>')

    def test_slug_noyob_va_bazaga_yozilmaydi(self):
        slugs = list(fan_slug_xaritasi().keys())
        self.assertEqual(len(slugs), len(set(slugs)))
        KasbFani.objects.create(nom=self.json_fan.nom, soat=1, tartib=99)
        slugs = list(fan_slug_xaritasi().keys())
        self.assertEqual(len(slugs), len(set(slugs)))

    def test_xavfli_havola_chiqmaydi(self):
        a = fan_malumoti(self.json_fan)
        urllar = [u for _, u in a.resurslar]
        self.assertIn('https://example.com', urllar)
        self.assertTrue(all(u.startswith(('http://', 'https://')) for u in urllar))
        self.assertNotContains(self.client.get(a.url), 'javascript:alert')

    def test_nofaol_fan_oddiy_foydalanuvchiga_404(self):
        f = self.json_fan2
        slug = fan_malumoti(f).slug
        f.faol = False
        f.save()
        self.assertEqual(self.client.get(f'/fan/{slug}/').status_code, 404)

    def test_donut_segmentlari(self):
        d = yuklama_segmentlari([{'nomi': 'a', 'rang': '#fff', 'soat': 30}, {'nomi': 'b', 'rang': '#000', 'soat': 10},
                                 {'nomi': 'c', 'rang': '#111', 'soat': 0}])
        self.assertEqual(d['jami'], 40)
        self.assertEqual([q['foiz'] for q in d['qismlar']], [75, 25])
