from django.contrib.auth.models import User
from django.test import TestCase

from akademik.forms import YonalishForm
from akademik.models import MAKS_FAN, MAKS_YONALISH, Fan, Yonalish
from core.forms import KasbFaniForm
from core.models import KasbFani


class YonalishMenyuTest(TestCase):
    def setUp(self):
        self.asosiy = Yonalish.objects.get(kodi='30610403')
        self.yangi = Yonalish.objects.create(kodi='11111111', nomi="Yangi dastur")

    def forma(self, nom, yonalish):
        return KasbFaniForm({'nom': nom, 'soat': 30, 'tartib': 1, 'faol': 'on',
                             'yonalish': yonalish.pk if yonalish else ''})

    def test_mavjud_fanlar_asosiy_yonalishda(self):
        r = self.client.get('/')
        self.assertEqual(r.context['yonalish'], self.asosiy)
        self.assertEqual((len(r.context['kasb_fanlari']), r.context['fan_soat_jami']), (9, 1000))
        self.assertContains(r, 'Yangi dastur')                      # menyuda ikkala yo'nalish

    def test_yangi_fan_oz_yonalishida_chiqadi(self):
        self.assertTrue(self.forma("Robototexnika", self.yangi).save())
        r = self.client.get(f'/?yonalish={self.yangi.pk}')
        self.assertEqual([f.nom for f in r.context['kasb_fanlari']], ["Robototexnika"])
        self.assertEqual(r.context['fan_soat_jami'], 30)
        self.assertEqual(len(self.client.get('/').context['kasb_fanlari']), 9)

    def test_bosh_yonalish_va_notogri_parametr(self):
        r = self.client.get(f'/?yonalish={self.yangi.pk}')
        self.assertContains(r, "hali fan qo'shilmagan")
        for q in ('abc', '999999', ''):
            self.assertEqual(self.client.get(f'/?yonalish={q}').context['yonalish'], self.asosiy)

    def test_yonalish_tanlanmasa_asosiysi_qoyiladi(self):
        forma = self.forma("Yo'nalishsiz fan", None)
        self.assertTrue(forma.is_valid(), forma.errors)
        self.assertEqual(forma.save().yonalish, self.asosiy)

    def test_yonalish_fanlari_royxati_avtomatik_moslashadi(self):
        fan = self.forma("Robototexnika", self.yangi).save()
        self.assertEqual(Fan.objects.get(yonalish=self.yangi).soat, 30)
        fan.nom, fan.soat = "Robototexnika asoslari", 40
        fan.save()
        self.assertEqual(list(Fan.objects.filter(yonalish=self.yangi).values_list('nomi', 'soat')),
                         [("Robototexnika asoslari", 40)])
        fan.yonalish = self.asosiy
        fan.save()
        self.assertFalse(Fan.objects.filter(yonalish=self.yangi).exists())
        self.assertEqual(self.asosiy.fanlar.count(), 10)

    def test_yonalishda_50_tadan_ortiq_fan_qoshilmaydi(self):
        KasbFani.objects.bulk_create([KasbFani(nom=f"Fan {i}", yonalish=self.yangi) for i in range(MAKS_FAN - 1)])
        self.assertTrue(self.forma("Ellikinchi", self.yangi).is_valid())
        self.forma("Ellikinchi", self.yangi).save()
        forma = self.forma("Ellik birinchi", self.yangi)
        self.assertFalse(forma.is_valid())
        self.assertIn('yonalish', forma.errors)

    def test_10_tadan_ortiq_yonalish_qoshilmaydi(self):
        for i in range(MAKS_YONALISH - 2):
            Yonalish.objects.create(nomi=f"Dastur {i}")
        self.assertFalse(YonalishForm({'nomi': "O'n birinchi", 'faol': 'on'}).is_valid())
        self.assertTrue(YonalishForm({'nomi': self.yangi.nomi, 'faol': 'on'}, instance=self.yangi).is_valid())

    def test_admin_sahifalari(self):
        self.client.force_login(User.objects.create_superuser('boss', 'b@e.uz', 'Kuchli-Parol-2026'))
        self.assertContains(self.client.get('/'), "yn-band--yangi")
        for url in ('/superadmin/kontent/kasb_fanlari/', f'/superadmin/kontent/kasb_fanlari/?yonalish={self.asosiy.pk}',
                    '/superadmin/kontent/kasb_fanlari/yangi/', '/superadmin/kontent/yonalishlar/',
                    '/oqituvchi/fanlar/'):
            self.assertEqual(self.client.get(url).status_code, 200, url)
