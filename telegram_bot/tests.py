"""
Telegram bot testlari. Tarmoqqa HECH QACHON chiqilmaydi: urllib.request.urlopen soxta (mock) bilan almashtiriladi.
Ishlatish:  python manage.py test telegram_bot
"""

import io
import json
import urllib.error
import urllib.request
from datetime import timedelta
from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profil
from akademik.models import Guruh, Yonalish
from core.models import KasbFani, Oqituvchi, SaytMalumoti
from courses.models import AmaliyMashq, Material, Mavzu, Modul
from superadmin.models import AmalJurnali
from talaba.models import TestUrinish, TopshiriqJavobi

from . import admin_bot, api, handlers
from .models import BildirishnomaJurnali, BoglashKodi, BotChat, BotSozlama, TelegramHisob, kod_hashi

User = get_user_model()
TOKEN = '123456:TEST-TOKEN-ABCdef'
SECRET = 'maxfiy_secret_qiymat-1234567890abcdef'
YOL = 'tasodifiy-maxfiy-yol-abcdef123456'
LOCMEM = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'telegram-test'}}
BOT = dict(
    TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_WEBHOOK_SECRET=SECRET, TELEGRAM_WEBHOOK_PATH=YOL,
    TELEGRAM_BOT_USERNAME='texnikum_test_bot', SAYT_URL='https://texnikum.test', TELEGRAM_FON_REJIM=False,
)
URL = f'/telegram/webhook/{YOL}/'
SARLAVHA = {'HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN': SECRET}


class _Javob:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        return b'{"ok": true, "result": true}'


class Soxta:
    """urllib.request.urlopen o'rnini bosadi: chaqiruvlarni yozib boradi, xohlasa xato beradi."""

    def __init__(self):
        self.chaqiruvlar = []
        self.xato = None

    def __call__(self, so_rov, timeout=None):
        assert timeout == 5, "Har bir chaqiruvda timeout=5 bo'lishi kerak"
        self.chaqiruvlar.append((so_rov.full_url.rsplit('/', 1)[1], json.loads(so_rov.data), so_rov.full_url))
        if self.xato:
            raise self.xato
        return _Javob()

    @property
    def xabarlar(self):
        return [(d['chat_id'], d['text']) for m, d, _ in self.chaqiruvlar if m == 'sendMessage']

    def matnlar(self, chat_id=None):
        return [t for c, t in self.xabarlar if chat_id is None or c == chat_id]


def http_xato(kod, tavsif):
    return urllib.error.HTTPError(
        'https://api.telegram.org/x', kod, tavsif, {},
        io.BytesIO(json.dumps({'ok': False, 'error_code': kod, 'description': tavsif}).encode()))


def update(matn, chat_id=1001, tur='private', username='ali_v'):
    return {'update_id': 1, 'message': {'message_id': 1, 'chat': {'id': chat_id, 'type': tur},
                                         'from': {'username': username}, 'text': matn}}


def yubor(data, c=None, **kw):
    """Webhookka POST (HTTPS bilan, to'g'ri secret)."""
    return (c or Client()).post(kw.pop('url', URL), data=data if isinstance(data, (bytes, str)) else json.dumps(data),
                                content_type='application/json', secure=True, **{**SARLAVHA, **kw})


class Asos(TestCase):
    """Umumiy tayyorgarlik: yo'nalishlar, guruhlar, talabalar, o'qituvchilar, o'quv dasturi."""

    def setUp(self):
        cache.clear()
        self.soxta = Soxta()
        for nishon, almashtirish in (('telegram_bot.api.ochish', self.soxta),
                                     ('telegram_bot.yuborish.time.sleep', mock.DEFAULT)):
            p = mock.patch(nishon, almashtirish)
            p.start()
            self.addCleanup(p.stop)

        self.y1 = Yonalish.objects.create(nomi="Kompyuter tizimlari")
        self.y2 = Yonalish.objects.create(nomi="Boshqa yo'nalish")
        self.g1 = Guruh.objects.create(nomi='KT-21', yonalish=self.y1, kurs=2)
        self.g2 = Guruh.objects.create(nomi='BY-11', yonalish=self.y2, kurs=1)
        modul = Modul.objects.create(modul_nomi="Kompyuter tizimlari")
        modul.yonalishlar.set([self.y1])                       # dastur faqat 1-yo'nalish uchun

        self.s1 = self.foydalanuvchi('s1', self.g1)
        self.s2 = self.foydalanuvchi('s2', self.g2)            # boshqa yo'nalish
        self.oqituvchi = self.foydalanuvchi('ustoz', None, rol='oqituvchi')
        self.y1.oqituvchilar.add(self.oqituvchi)
        self.boshqa_oqituvchi = self.foydalanuvchi('ustoz2', None, rol='oqituvchi')   # biriktirilmagan

    def foydalanuvchi(self, login, guruh, rol='talaba'):
        u = User.objects.create_user(login, first_name=login.title(), last_name='Testov')   # parolsiz: tez (force_login)
        Profil.objects.create(user=u, rol=rol, tasdiqlangan=True, oquv_guruhi=guruh,
                              guruh=guruh.nomi if guruh else '', kurs=guruh.kurs if guruh else None)
        return u

    def ulash(self, user, chat_id, yoqilgan=True):
        return TelegramHisob.objects.create(user=user, chat_id=chat_id, bildirishnoma_yoqilgan=yoqilgan)

    def mavzu(self, tartib=1, holati='tayyor'):
        return Mavzu.objects.create(tartib=tartib, nomi=f"Mavzu {tartib}", holati=holati)


@override_settings(**BOT)
class WebhookTest(Asos):
    def test_notogri_secret_403(self):
        for secret in ("noto'g'ri", '', SECRET + 'x', 'тест'):
            self.assertEqual(yubor(update('/start'), HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=secret).status_code, 403, secret)
        r = Client().post(URL, data='{}', content_type='application/json', secure=True)     # sarlavhasiz
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.soxta.chaqiruvlar, [])

    def test_403_javobida_tafsilot_yoq(self):
        r = yubor(update('/start'), HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN='x')
        self.assertNotIn(SECRET.encode(), r.content)
        self.assertNotIn(YOL.encode(), r.content)

    def test_notogri_yol_404(self):
        self.assertEqual(yubor(update('/start'), url='/telegram/webhook/boshqa-yol-1234567890abc/').status_code, 404)

    def test_faqat_post(self):
        self.assertEqual(self.client.get(URL, secure=True).status_code, 405)
        self.assertEqual(self.client.put(URL, secure=True).status_code, 405)

    def test_togri_yol_va_secret_200(self):
        r = yubor(update('/start'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(self.soxta.xabarlar), 1)
        self.assertEqual(self.soxta.chaqiruvlar[0][1]['parse_mode'], 'HTML')

    def test_notogri_json_400_va_katta_tana_413(self):
        self.assertEqual(yubor('{buzuq json').status_code, 400)
        self.assertEqual(yubor('[1, 2]').status_code, 400)
        self.assertEqual(yubor(b'\xff\xfe').status_code, 400)
        self.assertEqual(yubor(update('x' * 70000)).status_code, 413)

    def test_begona_update_turi_jim_200(self):
        for d in ({}, {'edited_message': {}}, {'message': 'matn'}, {'message': {'chat': {'id': 'abc', 'type': 'private'}}},
                  update('/start', tur='group')):
            self.assertEqual(yubor(d).status_code, 200)
        self.assertEqual(self.soxta.chaqiruvlar, [])

    def test_xato_bolsa_ham_200(self):
        with mock.patch('telegram_bot.views.handlers.ishla', side_effect=RuntimeError('boom')):
            self.assertEqual(yubor(update('/start')).status_code, 200)

    def test_csp_va_boshqa_sarlavhalar_buzilmaydi(self):
        r = yubor(update('/start'))
        self.assertIn("default-src 'self'", r.headers['Content-Security-Policy'])
        self.assertEqual(r.headers['X-Content-Type-Options'], 'nosniff')

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_https_redirect_va_proksi(self):
        c = Client()
        # oddiy http -> https ga yo'naltiriladi; Telegram esa https ga yuboradi
        r = c.post(URL, data='{}', content_type='application/json', **SARLAVHA)
        self.assertEqual(r.status_code, 301)
        self.assertEqual(yubor(update('/yordam')).status_code, 200)
        with override_settings(SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https')):
            r = c.post(URL, data=json.dumps(update('/yordam')), content_type='application/json',
                       HTTP_X_FORWARDED_PROTO='https', **SARLAVHA)
            self.assertEqual(r.status_code, 200)

    def test_csrf_tekshiruvi_webhookda_yoq(self):
        self.assertEqual(yubor(update('/yordam'), c=Client(enforce_csrf_checks=True)).status_code, 200)


@override_settings(**BOT)
class BuyruqlarTest(Asos):
    def javob(self, matn, chat_id=1001):
        self.soxta.chaqiruvlar.clear()
        self.assertEqual(yubor(update(matn, chat_id)).status_code, 200)
        return '\n---\n'.join(self.soxta.matnlar(chat_id))

    def test_start_va_yordam(self):
        t = self.javob('/start')
        self.assertIn('Assalomu alaykum', t)
        tugmalar = [t['text'] for q in self.soxta.chaqiruvlar[0][1]['reply_markup']['keyboard'] for t in q]
        self.assertIn(handlers.T_ULASH, tugmalar)
        self.assertNotIn(handlers.T_ADMIN, tugmalar)                # admin tugmasi begonaga ko'rinmaydi
        t = self.javob('/yordam')
        for b in ('/fanlar', '/oqituvchilar', '/aloqa', '/ulash', '/uzish', '/bildirishnoma', '/hisob'):
            self.assertIn(b, t)
        self.assertNotIn('burxon', t)
        self.assertIn('/oqituvchilar', self.javob('/yordam'))
        self.assertIn('/fanlar', self.javob('/yordam@texnikum_test_bot'))

    def test_fanlar_va_tugma(self):
        KasbFani.objects.all().delete()                    # migratsiyadagi boshlang'ich fanlar xalaqit bermasin
        fan = KasbFani.objects.create(nom="Kompyuter tizimlari", soat=120, tartib=1, tavsif='<p>Fan <b>haqida</b></p>',
                                      panel={'soat': {'nazariy': 40, 'amaliy': 80}})
        KasbFani.objects.create(nom="Yashirin fan", soat=10, tartib=2, faol=False)
        t = self.javob('/fanlar')
        self.assertIn('Kompyuter tizimlari', t)
        self.assertNotIn('Yashirin fan', t)
        d = self.soxta.chaqiruvlar[0][1]
        self.assertEqual(d['reply_markup']['inline_keyboard'][0][0]['callback_data'], f'fan:{fan.pk}')
        # tugma bosilganda: tafsilot
        self.soxta.chaqiruvlar.clear()
        r = yubor({'update_id': 2, 'callback_query': {
            'id': 'cb1', 'data': f'fan:{fan.pk}', 'from': {'username': 'ali'},
            'message': {'chat': {'id': 1001, 'type': 'private'}}}})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.soxta.chaqiruvlar[0][0], 'answerCallbackQuery')
        matn = self.soxta.matnlar()[0]
        self.assertIn('120 soat', matn)
        self.assertIn('Nazariy: 40', matn)
        self.assertNotIn('<p>', matn)                      # HTML teglar olib tashlangan

    def test_fan_tugmasi_yashirin_fanni_ochmaydi(self):
        f = KasbFani.objects.create(nom="Yashirin", soat=1, faol=False)
        self.assertIn('topilmadi', handlers.fan_tafsiloti(f.pk)[0].matn)
        self.assertEqual(handlers._callback('fan:abc'), [])
        self.assertEqual(handlers._callback("fan:1' OR 1=1"), [])

    def test_oqituvchilar_faqat_ochiq_maydonlar(self):
        Oqituvchi.objects.all().delete()
        Oqituvchi.objects.create(fish="Aliyev Vali", lavozim="Fan o'qituvchisi", fan="Dasturlash", tajriba=7)
        Oqituvchi.objects.create(fish="Yashirin Odam", lavozim="x", faol=False)
        t = self.javob('/oqituvchilar')
        self.assertIn('Aliyev Vali', t)
        self.assertIn('Dasturlash', t)
        self.assertIn('7 yil', t)
        self.assertNotIn('Yashirin Odam', t)
        Profil.objects.filter(user=self.oqituvchi).update(telefon='+998901234567')   # profil telefoni chiqmaydi
        self.assertNotIn('998901234567', self.javob('/oqituvchilar'))

    def test_matn_ekranlanadi_html_inyeksiyasi_yoq(self):
        Oqituvchi.objects.all().delete()
        Oqituvchi.objects.create(fish='<b>Hack</b> & <a href="x">q</a>', lavozim='<script>alert(1)</script>')
        t = self.javob('/oqituvchilar')
        self.assertNotIn('<script>', t)
        self.assertIn('&lt;script&gt;', t)
        self.assertIn('&lt;b&gt;Hack&lt;/b&gt; &amp;', t)

    def test_uzun_royxat_4096_chegarasida_bolinadi(self):
        Oqituvchi.objects.all().delete()
        for i in range(300):
            Oqituvchi.objects.create(fish=f"O'qituvchi {i} " + 'F' * 40, lavozim='L' * 60, fan='Fan ' * 10, tajriba=5)
        self.javob('/oqituvchilar')
        xabarlar = self.soxta.matnlar()
        self.assertGreater(len(xabarlar), 1)
        self.assertTrue(all(len(x) <= 4096 for x in xabarlar))
        self.assertTrue(all(x.count('<b>') == x.count('</b>') for x in xabarlar))     # teglar uzilmagan

    def test_aloqa(self):
        s = SaytMalumoti.load()
        s.manzil, s.telefon, s.email, s.ish_vaqti = "Zomin, Markaz ko'chasi 1", '+998 72 123 45 67', 'info@texnikum.uz', 'Du–Sha 8:00–17:00'
        s.save()
        t = self.javob('/aloqa')
        for q in ("Markaz ko'chasi", '+998 72 123 45 67', 'info@texnikum.uz', '8:00'):
            self.assertIn(q, t)

    def test_holat_ulanmaganga_yopiq(self):
        t = self.javob('/holat')
        self.assertIn('ulang', t)
        self.assertNotIn('Testov', t)

    def test_holat_ulangan_talabaga(self):
        self.ulash(self.s1, 1001)
        Profil.objects.filter(user=self.s1).update(telefon='+998901112233')
        t = self.javob('/holat')
        self.assertIn('Testov S1', t)
        self.assertIn('Kompyuter tizimlari', t)
        self.assertIn('KT-21', t)
        self.assertNotIn('901112233', t)                   # telefon chiqmaydi

    def test_nomalum_matn_va_buyruq(self):
        self.assertIn('/yordam', self.javob('salom, qalaysan'))
        self.assertIn('/yordam', self.javob('/yoq_buyruq'))
        self.assertIn('/yordam', self.javob('/' + 'x' * 5000))

    def test_ulash_uzish_bildirishnoma(self):
        _, kod = BoglashKodi.yarat(self.s1)
        self.assertIn('Ulandi', self.javob(f'/ulash {kod}'))
        h = TelegramHisob.objects.get(user=self.s1)
        self.assertEqual((h.chat_id, h.username, h.bildirishnoma_yoqilgan), (1001, 'ali_v', True))
        self.assertIn("o'chirildi", self.javob('/bildirishnoma'))
        h.refresh_from_db()
        self.assertFalse(h.bildirishnoma_yoqilgan)
        self.assertIn('yoqildi', self.javob('/bildirishnoma yoq'))
        self.assertIn("o'chirildi", self.javob('/uzish'))
        self.assertFalse(TelegramHisob.objects.filter(user=self.s1).exists())
        self.assertIn('ulang', self.javob('/bildirishnoma'))          # ulanmagan: yo'naltiriladi

    def test_start_deeplink_kod_bilan(self):
        _, kod = BoglashKodi.yarat(self.s1)
        self.assertIn('Ulandi', self.javob(f'/start {kod}'))
        self.assertTrue(TelegramHisob.objects.filter(user=self.s1, chat_id=1001).exists())

    def test_bot_parol_sorashmaydi(self):
        self.assertIn('HECH QACHON', self.javob('/yordam'))
        for matn in ('/start', '/yordam', '/ulash'):
            self.assertNotIn('parolingizni kiriting', self.javob(matn).lower())


@override_settings(**BOT, CACHES=LOCMEM)
class BoglashKodiTest(Asos):
    def bot(self, matn, chat_id):
        return handlers.ishla(update(matn, chat_id)).javoblar[0].matn

    def test_kod_faqat_hash_saqlanadi(self):
        obj, kod = BoglashKodi.yarat(self.s1)
        self.assertEqual(len(kod), 8)
        self.assertNotIn(kod, obj.kod_hash)
        self.assertEqual(obj.kod_hash, kod_hashi(kod))
        self.assertEqual(obj.kod_hash, kod_hashi(kod.lower()))
        self.assertFalse(BoglashKodi.objects.filter(kod_hash=kod).exists())

    def test_kod_10_daqiqada_eskiradi(self):
        obj, kod = BoglashKodi.yarat(self.s1)
        self.assertAlmostEqual((obj.amal_qilish_muddati - timezone.now()).total_seconds(), 600, delta=5)
        BoglashKodi.objects.filter(pk=obj.pk).update(amal_qilish_muddati=timezone.now() - timedelta(seconds=1))
        self.assertIn("muddati o'tgan", self.bot(f'/ulash {kod}', 7))
        self.assertFalse(TelegramHisob.objects.exists())

    def test_kod_bir_marta_ishlatiladi(self):
        _, kod = BoglashKodi.yarat(self.s1)
        self.assertIn('Ulandi', self.bot(f'/ulash {kod}', 7))
        self.assertIn("noto'g'ri yoki muddati o'tgan", self.bot(f'/ulash {kod}', 8))
        self.assertEqual(TelegramHisob.objects.count(), 1)
        self.assertEqual(TelegramHisob.objects.get().chat_id, 7)

    def test_yangi_kod_eskisini_bekor_qiladi(self):
        _, eski = BoglashKodi.yarat(self.s1)
        _, yangi = BoglashKodi.yarat(self.s1)
        self.assertIn("noto'g'ri", self.bot(f'/ulash {eski}', 7))
        self.assertIn('Ulandi', self.bot(f'/ulash {yangi}', 7))

    def test_boshqa_talabaning_chatini_boglash_urinishi(self):
        """chat_id bitta foydalanuvchiga: s1 ga ulangan chatdan s2 kodi bilan ulab bo'lmaydi."""
        self.ulash(self.s1, 555)
        _, kod2 = BoglashKodi.yarat(self.s2)
        self.assertIn('allaqachon', self.bot(f'/ulash {kod2}', 555))
        self.assertFalse(TelegramHisob.objects.filter(user=self.s2).exists())
        self.assertEqual(TelegramHisob.objects.get(chat_id=555).user, self.s1)
        self.assertIn('Ulandi', self.bot(f'/ulash {kod2}', 556))      # kod sarflanmagan: o'z chatidan ulay oladi

    def test_chat_unikalligi_bazada(self):
        from django.db import IntegrityError, transaction
        self.ulash(self.s1, 555)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.ulash(self.s2, 555)

    def test_notogri_kodlar_cheklanadi(self):
        for _ in range(5):
            self.assertIn("noto'g'ri", self.bot('/ulash ABCDEFGH', 9))
        _, kod = BoglashKodi.yarat(self.s1)
        self.assertIn("Juda ko'p", self.bot(f'/ulash {kod}', 9))       # blok: to'g'ri kod ham o'tmaydi
        self.assertFalse(TelegramHisob.objects.exists())

    def test_nofaol_foydalanuvchiga_ulanmaydi(self):
        _, kod = BoglashKodi.yarat(self.s1)
        User.objects.filter(pk=self.s1.pk).update(is_active=False)
        self.assertIn("noto'g'ri", self.bot(f'/ulash {kod}', 7))

    def test_qayta_ulash_chatni_almashtiradi(self):
        self.ulash(self.s1, 100)
        _, kod = BoglashKodi.yarat(self.s1)
        self.assertIn('Ulandi', self.bot(f'/ulash {kod}', 200))
        self.assertEqual(TelegramHisob.objects.get(user=self.s1).chat_id, 200)


@override_settings(**BOT, CACHES=LOCMEM)
class TezlikCheklovTest(Asos):
    def test_chat_daqiqasiga_20_xabar(self):
        natijalar = [handlers.ishla(update('/yordam', 42)) for _ in range(23)]
        self.assertTrue(all(n and n.javoblar for n in natijalar[:20]))
        self.assertIn("Juda tez", natijalar[20].javoblar[0].matn)       # 21-xabar: bir marta ogohlantirish
        self.assertIsNone(natijalar[21])                                # keyingilari — jim
        self.assertIsNone(natijalar[22])
        self.assertTrue(handlers.ishla(update('/yordam', 43)).javoblar)  # boshqa chatga ta'sir qilmaydi

    def test_webhook_orqali_cheklov_200_qaytaradi(self):
        for _ in range(25):
            self.assertEqual(yubor(update('/yordam', 77)).status_code, 200)
        self.assertEqual(len(self.soxta.xabarlar), 21)


@override_settings(**BOT)
class BildirishnomaTest(Asos):
    def setUp(self):
        super().setUp()
        self.h1 = self.ulash(self.s1, 11)
        self.h2 = self.ulash(self.s2, 22)                               # boshqa yo'nalish
        self.h_ustoz = self.ulash(self.oqituvchi, 33)
        self.h_ustoz2 = self.ulash(self.boshqa_oqituvchi, 44)

    def chatlar(self):
        return sorted(c for c, _ in self.soxta.xabarlar)

    def test_yangi_mavzu_faqat_togri_yonalish_talabasiga(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.mavzu(1, 'tayyor')
        self.assertEqual(self.chatlar(), [11])                          # s2 (boshqa yo'nalish) va o'qituvchilar olmaydi
        t = self.soxta.matnlar(11)[0]
        self.assertIn('Yangi mavzu', t)
        self.assertIn('Mavzu 1', t)
        self.assertIn('https://texnikum.test/', t)                      # SAYT_URL dan havola

    def test_qoralama_mavzu_xabar_bermaydi_tayyor_bolganda_beradi(self):
        with self.captureOnCommitCallbacks(execute=True):
            m = self.mavzu(1, 'qoralama')
        self.assertEqual(self.soxta.xabarlar, [])
        with self.captureOnCommitCallbacks(execute=True):
            m.holati = 'tayyor'
            m.save()
        self.assertEqual(self.chatlar(), [11])
        with self.captureOnCommitCallbacks(execute=True):               # qayta saqlash takror yubormaydi
            m.nomi = 'Yangi nom'
            m.save()
        self.assertEqual(self.chatlar(), [11])

    def test_mavzu_qayta_tayyor_qilinsa_takror_xabar_ketmaydi(self):
        with mock.patch('telegram_bot.bildirish.cache') as k:
            k.add.side_effect = [True, False]
            with self.captureOnCommitCallbacks(execute=True):
                m = self.mavzu(1)
            self.assertEqual(self.chatlar(), [11])
            with self.captureOnCommitCallbacks(execute=True):
                m.holati = 'qoralama'
                m.save()
                m.holati = 'tayyor'
                m.save()
        self.assertEqual(self.chatlar(), [11])                          # ikkinchi marta yuborilmadi

    def test_bildirishnomasi_ochirilgan_talaba_olmaydi(self):
        TelegramHisob.objects.filter(pk=self.h1.pk).update(bildirishnoma_yoqilgan=False)
        with self.captureOnCommitCallbacks(execute=True):
            self.mavzu(1)
        self.assertEqual(self.soxta.xabarlar, [])

    def test_yopiq_yonalish_talabasi_olmaydi(self):
        Yonalish.objects.filter(pk=self.y1.pk).update(faol=False)
        with self.captureOnCommitCallbacks(execute=True):
            self.mavzu(1)
        self.assertEqual(self.soxta.xabarlar, [])

    def test_material_tayyor_mavzuga_bir_marta(self):
        with self.captureOnCommitCallbacks(execute=True):
            m = self.mavzu(1)
        self.soxta.chaqiruvlar.clear()
        with mock.patch('telegram_bot.bildirish.cache') as k:
            k.add.side_effect = [True, False]
            with self.captureOnCommitCallbacks(execute=True):
                Material.objects.create(mavzu=m, turi='qoshimcha', sarlavha="Qo'llanma", havola='https://example.com')
                Material.objects.create(mavzu=m, turi='qoshimcha', sarlavha='Ikkinchisi', havola='https://example.com/2')
        self.assertEqual(self.chatlar(), [11])
        self.assertIn('Yangi material', self.soxta.matnlar(11)[0])

    def test_qoralama_mavzu_materiali_talabaga_bildirilmaydi(self):
        with self.captureOnCommitCallbacks(execute=True):
            m = self.mavzu(1, 'qoralama')
            Material.objects.create(mavzu=m, turi='qoshimcha', sarlavha='X', havola='https://example.com')
        self.assertEqual(self.soxta.xabarlar, [])

    def _mashq(self):
        with self.captureOnCommitCallbacks(execute=True):
            m = self.mavzu(1, 'qoralama')
        mashq = AmaliyMashq.objects.create(mavzu=m, turi='amaliy', sarlavha="Tarmoq <kabeli>", topshiriq='T', ball=10)
        self.soxta.chaqiruvlar.clear()
        return mashq

    def test_topshiriq_yuborilganda_oqituvchiga(self):
        mashq = self._mashq()
        with self.captureOnCommitCallbacks(execute=True):
            TopshiriqJavobi.objects.create(user=self.s1, mashq=mashq, matn='Javob')
        self.assertEqual(self.chatlar(), [33])                          # faqat yo'nalishga biriktirilgan o'qituvchi
        t = self.soxta.matnlar(33)[0]
        self.assertIn('Testov S1', t)
        self.assertIn('Tarmoq &lt;kabeli&gt;', t)                      # ekranlangan
        self.assertIn('/oqituvchi/', t)

    def test_topshiriq_baholanganda_talabaning_ozigagina(self):
        mashq = self._mashq()
        with self.captureOnCommitCallbacks(execute=True):
            j = TopshiriqJavobi.objects.create(user=self.s1, mashq=mashq, matn='Javob')
        self.soxta.chaqiruvlar.clear()
        with self.captureOnCommitCallbacks(execute=True):
            j.holati, j.baho, j.ball, j.izoh = 'baholangan', 5, 9, "Zo'r <i>ish</i>"
            j.baholangan = timezone.now()
            j.save()
        self.assertEqual(self.chatlar(), [11])
        t = self.soxta.matnlar(11)[0]
        self.assertIn('Baho: <b>5</b>', t)
        self.assertIn('Ball: 9/10', t)
        self.assertIn("Zo'r &lt;i&gt;ish&lt;/i&gt;", t)
        self.soxta.chaqiruvlar.clear()                                  # o'zgarmagan holatda qayta saqlash takror yubormaydi
        with self.captureOnCommitCallbacks(execute=True):
            j.save()
        self.assertEqual(self.soxta.xabarlar, [])

    def test_topshiriq_qaytarilganda(self):
        mashq = self._mashq()
        with self.captureOnCommitCallbacks(execute=True):
            j = TopshiriqJavobi.objects.create(user=self.s1, mashq=mashq, matn='Javob')
        self.soxta.chaqiruvlar.clear()
        with self.captureOnCommitCallbacks(execute=True):
            j.holati, j.izoh, j.baholangan = 'qaytarilgan', 'Qayta bajaring', timezone.now()
            j.save()
        self.assertEqual(self.chatlar(), [11])
        self.assertIn('qayta ishlashga qaytarildi', self.soxta.matnlar(11)[0])

    def test_test_natijasi(self):
        with self.captureOnCommitCallbacks(execute=True):
            m = self.mavzu(1)
        self.soxta.chaqiruvlar.clear()
        with self.captureOnCommitCallbacks(execute=True):
            TestUrinish.objects.create(user=self.s1, mavzu=m, togri=9, jami=10, foiz=90)
        self.assertEqual(self.chatlar(), [11])
        t = self.soxta.matnlar(11)[0]
        self.assertIn('9/10 (90%)', t)
        self.assertIn('Baho: <b>5</b>', t)

    def test_havola_sayt_url_sozlamasidan(self):
        with override_settings(SAYT_URL=''):
            with self.captureOnCommitCallbacks(execute=True):
                self.mavzu(1)
        self.assertNotIn('<a href', self.soxta.matnlar(11)[0])          # SAYT_URL bo'lmasa havola chiqmaydi
        self.assertNotIn(TOKEN, json.dumps(self.soxta.chaqiruvlar[0][1]))

    def test_telegram_xato_bersa_sayt_500_bermaydi(self):
        """Timeout va 5xx — faqat jurnalga; asosiy amal (topshiriq yuborish) bajariladi."""
        mashq = self._mashq()
        self.client.force_login(self.s1)
        for xato in (TimeoutError('timed out'), http_xato(500, 'Internal'), urllib.error.URLError('dns')):
            self.soxta.xato = xato
            TopshiriqJavobi.objects.filter(user=self.s1).delete()
            with self.captureOnCommitCallbacks(execute=True):
                r = self.client.post(reverse('talaba:topshiriq', args=[mashq.pk]), {'matn': 'Javobim'})
            self.assertEqual(r.status_code, 302, xato)
            self.assertTrue(TopshiriqJavobi.objects.filter(user=self.s1).exists())
        self.assertTrue(BildirishnomaJurnali.objects.filter(holat='xato').exists())
        self.assertTrue(TelegramHisob.objects.filter(user=self.oqituvchi).exists())   # 5xx hisobni o'chirmaydi

    def test_bot_bloklangan_403_hisobni_ochiradi(self):
        self.soxta.xato = http_xato(403, 'Forbidden: bot was blocked by the user')
        with self.captureOnCommitCallbacks(execute=True):
            self.mavzu(1)
        self.assertFalse(TelegramHisob.objects.filter(user=self.s1).exists())
        self.assertEqual(BildirishnomaJurnali.objects.get().holat, 'bloklangan')
        self.assertTrue(TelegramHisob.objects.filter(user=self.s2).exists())

    def test_jurnalda_token_va_chat_id_yoq(self):
        self.soxta.xato = http_xato(500, f'xato {TOKEN} ichida')
        with self.captureOnCommitCallbacks(execute=True):
            self.mavzu(1)
        j = BildirishnomaJurnali.objects.get()
        self.assertNotIn(TOKEN, j.xato_matni)
        self.assertNotIn('chat_id', [f.name for f in BildirishnomaJurnali._meta.fields])
        self.assertNotIn('matn', [f.name for f in BildirishnomaJurnali._meta.fields])

    def test_ommaviy_yuborish_tezligi_cheklanadi(self):
        for i in range(5):
            self.ulash(self.foydalanuvchi(f'q{i}', self.g1), 1000 + i)
        with mock.patch('telegram_bot.yuborish.time.sleep') as uyqu:
            with self.captureOnCommitCallbacks(execute=True):
                self.mavzu(1)
        # 6 ta qabul qiluvchi (s1 + 5): xabarlar orasida 1/25 soniya kutiladi
        self.assertEqual(len(self.soxta.xabarlar), 6)
        self.assertEqual(uyqu.call_count, 5)
        uyqu.assert_called_with(1 / 25)

    def test_tranzaksiya_bekor_qilinsa_xabar_ketmaydi(self):
        from django.db import transaction
        try:
            with transaction.atomic():
                self.mavzu(1)
                raise RuntimeError('rollback')
        except RuntimeError:
            pass
        self.assertEqual(self.soxta.xabarlar, [])


class BotOchiqTest(Asos):
    """TELEGRAM_BOT_TOKEN yo'q (standart) — hamma narsa jim va xatosiz."""

    def test_sozlamalar_standart_bosh(self):
        from django.conf import settings
        self.assertEqual(settings.TELEGRAM_BOT_TOKEN, '')

    def test_webhook_404_va_tarmoq_yoq(self):
        self.assertEqual(yubor('{}').status_code, 404)
        self.assertEqual(self.soxta.chaqiruvlar, [])

    def test_signallar_hech_narsa_qilmaydi(self):
        self.ulash(self.s1, 11)
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            m = self.mavzu(1)
            j = TopshiriqJavobi.objects.create(
                user=self.s1, mashq=AmaliyMashq.objects.create(mavzu=m, sarlavha='x', topshiriq='y'), matn='z')
            TestUrinish.objects.create(user=self.s1, mavzu=m, togri=1, jami=1, foiz=100)
            j.holati, j.baho, j.baholangan = 'baholangan', 4, timezone.now()
            j.save()
        self.assertEqual(callbacks, [])
        self.assertEqual(self.soxta.chaqiruvlar, [])
        self.assertEqual(BildirishnomaJurnali.objects.count(), 0)

    def test_sayt_sahifalari_ishlaydi(self):
        self.client.force_login(self.s1)
        for url in ('/', reverse('accounts:kabinet'), reverse('telegram_bot:ulash')):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertNotContains(self.client.get(reverse('accounts:kabinet')), 'Telegramni ulash')

    def test_chat_id_ni_bot_ochiqda_ham_ochirish_mumkin(self):
        self.ulash(self.s1, 11)
        self.client.force_login(self.s1)
        self.assertContains(self.client.get(reverse('telegram_bot:ulash')), 'Uzish')
        self.client.post(reverse('telegram_bot:ulash'), {'amal': 'uzish'})
        self.assertFalse(TelegramHisob.objects.exists())

    def test_kod_olish_bot_ochiqda_ishlamaydi(self):
        self.client.force_login(self.s1)
        r = self.client.post(reverse('telegram_bot:ulash'), {'amal': 'kod'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(BoglashKodi.objects.count(), 0)

    def test_boshqaruv_buyruqlari_bot_ochiqda_xato_beradi(self):
        for buyruq in (('telegram_webhook', 'holat'), ('telegram_sinov', '1')):
            with self.assertRaises(CommandError):
                call_command(*buyruq, stdout=StringIO())
        self.assertEqual(self.soxta.chaqiruvlar, [])


@override_settings(**BOT, CACHES=LOCMEM)
class KabinetTest(Asos):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.s1)
        self.url = reverse('telegram_bot:ulash')

    def test_mehmon_kirish_sahifasiga_yuboriladi(self):
        r = Client().get(self.url)
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse('accounts:kirish'), r.url)

    def test_sahifa_va_menyu(self):
        self.assertContains(self.client.get(self.url), 'Kod olish')
        self.assertContains(self.client.get(reverse('accounts:kabinet')), 'Telegramni ulash')

    def test_kod_olish_deeplink_va_hash(self):
        r = self.client.post(self.url, {'amal': 'kod'})
        self.assertEqual(r.status_code, 200)
        kod = r.context['kod']
        self.assertContains(r, f'https://t.me/texnikum_test_bot?start={kod}')
        self.assertEqual(BoglashKodi.objects.get().kod_hash, kod_hashi(kod))
        self.assertIn('no-store', r.headers['Cache-Control'])
        self.assertNotContains(self.client.get(self.url), kod)             # kod faqat bir marta ko'rsatiladi

    def test_kod_olish_chegarasi(self):
        for _ in range(5):
            self.client.post(self.url, {'amal': 'kod'})
        r = self.client.post(self.url, {'amal': 'kod'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(BoglashKodi.objects.filter(user=self.s1, ishlatilgan=False).count(), 1)

    def test_uzish_faqat_post_va_csrf(self):
        self.ulash(self.s1, 11)
        self.client.get(self.url, {'amal': 'uzish'})                       # GET hech narsani o'chirmaydi
        self.assertTrue(TelegramHisob.objects.exists())
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.s1)
        self.assertEqual(c.post(self.url, {'amal': 'uzish'}).status_code, 403)   # CSRF tokensiz
        self.assertTrue(TelegramHisob.objects.exists())
        self.assertEqual(self.client.post(self.url, {'amal': 'uzish'}).status_code, 302)
        self.assertFalse(TelegramHisob.objects.exists())

    def test_foydalanuvchi_faqat_oz_hisobini_boshqaradi(self):
        self.ulash(self.s2, 22)
        self.client.post(self.url, {'amal': 'uzish'})
        self.assertTrue(TelegramHisob.objects.filter(user=self.s2).exists())

    def test_ulangan_holat_va_bildirishnoma_almashtirish(self):
        h = self.ulash(self.s1, 11987)
        r = self.client.get(self.url)
        self.assertContains(r, 'Telegram ulangan')
        self.assertNotContains(r, '11987')                                  # chat_id ko'rsatilmaydi
        self.client.post(self.url, {'amal': 'bildirishnoma'})
        h.refresh_from_db()
        self.assertFalse(h.bildirishnoma_yoqilgan)


@override_settings(**BOT, CACHES=LOCMEM)
class SuperadminPanelTest(Asos):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_superuser('boss', 'b@example.com', None)
        Profil.objects.create(user=self.admin, rol='oqituvchi', tasdiqlangan=True)
        self.ulash(self.s1, 11987)
        self.ulash(self.oqituvchi, 33987)
        self.url = reverse('superadmin:telegram')

    def test_faqat_super_admin(self):
        self.assertEqual(Client().get(self.url).status_code, 302)
        for u in (self.s1, self.oqituvchi):
            self.client.force_login(u)
            self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.admin)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.context['jami'], r.context['talabalar'], r.context['oqituvchilar']), (2, 1, 1))
        self.assertNotContains(r, '11987')                                  # chat_id ko'rinmaydi

    def test_elon_ikki_bosqichli_tasdiq_bilan(self):
        self.client.force_login(self.admin)
        r = self.client.post(self.url, {'amal': 'korish', 'matn': "Ertaga dars yo'q <b>!</b>", 'auditoriya': 'hammasi'})
        self.assertEqual(r.context['korish']['soni'], 2)
        self.assertEqual(self.soxta.xabarlar, [])                           # ko'rib chiqish hech narsa yubormaydi
        self.client.post(self.url, {'amal': 'yuborish', 'matn': 'x', 'auditoriya': 'hammasi'})   # tasdiqsiz
        self.assertEqual(self.soxta.xabarlar, [])
        r = self.client.post(self.url, {'amal': 'yuborish', 'tasdiq': '1', 'auditoriya': 'talaba',
                                        'matn': "Ertaga dars yo'q <b>!</b>"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual([c for c, _ in self.soxta.xabarlar], [11987])      # faqat talabalar
        self.assertIn("&lt;b&gt;!&lt;/b&gt;", self.soxta.xabarlar[0][1])    # admin matni ham ekranlanadi
        self.assertTrue(AmalJurnali.objects.filter(bolim="Telegram e'loni").exists())

    def test_elon_tezlik_cheklovi(self):
        self.client.force_login(self.admin)
        malumot = {'amal': 'yuborish', 'tasdiq': '1', 'auditoriya': 'hammasi', 'matn': 'Birinchi'}
        self.client.post(self.url, malumot)
        n = len(self.soxta.xabarlar)
        self.assertEqual(n, 2)
        r = self.client.post(self.url, {**malumot, 'matn': 'Ikkinchi'})
        self.assertEqual(len(self.soxta.xabarlar), n)                       # 5 daqiqa ichida ikkinchisi o'tmaydi
        self.assertContains(r, '5 daqiqa')
        AmalJurnali.objects.update(vaqt=timezone.now() - timedelta(minutes=6))
        self.client.post(self.url, {**malumot, 'matn': 'Uchinchi'})
        self.assertGreater(len(self.soxta.xabarlar), n)

    def test_elon_csrfsiz_otmaydi(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.admin)
        self.assertEqual(c.post(self.url, {'amal': 'yuborish', 'tasdiq': '1', 'matn': 'x'}).status_code, 403)


@override_settings(**BOT)
class BoshqaruvBuyruqlariTest(Asos):
    def chiqish(self, *args):
        out = StringIO()
        call_command('telegram_webhook', *args, stdout=out)
        return out.getvalue()

    def test_ornat_secret_token_bilan_va_maxfiylik(self):
        out = self.chiqish("o'rnat")
        metod, d, _ = self.soxta.chaqiruvlar[0]
        self.assertEqual(metod, 'setWebhook')
        self.assertEqual(d['url'], f'https://texnikum.test/telegram/webhook/{YOL}/')
        self.assertEqual(d['secret_token'], SECRET)
        self.assertEqual(sorted(d['allowed_updates']), ['callback_query', 'message'])
        for maxfiy in (TOKEN, SECRET, YOL):
            self.assertNotIn(maxfiy, out)

    def test_ornat_http_yoki_nomukammal_sozlamada_rad_etiladi(self):
        with override_settings(SAYT_URL='http://texnikum.test'), self.assertRaises(CommandError):
            self.chiqish("o'rnat")
        with override_settings(TELEGRAM_WEBHOOK_SECRET=''), self.assertRaises(CommandError):
            self.chiqish("o'rnat")
        self.assertEqual(self.soxta.chaqiruvlar, [])

    def test_ochir(self):
        self.chiqish("o'chir")
        self.assertEqual(self.soxta.chaqiruvlar[0][0], 'deleteWebhook')

    def test_holat(self):
        with mock.patch('telegram_bot.management.commands.telegram_webhook.api.chaqir', return_value={
                'url': f'https://texnikum.test/telegram/webhook/{YOL}/', 'pending_update_count': 3,
                'last_error_message': f'xato {TOKEN}'}):
            out = self.chiqish('holat')
        self.assertIn('Kutilayotgan yangilanishlar: 3', out)
        for maxfiy in (TOKEN, YOL):
            self.assertNotIn(maxfiy, out)

    def test_telegram_xatosi_buyruqda_tokensiz(self):
        self.soxta.xato = http_xato(401, f'Unauthorized {TOKEN}')
        with self.assertRaises(CommandError) as cm:
            self.chiqish('holat')
        self.assertNotIn(TOKEN, str(cm.exception))

    def test_sinov(self):
        out = StringIO()
        call_command('telegram_sinov', '12345', stdout=out)
        self.assertEqual(self.soxta.xabarlar[0][0], 12345)
        self.assertIn('yuborildi', out.getvalue())


@override_settings(**BOT)
class ApiTest(Asos):
    def test_token_xatolarda_yashiriladi(self):
        self.assertNotIn(TOKEN, api.tozala(f'https://api.telegram.org/bot{TOKEN}/sendMessage failed'))
        self.soxta.xato = urllib.error.URLError(f'connection to bot{TOKEN} refused')
        with self.assertRaises(OSError) as cm:
            api.xabar_yubor(1, 'x')
        self.assertNotIn(TOKEN, str(cm.exception))

    def test_ok_false_javobi(self):
        class OkFalse(_Javob):
            def read(self, n=-1):
                return b'{"ok": false, "error_code": 400, "description": "Bad Request: chat not found"}'
        with mock.patch('telegram_bot.api.ochish', lambda *a, **k: OkFalse()):
            with self.assertRaises(api.TelegramXato) as cm:
                api.xabar_yubor(1, 'x')
        self.assertTrue(cm.exception.bloklangan)

    def test_token_jurnalga_tushmaydi(self):
        from .yuborish import yubor_royxat
        with self.assertLogs('telegram_bot', level='WARNING') as log:
            self.soxta.xato = http_xato(500, f'xato {TOKEN}')
            yubor_royxat([(self.s1.pk, 5, 'salom')], 'sinov')
        self.assertNotIn(TOKEN, '\n'.join(log.output))


def bosildi(data, chat_id=1001):
    return {'update_id': 3, 'callback_query': {
        'id': 'cb', 'data': data, 'from': {'username': 'ali_v'},
        'message': {'message_id': 50, 'chat': {'id': chat_id, 'type': 'private'}}}}


@override_settings(**BOT, TELEGRAM_ADMIN_PAROL='7788')
class AdminPanelTest(Asos):
    def yoz(self, matn, chat_id=1001):
        n = handlers.ishla(update(matn, chat_id))
        return n and '\n'.join(j.matn for j in n.javoblar)

    def bos(self, data, chat_id=1001):
        n = handlers.ishla(bosildi(data, chat_id))
        return n and '\n'.join(j.matn for j in n.javoblar)

    def kir(self, chat_id=1001):
        self.yoz('/burxon', chat_id)
        return self.yoz('7788', chat_id)

    def test_parol_soraladi_va_togri_parol_ochadi(self):
        self.assertIn('Parolni yuboring', self.yoz('/burxon'))
        self.assertIn('Admin panel', self.yoz('7788'))
        self.assertTrue(admin_bot.adminmi(BotChat.objects.get(chat_id=1001)))
        self.assertIn('Statistika', self.bos('adm:stat'))

    def test_parol_xabari_chatdan_ochiriladi(self):
        yubor(update('/burxon'))
        yubor(update('7788'))
        self.assertIn('deleteMessage', [m for m, _, _ in self.soxta.chaqiruvlar])

    def test_notogri_parol_va_blok(self):
        self.yoz('/burxon')
        for _ in range(4):
            self.assertIn("noto'g'ri", self.yoz('0000'))
        self.assertIn("Juda ko'p", self.yoz('0000'))
        self.assertIn("Juda ko'p", self.yoz('/burxon'))
        self.assertFalse(admin_bot.adminmi(BotChat.objects.get(chat_id=1001)))

    def test_umumiy_chegara_boshqa_chatni_ham_toxtatadi(self):
        BotSozlama.load()
        BotSozlama.objects.update(parol_xato_soni=admin_bot.UMUMIY_XATO_LIMIT, parol_xato_boshi=timezone.now())
        self.assertIn("Juda ko'p", self.yoz('/burxon', 2002))

    def test_sessiyasiz_tugmalar_ishlamaydi(self):
        self.ulash(self.s1, 11)
        self.yoz('/start', 11)
        pk = BotChat.objects.get(chat_id=11).pk
        for data in ('adm:stat', f'adm:uzish:{pk}', f'adm:blok:{pk}', 'adm:texnik', 'adm:elonyubor'):
            self.assertIn('Sessiya tugagan', self.bos(data, 999))
        self.assertTrue(TelegramHisob.objects.filter(chat_id=11).exists())
        self.assertFalse(BotChat.objects.get(pk=pk).bloklangan)
        self.assertFalse(BotSozlama.load().texnik_ishlar)

    def test_sessiya_muddati_tugaydi(self):
        self.kir()
        BotChat.objects.update(admin_gacha=timezone.now() - timedelta(seconds=1))
        self.assertIn('Sessiya tugagan', self.bos('adm:stat'))

    def test_parol_ozgarsa_sessiya_bekor_boladi(self):
        self.kir()
        with override_settings(TELEGRAM_ADMIN_PAROL='yangi-parol'):
            self.assertIn('Sessiya tugagan', self.bos('adm:stat'))

    def test_sessiya_eng_kopi_12_soat(self):
        self.kir()
        BotChat.objects.update(admin_kirgan=timezone.now() - admin_bot.MAKS_SESSIYA)
        self.assertIn('Sessiya tugagan', self.bos('adm:stat'))

    def test_umumiy_blok_tanish_adminni_toxtatmaydi(self):
        self.kir()
        self.bos('adm:chiqish')
        BotSozlama.load()
        BotSozlama.objects.update(parol_xato_soni=admin_bot.UMUMIY_XATO_LIMIT, parol_xato_boshi=timezone.now())
        self.assertIn('Admin panel', self.kir())
        self.assertIn("Juda ko'p", self.yoz('/burxon', 2002))

    @override_settings(TELEGRAM_ADMIN_PAROL='')
    def test_parol_sozlanmagan_bolsa_panel_ochiq_emas(self):
        self.assertIn("o'chirilgan", self.yoz('/burxon'))

    def test_chiqish(self):
        self.kir()
        self.bos('adm:chiqish')
        self.assertIn('Sessiya tugagan', self.bos('adm:stat'))

    def test_hamma_bolimlar_ochiladi(self):
        self.kir()
        pk = BotChat.objects.get(chat_id=1001).pk
        for data in ('adm:menu', 'adm:stat', 'adm:elon', 'adm:users:0', f'adm:user:{pk}', 'adm:qidir',
                     'adm:turlar', 'adm:sozlama', 'adm:jurnal', 'adm:jurnaltozala', 'adm:tizim',
                     'adm:buyruqlar', 'adm:chiqarhamma', 'adm:users:999', 'adm:user:abc', 'adm:nimadir'):
            self.assertTrue(self.bos(data), data)

    def test_admin_tugmasi_xabarni_tahrirlaydi(self):
        self.kir()
        self.soxta.chaqiruvlar.clear()
        yubor(bosildi('adm:stat'))
        self.assertEqual([m for m, _, _ in self.soxta.chaqiruvlar], ['answerCallbackQuery', 'editMessageText'])

    def test_elon_tasdiq_bilan_va_takrorlanmaydi(self):
        self.yoz('/start', 2002)
        self.ulash(self.s1, 11)
        self.kir()
        self.bos('adm:elon:bot')
        self.assertIn("Ko'rib chiqing", self.yoz('Ertaga <dars> yo‘q'))
        self.assertEqual(self.soxta.xabarlar, [])
        self.bos('adm:elonyubor')
        self.assertEqual(sorted(c for c, _ in self.soxta.xabarlar), [11, 1001, 2002])
        self.assertIn('&lt;dars&gt;', self.soxta.xabarlar[0][1])
        self.assertIn('allaqachon', self.bos('adm:elonyubor'))
        self.assertEqual(len(self.soxta.xabarlar), 3)

    def test_menyu_tugmasi_kutishni_bekor_qiladi(self):
        self.kir()
        self.bos('adm:elon:bot')
        self.assertIn('Yordam', self.yoz(handlers.T_YORDAM))
        self.assertEqual(BotChat.objects.get(chat_id=1001).holat, '')

    def test_bloklash(self):
        self.yoz('/start', 2002)
        self.kir()
        pk = BotChat.objects.get(chat_id=2002).pk
        self.assertIn('bloklangan', self.bos(f'adm:blok:{pk}'))
        self.assertIsNone(self.yoz('/start', 2002))
        self.bos(f'adm:blok:{pk}')
        self.assertTrue(self.yoz('/start', 2002))

    def test_shaxsiy_xabar_va_qidiruv(self):
        self.ulash(self.s1, 11)
        self.yoz('/start', 11)
        self.kir()
        self.bos('adm:qidir')
        self.assertIn('1 ta', self.yoz('Testov'))
        self.bos(f"adm:yoz:{BotChat.objects.get(chat_id=11).pk}")
        self.yoz('Salom')
        self.assertEqual([c for c, _ in self.soxta.xabarlar], [11])

    def test_texnik_ishlar(self):
        self.kir()
        self.bos('adm:texnik')
        self.assertIn('texnik ishlar', self.yoz('/fanlar', 2002))
        self.assertNotIn('texnik ishlar olib', self.yoz('/yordam'))   # adminga ishlayveradi
        self.assertIn('Parolni yuboring', self.yoz('/burxon', 3003))

    def test_salom_matni(self):
        self.kir()
        self.bos('adm:salom')
        self.yoz('Xush kelibsiz <bizga>')
        self.assertIn('Xush kelibsiz &lt;bizga&gt;', self.yoz('/start', 2002))

    def test_bildirishnoma_turini_ochirish(self):
        self.ulash(self.s1, 11)
        self.kir()
        self.bos('adm:tur:yangi_mavzu')
        with self.captureOnCommitCallbacks(execute=True):
            self.mavzu(1)
        self.assertEqual(self.soxta.xabarlar, [])
        self.bos('adm:tur:yangi_mavzu')
        with self.captureOnCommitCallbacks(execute=True):
            self.mavzu(2)
        self.assertEqual([c for c, _ in self.soxta.xabarlar], [11])


@override_settings(**BOT)
class TugmaliMenyuTest(Asos):
    def javob(self, matn, chat_id=11):
        return handlers.ishla(update(matn, chat_id)).javoblar[0]

    def test_talaba_va_oqituvchi_menyusi(self):
        self.ulash(self.s1, 11)
        self.ulash(self.oqituvchi, 33)
        talaba = sum(self.javob('/start').klaviatura, [])
        ustoz = sum(self.javob('/start', 33).klaviatura, [])
        self.assertIn(handlers.T_BAHOLAR, talaba)
        self.assertNotIn(handlers.T_TEKSHIRISH, talaba)
        self.assertIn(handlers.T_TEKSHIRISH, ustoz)

    def test_hamma_tugmalar_javob_beradi(self):
        self.ulash(self.s1, 11)
        self.ulash(self.oqituvchi, 33)
        for chat_id in (11, 33, 99):
            for matn in handlers.TUGMALAR:
                self.assertTrue(self.javob(matn, chat_id).matn, (chat_id, matn))

    def test_tekshiriladiganlar_faqat_oz_talabalari(self):
        self.ulash(self.oqituvchi, 33)
        self.ulash(self.boshqa_oqituvchi, 44)
        m = self.mavzu(1, 'qoralama')
        mashq = AmaliyMashq.objects.create(mavzu=m, sarlavha='Kabel', topshiriq='T')
        TopshiriqJavobi.objects.create(user=self.s1, mashq=mashq, matn='J')
        self.assertIn('1 ta', self.javob(handlers.T_TEKSHIRISH, 33).matn)
        self.assertIn("yo'q", self.javob(handlers.T_TEKSHIRISH, 44).matn)

    def test_kodning_ozini_yuborish_ulaydi(self):
        _, kod = BoglashKodi.yarat(self.s1)
        self.assertIn('Ulandi', self.javob(kod).matn)

    def test_uzish_tasdiq_bilan(self):
        self.ulash(self.s1, 11)
        handlers.ishla(bosildi('uzish?', 11))
        self.assertTrue(TelegramHisob.objects.exists())
        handlers.ishla(bosildi('uzish!', 11))
        self.assertFalse(TelegramHisob.objects.exists())

    def test_parol_ozgarganda_xabar(self):
        self.ulash(self.s1, 11)
        with self.captureOnCommitCallbacks(execute=True):
            self.s1.set_password('Yangi-parol-12345')
            self.s1.save()
        self.assertIn('Parolingiz', self.soxta.matnlar(11)[0])

    def test_oqituvchi_tasdiqlanganda_xabar(self):
        self.ulash(self.oqituvchi, 33)
        Profil.objects.filter(user=self.oqituvchi).update(tasdiqlangan=False)
        p = Profil.objects.get(user=self.oqituvchi)
        with self.captureOnCommitCallbacks(execute=True):
            p.tasdiqlangan = True
            p.save()
        self.assertIn('tasdiqlandi', self.soxta.matnlar(33)[0])

    def test_kabinetda_ulash_eslatmasi(self):
        self.client.force_login(self.s1)
        self.assertContains(self.client.get(reverse('accounts:kabinet')), 'botga ulanmagan')
        self.ulash(self.s1, 11)
        self.assertNotContains(self.client.get(reverse('accounts:kabinet')), 'botga ulanmagan')


@override_settings(**BOT)
class PollingTest(Asos):
    def test_xabarni_olib_javob_beradi_va_offset_siljiydi(self):
        from .management.commands import telegram_polling

        haqiqiy = api.chaqir
        chaqir = lambda metod, **p: ([{**update('/yordam'), 'update_id': 41}]  # noqa: E731
                                     if metod == 'getUpdates' else haqiqiy(metod, **p))
        with mock.patch('telegram_bot.api.chaqir', side_effect=chaqir):
            self.assertEqual(telegram_polling.bir_qadam(0), 42)
        self.assertEqual(len(self.soxta.xabarlar), 1)


class DoimiyUlanishTest(TestCase):
    """ulanish.ochish: bitta ulanish qayta ishlatiladi, uzilgan bo'lsa yangidan ochiladi."""

    def setUp(self):
        from . import ulanish
        self.ulanish = ulanish
        ulanish._yop()
        self.addCleanup(ulanish._yop)
        p = mock.patch('telegram_bot.ulanish.urllib.request.getproxies', return_value={})
        p.start()
        self.addCleanup(p.stop)

    def soxta_ulanish(self, status=200, tana=b'{"ok": true}'):
        u = mock.MagicMock()
        javob = u.getresponse.return_value
        javob.status, javob.will_close, javob.reason, javob.headers = status, False, 'x', {}
        javob.read.return_value = tana
        return u

    def sorov(self):
        return urllib.request.Request('https://api.telegram.org/botX/getMe', data=b'{}', method='POST')

    def test_qayta_ishlatiladi(self):
        u = self.soxta_ulanish()
        with mock.patch('telegram_bot.ulanish.http.client.HTTPSConnection', return_value=u) as yangi:
            for _ in range(3):
                self.assertEqual(self.ulanish.ochish(self.sorov(), 5).read(), b'{"ok": true}')
        self.assertEqual(yangi.call_count, 1)

    def test_uzilgan_ulanish_yangilanadi(self):
        eski, yangi_u = self.soxta_ulanish(), self.soxta_ulanish()
        with mock.patch('telegram_bot.ulanish.http.client.HTTPSConnection', side_effect=[eski, yangi_u]):
            self.ulanish.ochish(self.sorov(), 5)
            eski.request.side_effect = ConnectionResetError()
            self.ulanish.ochish(self.sorov(), 5)
        self.assertEqual(yangi_u.request.call_count, 1)

    def test_timeout_takrorlanmaydi_va_http_xato(self):
        u = self.soxta_ulanish()
        u.getresponse.side_effect = TimeoutError()
        with mock.patch('telegram_bot.ulanish.http.client.HTTPSConnection', return_value=u):
            with self.assertRaises(urllib.error.URLError):
                self.ulanish.ochish(self.sorov(), 5)
        self.assertEqual(u.request.call_count, 1)
        with mock.patch('telegram_bot.ulanish.http.client.HTTPSConnection',
                        return_value=self.soxta_ulanish(403)):
            with self.assertRaises(urllib.error.HTTPError):
                self.ulanish.ochish(self.sorov(), 5)
