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
from dataclasses import dataclass, field
from html import escape, unescape

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.html import strip_tags

from core.models import KasbFani, Oqituvchi, SaytMalumoti

from . import cheklov, sozlama
from .models import KOD_ALIFBOSI, KOD_UZUNLIGI, BoglashKodi, TelegramHisob, kod_hashi

log = logging.getLogger('telegram_bot')

CHEGARA = 4096              # Telegram xabar uzunligi
BOLISH_CHEGARASI = 3800     # bo'lishda zaxira bilan
MAKS_MATN = 1000            # kiruvchi matn (ortig'i kesiladi)
KOD_NAMUNA = re.compile(rf'^[{KOD_ALIFBOSI}]{{{KOD_UZUNLIGI}}}$')
USERNAME_NAMUNA = re.compile(r'^[A-Za-z0-9_]{1,64}$')
CALLBACK_FAN = re.compile(r'^fan:(\d{1,9})$')
MAKS_TUGMA = 40


@dataclass
class Javob:
    matn: str
    tugmalar: list = field(default_factory=list)      # inline_keyboard


@dataclass
class Natija:
    chat_id: int
    javoblar: list
    callback_id: str = ''


def e(qiymat):
    return escape(str(qiymat if qiymat is not None else ''), quote=False)


def bol(bloklar, chegara=BOLISH_CHEGARASI):
    """Bloklarni (har biri bitta butun HTML parcha) 4096 belgidan oshmaydigan xabarlarga yig'adi."""
    xabarlar, joriy = [], ''
    for blok in bloklar:
        blok = blok[:CHEGARA - 100]
        if joriy and len(joriy) + len(blok) + 2 > chegara:
            xabarlar.append(joriy)
            joriy = ''
        joriy = f"{joriy}\n\n{blok}" if joriy else blok
    if joriy:
        xabarlar.append(joriy)
    return xabarlar


def _javoblar(bloklar, tugmalar=None):
    xabarlar = bol(bloklar)
    return [Javob(m, tugmalar if i == len(xabarlar) - 1 else []) for i, m in enumerate(xabarlar)]


def oddiy_matn(html, n):
    """Saytdagi (tozalangan) HTML matnni oddiy matnga aylantiradi va n belgigacha qisqartiradi."""
    matn = ' '.join(unescape(strip_tags(html or '')).split())
    return matn if len(matn) <= n else matn[:n - 1].rstrip() + '…'


BUYRUQLAR = (
    ("/fanlar", "fanlar va mutaxassisliklar"),
    ("/oqituvchilar", "o'qituvchilar ro'yxati"),
    ("/aloqa", "manzil, telefon, ish vaqti"),
    ("/ulash <i>kod</i>", "Telegramni sayt hisobingizga ulash"),
    ("/uzish", "bog'lanishni o'chirish"),
    ("/bildirishnoma", "bildirishnomani yoqish / o'chirish"),
    ("/holat", "o'z ma'lumotlaringiz (ulangan bo'lsa)"),
    ("/yordam", "shu ro'yxat"),
)


def buyruqlar_matni():
    return '\n'.join(f"{b} — {t}" for b, t in BUYRUQLAR)


# ==========================================================================
# Buyruqlar
# ==========================================================================
def tanishtiruv(hisob=None):
    sayt = SaytMalumoti.load()
    boshi = f"👋 Assalomu alaykum! Men <b>{e(sayt.muassasa_qisqa_nomi)}</b> o'quv platformasining botiman.\n"
    boshi += ("Saytdagi hisobingiz ulangan — yangi mavzu, baho va test natijalari haqida xabar olasiz."
              if hisob else
              "Ma'lumot olish uchun buyruqlardan foydalaning. Bildirishnoma olish uchun saytdagi kabinetingizdan "
              "«Telegramni ulash» bo'limida kod oling va menga <code>/ulash KOD</code> deb yuboring.")
    return [Javob(f"{boshi}\n\n<b>Buyruqlar:</b>\n{buyruqlar_matni()}")]


def yordam():
    return [Javob(f"<b>Buyruqlar:</b>\n{buyruqlar_matni()}\n\n"
                  "ℹ️ Parolingizni botga HECH QACHON yubormang — bot uni so'ramaydi.")]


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
    ism = getattr(getattr(obj.user, 'profil', None), 'toliq_ism', obj.user.username)
    return [Javob(f"✅ Ulandi: <b>{e(ism)}</b>.\nEndi yangi mavzu, baho va test natijalari haqida xabar olasiz. "
                  "O'chirish: /bildirishnoma, uzish: /uzish.")]


def uzish(hisob):
    if not hisob:
        return [Javob("Bu Telegram hech qanday hisobga ulanmagan.")]
    hisob.delete()
    return [Javob("Bog'lanish o'chirildi. Endi bildirishnoma kelmaydi. Qayta ulash: saytdagi kabinet → «Telegramni ulash».")]


def bildirishnoma(hisob, arg):
    if not hisob:
        return [Javob(YOPIQ_JAVOB)]
    arg = (arg or '').strip().lower()
    if arg in ('yoq', 'yoqish', 'on', 'ha'):
        hisob.bildirishnoma_yoqilgan = True
    elif arg in ('och', 'ochir', 'ochirish', 'off', "o'chir", "o'chirish", 'yoq emas'):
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
    return [Javob('\n'.join(qatorlar))]


def nomalum():
    return [Javob("Kechirasiz, buni tushunmadim 🙂 Buyruqlar ro'yxati uchun /yordam yuboring.")]


# ==========================================================================
# Yo'naltiruvchi
# ==========================================================================
def _chat_id(chat):
    try:
        v = int(chat.get('id'))
    except (TypeError, ValueError, AttributeError):
        return None
    return v if -(2 ** 62) < v < 2 ** 62 else None


def ishla(update):
    """Telegram update'ini qayta ishlaydi. Natija yoki None (e'tiborsiz qoldirilgan)."""
    if not isinstance(update, dict):
        return None
    callback = update.get('callback_query')
    if isinstance(callback, dict):
        xabar = callback.get('message') if isinstance(callback.get('message'), dict) else {}
        chat, matn, callback_id = xabar.get('chat'), '', str(callback.get('id') or '')[:128]
        data = str(callback.get('data') or '')[:64]
        username = (callback.get('from') or {}).get('username', '') if isinstance(callback.get('from'), dict) else ''
    else:
        xabar = update.get('message')
        if not isinstance(xabar, dict):
            return None
        chat, callback_id, data = xabar.get('chat'), '', ''
        matn = str(xabar.get('text') or '')[:MAKS_MATN]
        username = (xabar.get('from') or {}).get('username', '') if isinstance(xabar.get('from'), dict) else ''
    if not isinstance(chat, dict) or chat.get('type') != 'private':
        return None                                    # guruh/kanal xabarlariga javob berilmaydi
    chat_id = _chat_id(chat)
    if chat_id is None:
        return None
    username = username if isinstance(username, str) and USERNAME_NAMUNA.match(username) else ''

    n = cheklov.xabar_soni(chat_id)
    if cheklov.oshdimi(n):
        log.info("Telegram: chat tezlik chegarasidan oshdi")
        if n == cheklov._limit() + 1:                  # bir marta ogohlantiramiz, keyin jim
            return Natija(chat_id, [Javob("Juda tez yozyapsiz. Bir daqiqadan keyin qayta urinib ko'ring.")], callback_id)
        return None

    if callback_id:
        return Natija(chat_id, _callback(data), callback_id)
    return Natija(chat_id, _buyruq(chat_id, username, matn), '')


def _callback(data):
    if data == 'fanlar':
        return fanlar()
    m = CALLBACK_FAN.match(data)
    return fan_tafsiloti(int(m.group(1))) if m else []


def _buyruq(chat_id, username, matn):
    qismlar = matn.strip().split(None, 1)
    if not qismlar or not qismlar[0].startswith('/'):
        return nomalum()
    nom = qismlar[0][1:].split('@')[0].lower()
    arg = qismlar[1].strip() if len(qismlar) > 1 else ''
    hisob = None
    if nom in ('uzish', 'bildirishnoma', 'holat', 'start'):
        hisob = TelegramHisob.objects.select_related('user__profil__oquv_guruhi', 'user__profil__yonalish').filter(
            chat_id=chat_id).first()

    if nom == 'start':
        return ulash(chat_id, username, arg) if arg else tanishtiruv(hisob)
    if nom in ('yordam', 'help'):
        return yordam()
    if nom == 'fanlar':
        return fanlar()
    if nom == 'oqituvchilar':
        return oqituvchilar()
    if nom == 'aloqa':
        return aloqa()
    if nom == 'ulash':
        return ulash(chat_id, username, arg)
    if nom == 'uzish':
        return uzish(hisob)
    if nom == 'bildirishnoma':
        return bildirishnoma(hisob, arg)
    if nom == 'holat':
        return holat(hisob)
    return nomalum()
