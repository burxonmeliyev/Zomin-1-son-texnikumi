"""
Bot buyruqlari. Webhook yangilanishi (update) -> `ishla()` -> yuboriladigan javoblar ro'yxati.

Maxfiylik: bog'lanmagan foydalanuvchiga faqat ommaga ochiq ma'lumot beriladi:
  * fanlar — «bosh sahifada ko'rinsin» belgilangan fanlar;
  * o'qituvchilar — faqat F.I.Sh., lavozim, fan, tajriba (telefon / email umuman yo'q);
  * aloqa — saytdagi aloqa ma'lumotlari.
Baho, shaxsiy ma'lumot — faqat bog'langan foydalanuvchining O'ZIGA (/holat) va bildirishnomalar orqali.
Parol botga HECH QACHON so'ralmaydi. Foydalanuvchi matni hech qachon HTML ichiga ekransiz tushmaydi.
"""

import logging
import re
from html import unescape

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from core.models import KasbFani, Oqituvchi, SaytMalumoti

from . import admin_bot, cheklov, sozlama
from .models import KOD_ALIFBOSI, KOD_UZUNLIGI, BoglashKodi, BotChat, BotSozlama, TelegramHisob, kod_hashi
from .xabar import CHEGARA, Javob, Natija, bol, e, tugma

log = logging.getLogger('telegram_bot')

MAKS_MATN = 4000            # kiruvchi matn (ortig'i kesiladi)
KOD_NAMUNA = re.compile(rf'^[{KOD_ALIFBOSI}]{{{KOD_UZUNLIGI}}}$')
USERNAME_NAMUNA = re.compile(r'^[A-Za-z0-9_]{1,64}$')
CALLBACK_FAN = re.compile(r'^fan:(\d{1,9})$')
MAKS_TUGMA = 40

# Pastdagi doimiy tugmalar
T_HISOB = "👤 Hisobim"
T_BILDIRISHNOMA = "🔔 Bildirishnomalar"
T_BAHOLAR = "📊 Baholarim"
T_TESTLAR = "📝 Test natijalari"
T_TEKSHIRISH = "📥 Tekshiriladiganlar"
T_ULASH = "🔗 Hisobni ulash"
T_FANLAR = "📚 Fanlar"
T_OQITUVCHILAR = "👨‍🏫 O'qituvchilar"
T_ALOQA = "📞 Aloqa"
T_SAYT = "🌐 Sayt haqida"
T_YORDAM = "❓ Yordam"
T_ADMIN = "🛠 Admin panel"

# tugma matni -> buyruq
TUGMALAR = {
    T_HISOB: 'hisob', T_BILDIRISHNOMA: 'sozlash', T_BAHOLAR: 'baholar', T_TESTLAR: 'testlar',
    T_TEKSHIRISH: 'tekshirish', T_ULASH: 'ulashyordam', T_FANLAR: 'fanlar', T_OQITUVCHILAR: 'oqituvchilar',
    T_ALOQA: 'aloqa', T_SAYT: 'sayt', T_YORDAM: 'yordam', T_ADMIN: 'burxon',
}


def asosiy_klaviatura(hisob=None, admin=False):
    """Foydalanuvchi holatiga mos bosh menyu."""
    qatorlar = []
    if hisob:
        profil = getattr(hisob.user, 'profil', None)
        qatorlar.append([T_HISOB, T_BILDIRISHNOMA])
        if profil and profil.talabami:
            qatorlar.append([T_BAHOLAR, T_TESTLAR])
        elif profil and profil.faol_oqituvchi:
            qatorlar.append([T_TEKSHIRISH])
    else:
        qatorlar.append([T_ULASH])
    qatorlar += [[T_FANLAR, T_OQITUVCHILAR], [T_ALOQA, T_SAYT], [T_YORDAM]]
    if admin:
        qatorlar[-1].append(T_ADMIN)
    return qatorlar


def havola_tugmasi(matn, yol):
    """Saytga olib boradigan tugma. Telegram faqat ommaviy https manzilni qabul qiladi."""
    url = sozlama.sayt_havolasi(yol)
    return [[{'text': matn, 'url': url}]] if url.startswith('https://') else []


def _javoblar(bloklar, tugmalar=None):
    xabarlar = bol(bloklar)
    return [Javob(m, tugmalar if i == len(xabarlar) - 1 else []) for i, m in enumerate(xabarlar)]


def oddiy_matn(html, n):
    """Saytdagi (tozalangan) HTML matnni oddiy matnga aylantiradi va n belgigacha qisqartiradi."""
    matn = ' '.join(unescape(strip_tags(html or '')).split())
    return matn if len(matn) <= n else matn[:n - 1].rstrip() + '…'


BUYRUQLAR = (
    ("/start", "bosh menyu"),
    ("/hisob", "o'z ma'lumotlaringiz (ulangan bo'lsa)"),
    ("/fanlar", "fanlar va mutaxassisliklar"),
    ("/oqituvchilar", "o'qituvchilar ro'yxati"),
    ("/aloqa", "manzil, telefon, ish vaqti"),
    ("/sayt", "sayt va bot haqida"),
    ("/ulash <i>kod</i>", "Telegramni sayt hisobingizga ulash"),
    ("/uzish", "bog'lanishni o'chirish"),
    ("/bildirishnoma", "bildirishnomani yoqish / o'chirish"),
    ("/yordam", "shu ro'yxat"),
)


def buyruqlar_matni():
    return '\n'.join(f"{b} — {t}" for b, t in BUYRUQLAR)


# ==========================================================================
# Buyruqlar
# ==========================================================================
def _ism(user):
    profil = getattr(user, 'profil', None)
    return profil.toliq_ism if profil else user.username


def tanishtiruv(hisob=None, admin=False):
    sayt = SaytMalumoti.load()
    salom = BotSozlama.load().salom_matni
    boshi = (e(salom) if salom else
             f"👋 <b>Assalomu alaykum!</b>\nMen <b>{e(sayt.muassasa_qisqa_nomi)}</b> o'quv platformasining botiman.")
    if hisob:
        davomi = (f"✅ Hisobingiz ulangan: <b>{e(_ism(hisob.user))}</b>\n"
                  "Yangiliklar va natijalar haqida shu yerga xabar keladi.")
    else:
        davomi = f"🔗 Bildirishnoma olish uchun sayt hisobingizni ulang — «{T_ULASH}» tugmasini bosing."
    return [Javob(f"{boshi}\n\n{davomi}\n\n👇 Quyidagi tugmalardan foydalaning.",
                  klaviatura=asosiy_klaviatura(hisob, admin))]


def yordam():
    return [Javob(f"❓ <b>Yordam</b>\nPastdagi tugmalarni bosing yoki buyruq yozing:\n\n{buyruqlar_matni()}\n\n"
                  "ℹ️ Sayt parolingizni botga HECH QACHON yubormang — hisob bir martalik kod bilan ulanadi.")]


def sayt_haqida():
    s = SaytMalumoti.load()
    qatorlar = [f"🌐 <b>{e(s.muassasa_nomi)}</b>"]
    if s.mutaxassislik:
        qatorlar.append(f"🎓 Mutaxassislik: {e(s.mutaxassislik)}")
    qatorlar.append(f"📚 Fanlar: {KasbFani.objects.filter(faol=True).count()} ta")
    qatorlar.append(f"👨‍🏫 O'qituvchilar: {len(Oqituvchi.objects.korinadigan())} ta")
    if sozlama.sayt_url():
        qatorlar.append(f"🔗 Sayt: {e(sozlama.sayt_url())}")
    qatorlar.append("\n🎯 <b>Saytning vazifasi</b>\n"
                    "Talabalarga fanlarni auditoriyada va mustaqil o'rganishda yordam berish: mavzular, "
                    "o'quv materiallari, testlar, topshiriqlar va baholash bir joyda.")
    qatorlar.append("\n🤖 <b>Botning vazifasi</b>\n"
                    "• yangi mavzu va materiallar haqida xabar beradi\n"
                    "• topshiriq bahosi va test natijasini yuboradi\n"
                    "• o'qituvchiga yangi topshiriq kelganini aytadi\n"
                    "• parol o'zgarsa ogohlantiradi")
    qatorlar.append(f"\n👤 <b>Muallif:</b> {e(s.muallif_fish)}\n"
                    f"💻 <b>Dasturchi:</b> {e(settings.DASTURCHI)}")
    return [Javob('\n'.join(qatorlar), havola_tugmasi("🌐 Saytni ochish", '/'))]


def ulash_yordami(hisob):
    if hisob:
        return [Javob(f"✅ Hisobingiz allaqachon ulangan: <b>{e(_ism(hisob.user))}</b>",
                      klaviatura=asosiy_klaviatura(hisob))]
    tugmalar = (havola_tugmasi("🔗 Saytda kod olish", reverse('telegram_bot:ulash'))
                + havola_tugmasi("📝 Ro'yxatdan o'tish", reverse('accounts:royxat')))
    return [Javob("🔗 <b>Hisobni ulash — 3 qadam</b>\n\n"
                  "1️⃣ Saytga kiring (hisobingiz bo'lmasa, ro'yxatdan o'ting)\n"
                  "2️⃣ Kabinetda «Telegramni ulash» → «Kod olish»\n"
                  "3️⃣ «Telegramda ochish» ni bosing yoki kodni shu yerga yuboring", tugmalar)]


def fanlar():
    sayt = SaytMalumoti.load()
    royxat = list(KasbFani.objects.filter(faol=True))
    bloklar = []
    if sayt.mutaxassislik:
        bloklar.append(f"🎓 <b>Mutaxassislik:</b> {e(sayt.mutaxassislik)}")
    if not royxat:
        bloklar.append("Hozircha fanlar ro'yxati kiritilmagan.")
        return _javoblar(bloklar)
    bloklar.append("<b>Fanlar</b> (batafsil uchun tugmani bosing):")
    for i, f in enumerate(royxat, 1):
        bloklar.append(f"{i}. {e(f.nom)}" + (f" — {f.soat} soat" if f.soat else ''))
    tugmalar = [[{'text': f"{i}. {f.nom}"[:60], 'callback_data': f"fan:{f.pk}"}]
                for i, f in enumerate(royxat[:MAKS_TUGMA], 1)]
    return _javoblar(_birlashtir(bloklar), tugmalar)


def _birlashtir(bloklar):
    """Ro'yxat qatorlarini bitta blokka emas, har 15 tasini bitta blokka jamlaydi (bo'lish uchun)."""
    sarlavhalar = [b for b in bloklar if not re.match(r'^\d+\. ', b)]
    qatorlar = [b for b in bloklar if re.match(r'^\d+\. ', b)]
    guruhlar = ['\n'.join(qatorlar[i:i + 15]) for i in range(0, len(qatorlar), 15)]
    return sarlavhalar + guruhlar


def fan_tafsiloti(fan_id):
    f = KasbFani.objects.filter(pk=fan_id, faol=True).first()
    orqaga = [[{'text': "⬅️ Fanlar ro'yxati", 'callback_data': 'fanlar'}]]
    if not f:
        return [Javob("Bu fan topilmadi.", orqaga)]
    qismlar = [f"📘 <b>{e(f.nom)}</b>"]
    if f.soat:
        qismlar.append(f"Hajmi: {f.soat} soat")
    for nom, soat in f.soat_bolinishi:
        qismlar.append(f"• {e(nom)}: {soat} soat")
    tavsif = oddiy_matn(f.tavsif, 700)
    if tavsif:
        qismlar.append(e(tavsif))
    return [Javob('\n'.join(qismlar)[:CHEGARA - 100], orqaga)]


def oqituvchilar():
    royxat = list(Oqituvchi.objects.korinadigan())
    if not royxat:
        return [Javob("Hozircha o'qituvchilar ro'yxati kiritilmagan.")]
    bloklar = ["👨‍🏫 <b>O'qituvchilar</b>"]
    for i, o in enumerate(royxat, 1):
        qator = f"{i}. <b>{e(o.fish)}</b> — {e(o.lavozim)}"
        if o.fan:
            qator += f"\n    Fan: {e(o.fan)}"
        if o.tajriba:
            qator += f"\n    Tajriba: {o.tajriba} yil"
        bloklar.append(qator)
    return _javoblar(bloklar)


def aloqa():
    s = SaytMalumoti.load()
    qatorlar = [f"📍 <b>{e(s.muassasa_nomi)}</b>"]
    for belgi, qiymat in (
        ("Manzil", ', '.join(q for q in (s.joylashuv, s.manzil) if q)),
        ("Telefon", ', '.join(q for q in (s.telefon, s.telefon_2) if q)),
        ("Email", ', '.join(q for q in (s.email, s.email_2) if q)),
        ("Ish vaqti", s.ish_vaqti),
        ("Veb-sayt", s.veb_sayt),
    ):
        if qiymat:
            qatorlar.append(f"{belgi}: {e(qiymat)}")
    if len(qatorlar) == 1:
        qatorlar.append("Aloqa ma'lumotlari hali kiritilmagan.")
    return [Javob('\n'.join(qatorlar))]


# --- Hisobni bog'lash ----------------------------------------------------------
def ulash(chat_id, username, kod):
    kod = re.sub(r'\s+', '', kod or '').upper()
    if not kod:
        return [Javob("Kodni yozing: <code>/ulash KOD</code>\nKodni saytdagi kabinetingizdan («Telegramni ulash») olasiz.")]
    if cheklov.kod_bloklanganmi(chat_id):
        return [Javob("Juda ko'p noto'g'ri urinish. 15 daqiqadan keyin qayta urinib ko'ring.")]
    if TelegramHisob.objects.filter(chat_id=chat_id).exists():
        return [Javob("Bu Telegram allaqachon sayt hisobiga ulangan. Boshqa hisobga ulash uchun avval /uzish yuboring.")]

    yaroqsiz = [Javob("Kod noto'g'ri yoki muddati o'tgan. Saytdan yangi kod oling (kod 10 daqiqa amal qiladi).")]
    obj = None
    if KOD_NAMUNA.match(kod):
        obj = BoglashKodi.objects.select_related('user').filter(kod_hash=kod_hashi(kod)).first()
    if obj is None or not obj.yaroqli or not obj.user.is_active:
        cheklov.kod_xato(chat_id)
        return yaroqsiz
    try:
        with transaction.atomic():
            # Kod bir martalik: atomik yangilash — faqat bitta chat g'olib bo'ladi
            if not BoglashKodi.objects.filter(pk=obj.pk, ishlatilgan=False).update(ishlatilgan=True):
                cheklov.kod_xato(chat_id)
                return yaroqsiz
            TelegramHisob.objects.update_or_create(user=obj.user, defaults={
                'chat_id': chat_id, 'username': username, 'boglangan_vaqt': timezone.now(),
                'bildirishnoma_yoqilgan': True,
            })
    except IntegrityError:        # chat_id boshqa foydalanuvchiga o'sha zahoti ulangan
        return [Javob("Bu Telegram allaqachon sayt hisobiga ulangan. Avval /uzish yuboring.")]
    cheklov.kod_tozala(chat_id)
    hisob = TelegramHisob.objects.select_related('user__profil').get(chat_id=chat_id)
    return [Javob(f"✅ <b>Ulandi: {e(_ism(obj.user))}</b>\n\n"
                  "Endi shu yerga keladi:\n"
                  "📚 yangi mavzu va materiallar\n📊 baho va test natijalari\n🔐 hisob xavfsizligi xabarlari\n\n"
                  "👇 Hisobingizni pastdagi tugmalar orqali boshqaring.",
                  klaviatura=asosiy_klaviatura(hisob))]


def uzish(hisob):
    if not hisob:
        return [Javob("Bu Telegram hech qanday hisobga ulanmagan.")]
    hisob.delete()
    return [Javob("Bog'lanish o'chirildi. Endi bildirishnoma kelmaydi. Qayta ulash: saytdagi kabinet → «Telegramni ulash».",
                  klaviatura=asosiy_klaviatura())]


def bildirishnoma(hisob, arg):
    if not hisob:
        return [Javob(YOPIQ_JAVOB)]
    arg = (arg or '').strip().lower()
    if arg in ('yoq', 'yoqish', 'on', 'ha'):
        hisob.bildirishnoma_yoqilgan = True
    elif arg in ('och', 'ochir', 'ochirish', 'off', "o'chir", "o'chirish"):
        hisob.bildirishnoma_yoqilgan = False
    else:
        hisob.bildirishnoma_yoqilgan = not hisob.bildirishnoma_yoqilgan
    hisob.save(update_fields=['bildirishnoma_yoqilgan'])
    return [Javob("🔔 Bildirishnomalar yoqildi." if hisob.bildirishnoma_yoqilgan else
                  "🔕 Bildirishnomalar o'chirildi (qayta yoqish: /bildirishnoma).")]


YOPIQ_JAVOB = "Bu buyruq uchun avval hisobingizni ulang: saytdagi kabinet → «Telegramni ulash», keyin <code>/ulash KOD</code>."


def holat(hisob):
    """Faqat bog'langan foydalanuvchining O'Z ma'lumoti (telefon va baholarsiz)."""
    if not hisob:
        return [Javob(YOPIQ_JAVOB)]
    profil = getattr(hisob.user, 'profil', None)
    if profil is None:
        return [Javob(f"Hisob: {e(hisob.user.username)}")]
    qatorlar = [f"👤 <b>{e(profil.toliq_ism)}</b>", f"Rol: {e(profil.get_rol_display())}"]
    if profil.talabami:
        yonalish = profil.joriy_yonalish
        guruh = profil.oquv_guruhi.nomi if profil.oquv_guruhi else profil.guruh
        qatorlar.append(f"Yo'nalish: {e(yonalish.nomi) if yonalish else 'belgilanmagan'}")
        qatorlar.append(f"Guruh: {e(guruh) if guruh else 'belgilanmagan'}")
        if profil.kurs:
            qatorlar.append(f"Kurs: {e(profil.get_kurs_display())}")
    elif profil.lavozim:
        qatorlar.append(f"Lavozim: {e(profil.lavozim)}")
    qatorlar.append("Bildirishnoma: " + ("yoqilgan 🔔" if hisob.bildirishnoma_yoqilgan else "o'chirilgan 🔕"))
    tugmalar = [[tugma("🔔 Bildirishnomalar", 'sozlash'), tugma("✂️ Hisobni uzish", 'uzish?')]]
    tugmalar += havola_tugmasi("🌐 Kabinetni ochish", reverse('accounts:kabinet'))
    return [Javob('\n'.join(qatorlar), tugmalar)]


def bildirishnoma_sozlash(hisob):
    if not hisob:
        return [Javob(YOPIQ_JAVOB)]
    yoqiq = hisob.bildirishnoma_yoqilgan
    holati = "yoqilgan ✅" if yoqiq else "o'chirilgan 🔕"
    return [Javob(f"🔔 <b>Bildirishnomalar</b>\nHozir: <b>{holati}</b>",
                  [[tugma("🔕 O'chirish" if yoqiq else "🔔 Yoqish", 'bild:och' if yoqiq else 'bild:yoq')]])]


def uzish_tasdiq(hisob):
    if not hisob:
        return [Javob(YOPIQ_JAVOB)]
    return [Javob("✂️ Hisobni uzmoqchimisiz? Bildirishnomalar kelmay qoladi.",
                  [[tugma("Ha, uzilsin", 'uzish!'), tugma("Yo'q", 'bekor')]])]


def baholar(hisob):
    from talaba.models import TopshiriqJavobi

    if not hisob:
        return [Javob(YOPIQ_JAVOB)]
    royxat = (TopshiriqJavobi.objects.select_related('mashq')
              .filter(user=hisob.user, holati=TopshiriqJavobi.Holat.BAHOLANGAN).order_by('-baholangan')[:10])
    if not royxat:
        return [Javob("📊 Hozircha baholangan topshiriq yo'q.")]
    qatorlar = ["📊 <b>So'nggi baholaringiz</b>"]
    for j in royxat:
        qatorlar.append(f"• {e(j.mashq.sarlavha[:70])} — <b>{j.baho}</b>")
    return [Javob('\n'.join(qatorlar), havola_tugmasi("🌐 Hamma baholar", reverse('talaba:baholarim')))]


def testlar(hisob):
    from talaba.models import TestUrinish

    if not hisob:
        return [Javob(YOPIQ_JAVOB)]
    royxat = TestUrinish.objects.select_related('mavzu').filter(user=hisob.user).order_by('-sana')[:10]
    if not royxat:
        return [Javob("📝 Hozircha test topshirmagansiz.")]
    qatorlar = ["📝 <b>So'nggi test natijalari</b>"]
    for u in royxat:
        qatorlar.append(f"• {u.mavzu.tartib}-mavzu: {u.togri}/{u.jami} ({u.foiz}%) — <b>{u.baho}</b>")
    return [Javob('\n'.join(qatorlar), havola_tugmasi("🌐 Testlar", reverse('talaba:testlar')))]


def tekshiriladiganlar(hisob):
    """Faol o'qituvchiga: o'ziga biriktirilgan talabalarning tekshirilmagan topshiriqlari."""
    from talaba.models import TopshiriqJavobi

    profil = getattr(hisob.user, 'profil', None) if hisob else None
    if not profil or not profil.faol_oqituvchi:
        return [Javob("Bu bo'lim faqat tasdiqlangan o'qituvchilar uchun.")]
    u = hisob.user
    idlar = (TopshiriqJavobi.objects.filter(holati=TopshiriqJavobi.Holat.YUBORILGAN)
             .filter(Q(user__profil__oquv_guruhi__rahbar=u)
                     | Q(user__profil__oquv_guruhi__oqituvchilar=u)
                     | Q(user__profil__oquv_guruhi__yonalish__oqituvchilar=u)
                     | Q(user__profil__oquv_guruhi__isnull=True, user__profil__yonalish__oqituvchilar=u))
             .values('pk'))
    royxat = TopshiriqJavobi.objects.select_related('mashq', 'user__profil').filter(pk__in=idlar).order_by('yuborilgan')
    soni = royxat.count()
    if not soni:
        return [Javob("📥 Tekshirilmagan topshiriq yo'q ✅")]
    qatorlar = [f"📥 <b>Tekshirilishi kerak: {soni} ta</b>"]
    for j in royxat[:10]:
        qatorlar.append(f"• {e(_ism(j.user))} — {e(j.mashq.sarlavha[:60])}")
    return [Javob('\n'.join(qatorlar), havola_tugmasi("🌐 Tekshirish", reverse('panel:bosh')))]


def nomalum(hisob=None, admin=False):
    return [Javob("Kechirasiz, buni tushunmadim 🙂 Pastdagi tugmalardan foydalaning yoki /yordam yuboring.",
                  klaviatura=asosiy_klaviatura(hisob, admin))]


# ==========================================================================
# Yo'naltiruvchi
# ==========================================================================
def _chat_id(chat):
    try:
        v = int(chat.get('id'))
    except (TypeError, ValueError, AttributeError):
        return None
    return v if -(2 ** 62) < v < 2 ** 62 else None


def _chatni_yoz(chat_id, username, ism):
    chat, yangi = BotChat.objects.get_or_create(chat_id=chat_id, defaults={'username': username, 'ism': ism})
    if not yangi:
        chat.username, chat.ism, chat.oxirgi = username, ism or chat.ism, timezone.now()
        chat.save(update_fields=['username', 'ism', 'oxirgi'])
    return chat


def ishla(update):
    """Telegram update'ini qayta ishlaydi. Natija yoki None (e'tiborsiz qoldirilgan)."""
    if not isinstance(update, dict):
        return None
    callback = update.get('callback_query')
    if isinstance(callback, dict):
        xabar = callback.get('message') if isinstance(callback.get('message'), dict) else {}
        chat, matn, callback_id = xabar.get('chat'), '', str(callback.get('id') or '')[:128]
        data = str(callback.get('data') or '')[:64]
        kimdan = callback.get('from')
    else:
        xabar = update.get('message')
        if not isinstance(xabar, dict):
            return None
        chat, callback_id, data = xabar.get('chat'), '', ''
        matn = str(xabar.get('text') or '')[:MAKS_MATN]
        kimdan = xabar.get('from')
    if not isinstance(chat, dict) or chat.get('type') != 'private':
        return None                                    # guruh/kanal xabarlariga javob berilmaydi
    chat_id = _chat_id(chat)
    if chat_id is None:
        return None
    kimdan = kimdan if isinstance(kimdan, dict) else {}
    username = kimdan.get('username', '')
    username = username if isinstance(username, str) and USERNAME_NAMUNA.match(username) else ''
    ism = ' '.join(str(kimdan.get(k) or '') for k in ('first_name', 'last_name')).strip()[:128]
    xabar_id = xabar.get('message_id')
    xabar_id = xabar_id if isinstance(xabar_id, int) and 0 < xabar_id < 2 ** 62 else 0

    n = cheklov.xabar_soni(chat_id)
    if cheklov.oshdimi(n):
        mavjud = BotChat.objects.filter(chat_id=chat_id).first()
        if not (mavjud and admin_bot.adminmi(mavjud)):         # admin tugmalarni tez bosishi mumkin
            log.info("Telegram: chat tezlik chegarasidan oshdi")
            if n == cheklov._limit() + 1:                      # bir marta ogohlantiramiz, keyin jim
                return Natija(chat_id, [Javob("Juda tez yozyapsiz. Bir daqiqadan keyin qayta urinib ko'ring.")],
                              callback_id)
            return None

    bot_chat = _chatni_yoz(chat_id, username, ism)
    if bot_chat.bloklangan:
        return None
    admin = admin_bot.adminmi(bot_chat)
    qismlar = matn.split(None, 1)
    buyruq = qismlar[0].split('@')[0].lower() if qismlar else ''
    admin_yoli = buyruq == '/burxon' or bot_chat.holat == 'parol' or data.startswith('adm:')
    if not admin and not admin_yoli and BotSozlama.load().texnik_ishlar:
        return Natija(chat_id, [Javob("🚧 Botda texnik ishlar olib borilmoqda. Birozdan keyin urinib ko'ring.")],
                      callback_id)

    if callback_id:
        javoblar = _callback(data, bot_chat)
        if data.startswith('adm:') and javoblar:
            javoblar[0].tahrir_id = xabar_id           # admin panel bitta xabar ichida ishlaydi
        return Natija(chat_id, javoblar, callback_id)

    # Bot biror matn yozilishini kutayotgan bo'lsa (buyruq yoki menyu tugmasi buni bekor qiladi)
    if bot_chat.holat and not matn.startswith('/') and matn.strip() not in TUGMALAR:
        if bot_chat.holat == 'parol':
            return Natija(chat_id, admin_bot.parol_tekshir(bot_chat, matn), ochirish_id=xabar_id)
        javoblar = admin_bot.matn_keldi(bot_chat, matn)
        if javoblar is not None:
            return Natija(chat_id, javoblar)
    if bot_chat.holat:
        admin_bot.holat_yoz(bot_chat)
    return Natija(chat_id, _buyruq(bot_chat, username, matn))


def _hisob_top(chat_id):
    return (TelegramHisob.objects
            .select_related('user__profil__oquv_guruhi__yonalish', 'user__profil__yonalish')
            .filter(chat_id=chat_id, user__is_active=True).first())


def _callback(data, bot_chat=None):
    if data == 'fanlar':
        return fanlar()
    m = CALLBACK_FAN.match(data)
    if m:
        return fan_tafsiloti(int(m.group(1)))
    if bot_chat is None:
        return []
    if data.startswith('adm:'):
        return admin_bot.callback(bot_chat, data)
    if data == 'bekor':
        admin_bot.holat_yoz(bot_chat)
        return [Javob("Bekor qilindi.")]
    if data in ('sozlash', 'bild:yoq', 'bild:och', 'uzish?', 'uzish!'):
        hisob = _hisob_top(bot_chat.chat_id)
        if data == 'sozlash':
            return bildirishnoma_sozlash(hisob)
        if data == 'uzish?':
            return uzish_tasdiq(hisob)
        if data == 'uzish!':
            return uzish(hisob)
        return bildirishnoma(hisob, data.split(':')[1])
    return []


def _buyruq(bot_chat, username, matn):
    chat_id = bot_chat.chat_id
    matn = matn.strip()
    admin = admin_bot.adminmi(bot_chat)
    if matn in TUGMALAR:
        nom, arg = TUGMALAR[matn], ''
    elif matn.startswith('/'):
        qismlar = matn.split(None, 1)
        nom = qismlar[0][1:].split('@')[0].lower()
        arg = qismlar[1].strip() if len(qismlar) > 1 else ''
    elif KOD_NAMUNA.match(matn):                       # kodning o'zini yuborish ham yetarli
        nom, arg = 'ulash', matn
    else:
        return nomalum(_hisob_top(chat_id), admin)

    if nom == 'burxon':
        return admin_bot.kirish(bot_chat)
    if nom == 'ulash' or (nom == 'start' and arg):
        return ulash(chat_id, username, arg)
    if nom in ('yordam', 'help'):
        return yordam()
    if nom == 'fanlar':
        return fanlar()
    if nom == 'oqituvchilar':
        return oqituvchilar()
    if nom == 'aloqa':
        return aloqa()
    if nom == 'sayt':
        return sayt_haqida()

    hisob = _hisob_top(chat_id)
    if nom == 'start':
        return tanishtiruv(hisob, admin)
    if nom == 'ulashyordam':
        return ulash_yordami(hisob)
    if nom == 'uzish':
        return uzish(hisob)
    if nom == 'bildirishnoma':
        return bildirishnoma(hisob, arg)
    if nom == 'sozlash':
        return bildirishnoma_sozlash(hisob)
    if nom in ('hisob', 'holat'):
        return holat(hisob)
    if nom == 'baholar':
        return baholar(hisob)
    if nom == 'testlar':
        return testlar(hisob)
    if nom == 'tekshirish':
        return tekshiriladiganlar(hisob)
    return nomalum(hisob, admin)
