"""
Bot ichidagi admin panel: /burxon -> parol -> inline tugmali boshqaruv.

Xavfsizlik:
  * parol faqat .env da (TELEGRAM_ADMIN_PAROL); bo'sh bo'lsa panel butunlay o'chiq;
  * parol yozilgan xabar chatdan darhol o'chiriladi;
  * bitta chatdan 5 ta xato -> 30 daqiqa blok; hamma chatlardan sutkasiga 30 ta xato -> yangi chatlar
    uchun kirish sutka oxirigacha yopiladi (qisqa parolni ko'p akkauntdan taxmin qilishga qarshi).
    Joriy parol bilan avval kirgan chatga bu umumiy blok ta'sir qilmaydi — begonalar adminni
    tashqarida qoldira olmaydi;
  * sessiya 2 soat harakatsizlikdan keyin, har holda 12 soatdan keyin tugaydi;
  * parol o'zgartirilsa, eski sessiyalar darhol bekor bo'ladi;
  * HAR BIR admin tugmasi bosilganda sessiya qayta tekshiriladi.
"""

import hmac
import logging
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import F, Q
from django.utils import timezone
from django.utils.crypto import salted_hmac

from accounts.models import Profil

from . import api, bildirish, sozlama
from .models import BildirishnomaJurnali, BotChat, BotSozlama, TelegramHisob
from .xabar import Javob, e, tugma

log = logging.getLogger('telegram_bot')

J = BildirishnomaJurnali
SESSIYA = timedelta(hours=2)
MAKS_SESSIYA = timedelta(hours=12)
CHAT_XATO_LIMIT = 5
CHAT_BLOK = timedelta(minutes=30)
UMUMIY_XATO_LIMIT = 30
UMUMIY_OYNA = timedelta(days=1)
SAHIFA = 8
MAKS_ELON = 3000
MAKS_SALOM = 800

AUDITORIYA = {
    'bot': "Botdagi hamma",
    'hammasi': "Ulangan hisoblar",
    'talaba': "Talabalar",
    'oqituvchi': "O'qituvchilar",
}

# Admin hamma uchun o'chira oladigan avtomatik bildirishnoma turlari
BOSHQARILADIGAN = (J.Turi.YANGI_MAVZU, J.Turi.YANGI_MATERIAL, J.Turi.BAHO, J.Turi.TEST,
                   J.Turi.TOPSHIRIQ, J.Turi.HISOB)

ORQAGA = [tugma("⬅️ Admin menyu", 'adm:menu')]
BEKOR = [tugma("✖️ Bekor qilish", 'adm:menu')]
BLOK_JAVOBI = "⛔️ Juda ko'p noto'g'ri urinish. Keyinroq qayta urinib ko'ring."


def _parol_izi():
    return salted_hmac('telegram_bot.admin', sozlama.admin_paroli(), algorithm='sha256').hexdigest()


def _tanish(chat):
    """Bu chat joriy parol bilan avval kirganmi (va admin uni chiqarib yubormaganmi)?"""
    return bool(sozlama.admin_paroli() and chat.admin_iz
                and hmac.compare_digest(chat.admin_iz, _parol_izi()))


def adminmi(chat):
    hozir = timezone.now()
    return bool(_tanish(chat) and chat.admin_gacha and chat.admin_gacha > hozir
                and chat.admin_kirgan and hozir - chat.admin_kirgan < MAKS_SESSIYA)


def _uzaytir(chat):
    chat.admin_gacha = timezone.now() + SESSIYA
    chat.save(update_fields=['admin_gacha'])


def holat_yoz(chat, holat='', **data):
    """Bot shu chatdan nima yozilishini kutayotganini saqlaydi (bo'sh — hech narsa)."""
    chat.holat, chat.holat_data = holat, data
    chat.save(update_fields=['holat', 'holat_data'])


# ==========================================================================
# Kirish
# ==========================================================================
def kirish(chat):
    """/burxon buyrug'i."""
    if not sozlama.admin_paroli():
        return [Javob("Admin panel o'chirilgan (serverda parol sozlanmagan).")]
    if adminmi(chat):
        holat_yoz(chat)
        _uzaytir(chat)
        return [menyu()]
    if _bloklanganmi(chat):
        return [Javob(BLOK_JAVOBI)]
    holat_yoz(chat, 'parol')
    return [Javob("🔐 <b>Admin panel</b>\n\nParolni yuboring:", [[tugma("✖️ Bekor qilish", 'bekor')]])]


def _bloklanganmi(chat):
    hozir = timezone.now()
    if chat.parol_blok_gacha and chat.parol_blok_gacha > hozir:
        return True
    if _tanish(chat):
        return False                               # umumiy blok tanish adminga tegmaydi
    s = BotSozlama.load()
    return bool(s.parol_xato_boshi and hozir - s.parol_xato_boshi < UMUMIY_OYNA
                and s.parol_xato_soni >= UMUMIY_XATO_LIMIT)


def parol_tekshir(chat, matn):
    if _bloklanganmi(chat):
        holat_yoz(chat)
        return [Javob(BLOK_JAVOBI)]
    parol = sozlama.admin_paroli()
    if parol and hmac.compare_digest(matn.strip().encode('utf-8'), parol.encode('utf-8')):
        chat.parol_xato, chat.parol_blok_gacha = 0, None
        chat.holat, chat.holat_data = '', {}
        chat.admin_kirgan = timezone.now()
        chat.admin_gacha = chat.admin_kirgan + SESSIYA
        chat.admin_iz = _parol_izi()
        chat.save()
        log.info("Telegram: admin panelga kirildi (chat yozuvi %s)", chat.pk)
        return [Javob("✅ Parol to'g'ri. Xush kelibsiz!"), menyu()]
    _xatoni_sana(chat)
    if _bloklanganmi(chat):
        holat_yoz(chat)
        return [Javob(BLOK_JAVOBI)]
    return [Javob("❌ Parol noto'g'ri. Qayta yuboring:", [[tugma("✖️ Bekor qilish", 'bekor')]])]


def _xatoni_sana(chat):
    hozir = timezone.now()
    chat.parol_xato += 1
    if chat.parol_xato >= CHAT_XATO_LIMIT:
        chat.parol_xato, chat.parol_blok_gacha = 0, hozir + CHAT_BLOK
    chat.save(update_fields=['parol_xato', 'parol_blok_gacha'])
    s = BotSozlama.load()
    if not s.parol_xato_boshi or hozir - s.parol_xato_boshi >= UMUMIY_OYNA:
        BotSozlama.objects.filter(pk=s.pk).update(parol_xato_boshi=hozir, parol_xato_soni=1)
    else:
        BotSozlama.objects.filter(pk=s.pk).update(parol_xato_soni=F('parol_xato_soni') + 1)
    log.warning("Telegram: admin paroli noto'g'ri kiritildi (chat yozuvi %s)", chat.pk)


# ==========================================================================
# Sahifalar
# ==========================================================================
def menyu():
    texnik = "\n\n🚧 <b>Texnik ishlar rejimi yoqilgan.</b>" if BotSozlama.load().texnik_ishlar else ''
    return Javob(f"🛠 <b>Admin panel</b>\nKerakli bo'limni tanlang:{texnik}", [
        [tugma("📊 Statistika", 'adm:stat'), tugma("📢 E'lon yuborish", 'adm:elon')],
        [tugma("👥 Foydalanuvchilar", 'adm:users:0'), tugma("🔍 Qidirish", 'adm:qidir')],
        [tugma("🔔 Bildirishnomalar", 'adm:turlar'), tugma("⚙️ Sozlamalar", 'adm:sozlama')],
        [tugma("🧾 Xatolar jurnali", 'adm:jurnal'), tugma("🖥 Bot holati", 'adm:tizim')],
        [tugma("🚪 Paneldan chiqish", 'adm:chiqish')],
    ])


def statistika():
    hozir = timezone.now()
    sutka, hafta = hozir - timedelta(days=1), hozir - timedelta(days=7)
    chatlar, hisoblar = BotChat.objects, TelegramHisob.objects
    User = get_user_model()
    jurnal_qs = J.objects.filter(vaqt__gte=sutka)
    matn = (
        "📊 <b>Statistika</b>\n\n"
        "<b>Bot</b>\n"
        f"👤 Foydalanuvchilar: <b>{chatlar.count()}</b>\n"
        f"🟢 So'nggi 24 soatda faol: <b>{chatlar.filter(oxirgi__gte=sutka).count()}</b>\n"
        f"🆕 So'nggi 7 kunda yangi: <b>{chatlar.filter(birinchi__gte=hafta).count()}</b>\n"
        f"⛔️ Bloklangan: <b>{chatlar.filter(bloklangan=True).count()}</b>\n\n"
        "<b>Ulangan hisoblar</b>\n"
        f"🔗 Jami: <b>{hisoblar.count()}</b>\n"
        f"🎓 Talabalar: <b>{hisoblar.filter(user__profil__rol=Profil.Rol.TALABA).count()}</b>\n"
        f"👨‍🏫 O'qituvchilar: <b>{hisoblar.filter(user__profil__rol=Profil.Rol.OQITUVCHI).count()}</b>\n"
        f"🔔 Bildirishnomasi yoqilgan: <b>{hisoblar.filter(bildirishnoma_yoqilgan=True).count()}</b>\n\n"
        "<b>Sayt</b>\n"
        f"👥 Hisoblar: <b>{User.objects.count()}</b> (botga ulanmagan: "
        f"<b>{User.objects.filter(telegram_hisob__isnull=True).count()}</b>)\n\n"
        "<b>Bildirishnomalar (24 soat)</b>\n"
        f"✅ Yuborildi: <b>{jurnal_qs.filter(holat=J.Holat.YUBORILDI).count()}</b>\n"
        f"⚠️ Xato: <b>{jurnal_qs.exclude(holat=J.Holat.YUBORILDI).count()}</b>"
    )
    return Javob(matn, [[tugma("🔄 Yangilash", 'adm:stat')], ORQAGA])


# --- E'lon ---------------------------------------------------------------------
def elon_chatlari(auditoriya):
    """[(user_id | None, chat_id), ...] — bloklangan chatlarsiz."""
    if auditoriya == 'bot':
        idlar = {c: None for c in BotChat.objects.values_list('chat_id', flat=True)}
        idlar.update({c: u for u, c in TelegramHisob.objects.values_list('user_id', 'chat_id')})
        juftlar = [(u, c) for c, u in idlar.items()]
    else:
        juftlar = list(bildirish.elon_oluvchilari(auditoriya).values_list('user_id', 'chat_id'))
    taqiq = set(BotChat.objects.filter(bloklangan=True).values_list('chat_id', flat=True))
    return [(u, c) for u, c in juftlar if c not in taqiq]


def elon_menyu():
    tugmalar = [[tugma(f"{nom} ({len(elon_chatlari(k))})", f'adm:elon:{k}')] for k, nom in AUDITORIYA.items()]
    return Javob("📢 <b>E'lon yuborish</b>\n\nKimlarga yuboriladi?", tugmalar + [ORQAGA])


def elon_matni(chat, matn):
    auditoriya = chat.holat_data.get('aud')
    if auditoriya not in AUDITORIYA:
        holat_yoz(chat)
        return [menyu()]
    if len(matn) > MAKS_ELON:
        return [Javob(f"Matn juda uzun ({len(matn)} belgi). {MAKS_ELON} belgigacha qisqartiring.", [BEKOR])]
    holat_yoz(chat, 'elon_tasdiq', aud=auditoriya, matn=matn)
    soni = len(elon_chatlari(auditoriya))
    return [Javob(
        f"👀 <b>Ko'rib chiqing</b>\n\n📢 <b>E'lon</b>\n{e(matn)}\n\n———\n"
        f"Kimlarga: <b>{AUDITORIYA[auditoriya]}</b> — {soni} ta",
        [[tugma("✅ Yuborish", 'adm:elonyubor')], BEKOR])]


def elonni_yubor(chat):
    matn, auditoriya = chat.holat_data.get('matn'), chat.holat_data.get('aud')
    if chat.holat != 'elon_tasdiq' or not matn or auditoriya not in AUDITORIYA:
        return Javob("Bu e'lon allaqachon yuborilgan yoki bekor qilingan.", [ORQAGA])
    holat_yoz(chat)                                # tugma ikki marta bosilsa takror yuborilmaydi
    soni = bildirish.chatlarga_yubor(elon_chatlari(auditoriya), f"📢 <b>E'lon</b>\n{e(matn)}", J.Turi.ELON)
    return Javob(f"✅ E'lon <b>{soni}</b> ta foydalanuvchiga yuborilmoqda.", [ORQAGA])


# --- Foydalanuvchilar ------------------------------------------------------------
def _hisoblar_lugati(chatlar):
    qs = TelegramHisob.objects.select_related('user__profil').filter(chat_id__in=[c.chat_id for c in chatlar])
    return {h.chat_id: h for h in qs}


def _nom(chat, hisob=None):
    if hisob:
        profil = getattr(hisob.user, 'profil', None)
        return profil.toliq_ism if profil else hisob.user.username
    return chat.ism or (f"@{chat.username}" if chat.username else f"Foydalanuvchi #{chat.pk}")


def _royxat_tugmalari(chatlar):
    hisoblar = _hisoblar_lugati(chatlar)
    tugmalar = []
    for c in chatlar:
        h = hisoblar.get(c.chat_id)
        belgi = '⛔️' if c.bloklangan else ('🔗' if h else '👤')
        tugmalar.append([tugma(f"{belgi} {_nom(c, h)}", f'adm:user:{c.pk}')])
    return tugmalar


def foydalanuvchilar(sahifa):
    jami = BotChat.objects.count()
    oxirgi = max((jami - 1) // SAHIFA, 0)
    sahifa = min(max(sahifa, 0), oxirgi)
    chatlar = list(BotChat.objects.order_by('-oxirgi', '-pk')[sahifa * SAHIFA:(sahifa + 1) * SAHIFA])
    varaq = []
    if sahifa > 0:
        varaq.append(tugma("◀️ Oldingi", f'adm:users:{sahifa - 1}'))
    if sahifa < oxirgi:
        varaq.append(tugma("Keyingi ▶️", f'adm:users:{sahifa + 1}'))
    tugmalar = _royxat_tugmalari(chatlar) + ([varaq] if varaq else []) + [ORQAGA]
    return Javob(f"👥 <b>Foydalanuvchilar</b> — {jami} ta ({sahifa + 1}/{oxirgi + 1}-sahifa)\n"
                 "🔗 hisob ulangan · 👤 ulanmagan · ⛔️ bloklangan", tugmalar)


def qidiruv(chat, matn):
    q = matn.strip().lstrip('@')[:64]
    holat_yoz(chat)
    ulangan = TelegramHisob.objects.filter(
        Q(user__username__icontains=q) | Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q)
    ).values_list('chat_id', flat=True)
    chatlar = list(BotChat.objects.filter(
        Q(username__icontains=q) | Q(ism__icontains=q) | Q(chat_id__in=ulangan)).order_by('-oxirgi')[:SAHIFA * 2])
    sarlavha = f"🔍 «{e(q)}» bo'yicha: {len(chatlar)} ta" if chatlar else f"🔍 «{e(q)}» bo'yicha hech kim topilmadi."
    return [Javob(sarlavha, _royxat_tugmalari(chatlar) + [[tugma("🔍 Yana qidirish", 'adm:qidir')], ORQAGA])]


def foydalanuvchi(pk):
    c = BotChat.objects.filter(pk=pk).first()
    if not c:
        return Javob("Foydalanuvchi topilmadi.", [ORQAGA])
    h = _hisoblar_lugati([c]).get(c.chat_id)
    qator = [f"👤 <b>{e(_nom(c, h))}</b>"]
    if c.username:
        qator.append(f"Telegram: @{e(c.username)}")
    qator.append(f"Botga birinchi kirgan: {timezone.localtime(c.birinchi):%d.%m.%Y %H:%M}")
    qator.append(f"Oxirgi faollik: {timezone.localtime(c.oxirgi):%d.%m.%Y %H:%M}")
    qator.append("Holat: " + ("⛔️ bloklangan" if c.bloklangan else "🟢 faol"))
    tugmalar = [[tugma("✉️ Xabar yozish", f'adm:yoz:{c.pk}'),
                 tugma("✅ Blokdan chiqarish" if c.bloklangan else "⛔️ Bloklash", f'adm:blok:{c.pk}')]]
    if h:
        profil = getattr(h.user, 'profil', None)
        qator.append(f"\n🔗 Sayt hisobi: <code>{e(h.user.username)}</code>")
        if profil:
            qator.append(f"Rol: {e(profil.get_rol_display())}")
        qator.append("Bildirishnoma: " + ("yoqilgan 🔔" if h.bildirishnoma_yoqilgan else "o'chirilgan 🔕"))
        tugmalar.append([tugma("🔕 Bildirishnomani o'chirish" if h.bildirishnoma_yoqilgan
                               else "🔔 Bildirishnomani yoqish", f'adm:bild:{c.pk}')])
        tugmalar.append([tugma("✂️ Hisobni uzish", f'adm:uzish:{c.pk}')])
    else:
        qator.append("\nSayt hisobi ulanmagan.")
    tugmalar.append([tugma("⬅️ Ro'yxat", 'adm:users:0'), ORQAGA[0]])
    return Javob('\n'.join(qator), tugmalar)


def shaxsiy_xabar(chat, matn):
    nishon = BotChat.objects.filter(pk=chat.holat_data.get('pk')).first()
    holat_yoz(chat)
    if not nishon:
        return [Javob("Foydalanuvchi topilmadi.", [ORQAGA])]
    orqaga = [[tugma("⬅️ Foydalanuvchi", f'adm:user:{nishon.pk}')], ORQAGA]
    hisob = TelegramHisob.objects.filter(chat_id=nishon.chat_id).first()
    soni = bildirish.chatlarga_yubor([(hisob.user_id if hisob else None, nishon.chat_id)],
                                     f"✉️ <b>Administratordan xabar</b>\n{e(matn[:MAKS_ELON])}", J.Turi.ELON)
    return [Javob("✅ Xabar yuborilmoqda." if soni else "Bu foydalanuvchi bloklangan — xabar yuborilmadi.", orqaga)]


# --- Bildirishnoma turlari ------------------------------------------------------------
def turlar():
    ochirilgan = set(BotSozlama.load().ochirilgan_turlar)
    tugmalar = [[tugma(f"{'🔕' if t.value in ochirilgan else '🔔'} {t.label}", f'adm:tur:{t.value}')]
                for t in BOSHQARILADIGAN]
    return Javob("🔔 <b>Avtomatik bildirishnomalar</b>\nBosib yoqing yoki o'chiring (hamma uchun):\n"
                 "🔔 yoqilgan · 🔕 o'chirilgan", tugmalar + [ORQAGA])


def turni_almashtir(kod):
    if kod in {t.value for t in BOSHQARILADIGAN}:
        s = BotSozlama.load()
        s.ochirilgan_turlar = sorted(set(s.ochirilgan_turlar) ^ {kod})
        s.save(update_fields=['ochirilgan_turlar'])
    return turlar()


# --- Sozlamalar ---------------------------------------------------------------
def sozlamalar():
    s = BotSozlama.load()
    salom = e(s.salom_matni) if s.salom_matni else "<i>standart matn</i>"
    rejim = "yoqilgan 🚧" if s.texnik_ishlar else "o'chirilgan"
    tugmalar = [
        [tugma("✅ Texnik ishlarni tugatish" if s.texnik_ishlar else "🚧 Texnik ishlar rejimi", 'adm:texnik')],
        [tugma("✏️ Salomlashuv matni", 'adm:salom')],
    ]
    if s.salom_matni:
        tugmalar.append([tugma("↩️ Standart matnga qaytarish", 'adm:salom0')])
    tugmalar.append([tugma("🚷 Boshqa adminlarni chiqarish", 'adm:chiqarhamma')])
    return Javob(
        "⚙️ <b>Sozlamalar</b>\n\n"
        f"Texnik ishlar rejimi: <b>{rejim}</b>\n"
        "(yoqilsa, bot oddiy foydalanuvchilarga «texnik ishlar» deb javob beradi)\n\n"
        f"Salomlashuv matni:\n{salom}", tugmalar + [ORQAGA])


def salom_saqla(chat, matn):
    if len(matn) > MAKS_SALOM:
        return [Javob(f"Matn juda uzun. {MAKS_SALOM} belgigacha yozing.", [BEKOR])]
    s = BotSozlama.load()
    s.salom_matni = matn.strip()
    s.save(update_fields=['salom_matni'])
    holat_yoz(chat)
    return [Javob("✅ Salomlashuv matni saqlandi."), sozlamalar()]


# --- Jurnal va tizim -----------------------------------------------------------
def jurnal():
    xatolar = list(J.objects.exclude(holat=J.Holat.YUBORILDI)[:10])
    if not xatolar:
        return Javob("🧾 <b>Xatolar jurnali</b>\n\nXatolar yo'q ✅", [ORQAGA])
    qatorlar = ["🧾 <b>So'nggi xatolar</b>"]
    for x in xatolar:
        qatorlar.append(f"• {timezone.localtime(x.vaqt):%d.%m %H:%M} — {e(x.get_turi_display())}: "
                        f"{e((x.xato_matni or x.get_holat_display())[:120])}")
    return Javob('\n'.join(qatorlar), [[tugma("🗑 Xatolarni tozalash", 'adm:jurnaltozala')], ORQAGA])


def tizim():
    qatorlar = ["🖥 <b>Bot holati</b>\n"]
    qatorlar.append(f"Bot: @{e(sozlama.bot_nomi())}" if sozlama.bot_nomi() else "Bot nomi: kiritilmagan")
    qatorlar.append(f"Sayt: {e(sozlama.sayt_url() or 'kiritilmagan')}")
    try:
        d = api.chaqir('getWebhookInfo')
        d = d if isinstance(d, dict) else {}
        qatorlar.append("Webhook: " + ("✅ o'rnatilgan" if d.get('url') else "❌ o'rnatilmagan"))
        qatorlar.append(f"Navbatdagi yangilanishlar: {d.get('pending_update_count', 0)}")
        if d.get('last_error_message'):
            qatorlar.append(f"So'nggi xato: {e(api.tozala(d['last_error_message'])[:200])}")
    except (api.TelegramXato, OSError) as x:
        qatorlar.append(f"Telegram bilan bog'lanib bo'lmadi: {type(x).__name__}")
    return Javob('\n'.join(qatorlar), [
        [tugma("🔄 Yangilash", 'adm:tizim'), tugma("📋 Buyruqlar menyusi", 'adm:buyruqlar')], ORQAGA])


def buyruqlar_menyusini_ornat():
    try:
        api.buyruqlar_ornat()
    except (api.TelegramXato, OSError):
        return Javob("❌ Buyruqlar menyusini o'rnatib bo'lmadi. Keyinroq urinib ko'ring.", [ORQAGA])
    return Javob("✅ Telegramdagi «/» buyruqlar menyusi yangilandi.", [ORQAGA])


# ==========================================================================
# Yo'naltiruvchi
# ==========================================================================
KUTILADIGAN = {'elon': elon_matni, 'yoz': shaxsiy_xabar, 'qidir': qidiruv, 'salom': salom_saqla}


def matn_keldi(chat, matn):
    """Admin biror narsa yozishi kutilayotgan holat. Mos holat bo'lmasa — None."""
    if chat.holat not in KUTILADIGAN or not adminmi(chat):
        return None
    _uzaytir(chat)
    if not matn.strip():
        return [Javob("Faqat matn yuboring.", [BEKOR])]
    return KUTILADIGAN[chat.holat](chat, matn)


def callback(chat, data):
    """`adm:...` tugmalari. Javoblar ro'yxati."""
    if not adminmi(chat):
        return [Javob("🔐 Sessiya tugagan. Qayta kirish uchun /burxon yuboring.")]
    _uzaytir(chat)
    _, amal, arg = (data.split(':', 2) + ['', ''])[:3]
    son = int(arg) if arg.isdecimal() and len(arg) < 10 else 0

    if amal == 'elonyubor':
        return [elonni_yubor(chat)]
    holat_yoz(chat)                                # boshqa tugma bosildi — kutilayotgan matn bekor

    if amal == 'chiqish':
        chat.admin_gacha = None
        chat.save(update_fields=['admin_gacha'])
        return [Javob("🚪 Admin paneldan chiqdingiz. Qayta kirish: /burxon")]
    if amal == 'stat':
        return [statistika()]
    if amal == 'elon':
        if arg not in AUDITORIYA:
            return [elon_menyu()]
        holat_yoz(chat, 'elon', aud=arg)
        return [Javob(f"✏️ <b>{AUDITORIYA[arg]}</b> uchun e'lon matnini yozib yuboring:", [BEKOR])]
    if amal == 'users':
        return [foydalanuvchilar(son)]
    if amal == 'user':
        return [foydalanuvchi(son)]
    if amal == 'qidir':
        holat_yoz(chat, 'qidir')
        return [Javob("🔍 Ism yoki username yozib yuboring:", [BEKOR])]
    if amal in ('yoz', 'blok', 'uzish', 'bild'):
        nishon = BotChat.objects.filter(pk=son).first()
        if not nishon:
            return [Javob("Foydalanuvchi topilmadi.", [ORQAGA])]
        if amal == 'yoz':
            holat_yoz(chat, 'yoz', pk=nishon.pk)
            return [Javob("✏️ Xabar matnini yozib yuboring:", [BEKOR])]
        if amal == 'blok':
            if nishon.pk != chat.pk:               # admin o'zini bloklab qo'ymasin
                nishon.bloklangan = not nishon.bloklangan
                if nishon.bloklangan:
                    nishon.admin_gacha, nishon.admin_iz = None, ''
                nishon.save(update_fields=['bloklangan', 'admin_gacha', 'admin_iz'])
        elif amal == 'uzish':
            TelegramHisob.objects.filter(chat_id=nishon.chat_id).delete()
        else:
            h = TelegramHisob.objects.filter(chat_id=nishon.chat_id).first()
            if h:
                h.bildirishnoma_yoqilgan = not h.bildirishnoma_yoqilgan
                h.save(update_fields=['bildirishnoma_yoqilgan'])
        return [foydalanuvchi(nishon.pk)]
    if amal == 'turlar':
        return [turlar()]
    if amal == 'tur':
        return [turni_almashtir(arg)]
    if amal == 'sozlama':
        return [sozlamalar()]
    if amal == 'texnik':
        s = BotSozlama.load()
        s.texnik_ishlar = not s.texnik_ishlar
        s.save(update_fields=['texnik_ishlar'])
        return [sozlamalar()]
    if amal == 'salom':
        holat_yoz(chat, 'salom')
        return [Javob("✏️ Yangi salomlashuv matnini yozib yuboring:", [BEKOR])]
    if amal == 'salom0':
        BotSozlama.objects.filter(pk=BotSozlama.load().pk).update(salom_matni='')
        return [sozlamalar()]
    if amal == 'chiqarhamma':
        boshqalar = BotChat.objects.exclude(pk=chat.pk)
        n = boshqalar.filter(admin_gacha__gt=timezone.now()).count()
        boshqalar.update(admin_gacha=None, admin_iz='')
        return [Javob(f"✅ Boshqa admin sessiyalari yopildi: {n} ta.", [ORQAGA])]
    if amal == 'jurnal':
        return [jurnal()]
    if amal == 'jurnaltozala':
        J.objects.exclude(holat=J.Holat.YUBORILDI).delete()
        return [jurnal()]
    if amal == 'tizim':
        return [tizim()]
    if amal == 'buyruqlar':
        return [buyruqlar_menyusini_ornat()]
    return [menyu()]
