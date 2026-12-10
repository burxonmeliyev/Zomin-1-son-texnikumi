import json
from pathlib import Path

from django.test import TestCase

from core.fan_xizmat import barcha_fanlar

MANBA = json.loads((Path(__file__).parent / 'fan_kriteriyalar.json').read_text(encoding='utf-8'))


class BaholashKriteriyalariTest(TestCase):
    def test_har_indikator_oz_kriteriyasiga_ega(self):
        fanlar = {f.nom: f for f in barcha_fanlar()}
        for nom, kutilgan in MANBA.items():
            indikatorlar = {i.kodi: i for n in fanlar[nom].natijalar for i in n.indikatorlar}
            self.assertEqual(set(indikatorlar), set(kutilgan), nom)
            for kod, baholar in kutilgan.items():
                korsatilgan = {str(b): matn for _, b, matn in indikatorlar[kod].kriteriyalar}
                self.assertEqual(set(korsatilgan), set(baholar), f'{nom} {kod}')

    def test_mavzuning_baholash_bolimida_jadval_chiqadi(self):
        for fan in barcha_fanlar():
            if fan.nom not in MANBA:
                continue
            mavzu = next(m for m in fan.mavzular if m.indikator_kodi)
            r = self.client.get(f'/fan/{fan.slug}/mavzu/{mavzu.tartib}/baholash/')
            self.assertContains(r, 'class="criteria-table"', count=1, msg_prefix=fan.nom)
            self.assertContains(r, 'grade--2', msg_prefix=fan.nom)

    def test_natija_sahifasida_jadval_chiqadi(self):
        fan = next(f for f in barcha_fanlar() if f.nom == 'Elektrotexnika va elektronika')
        r = self.client.get(f'/fan/{fan.slug}/natija/1/')
        self.assertContains(r, 'class="criteria-table"', count=2)
        self.assertContains(r, 'grade--5', count=2)
        self.assertNotContains(r, 'hali kiritilmagan')
