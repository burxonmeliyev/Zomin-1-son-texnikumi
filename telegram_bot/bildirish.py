"""
Bildirishnomalar: kim oladi (qabul qiluvchilarni tanlash) va matn.

Maxfiylik qoidalari:
  * yangi mavzu/material — faqat yo'nalishi shu o'quv dasturiga biriktirilgan talabalarga
    (talaba/yonalish.py dagi talaba_holati bilan bir xil nazorat);
  * baho va test natijasi — faqat o'sha talabaning o'ziga;
  * topshiriq yuborilgani — faqat shu talabaning guruh/yo'nalishiga biriktirilgan o'qituvchilarga.
Matnlar HTML (parse_mode) — barcha o'zgaruvchan qiymat html.escape bilan ekranlanadi.
"""

from html import escape

from django.core.cache import cache
from django.urls import reverse

from accounts.models import Profil

from . import sozlama
from .models import BildirishnomaJurnali, BotChat, BotSozlama, TelegramHisob
from .yuborish import fon, yubor_royxat

T = BildirishnomaJurnali.Turi


def e(qiymat):
    """Foydalanuvchi/baza matnini HTML uchun ekranlash."""
    return escape(str(qiymat if qiymat is not None else ''), quote=False)


def havola(yol, matn):
    """<a> havola (SAYT_URL bo'lmasa — bo'sh)."""
    url = sozlama.sayt_havolasi(yol)
    return f'\n<a href="{escape(url, quote=True)}">{e(matn)}</a>' if url else ''


def qisqa(matn, n):
    matn = ' '.join((matn or '').split())
    return matn if len(matn) <= n else matn[:n - 1].rstrip() + '…'


def _hisoblar(profillar_qs):
    """Profillar querysetidan faol, bildirishnoma yoqilgan Telegram hisoblari."""
    return (TelegramHisob.objects
            .filter(bildirishnoma_yoqilgan=True, user__is_active=True,
                    user__profil__in=profillar_qs)
            .select_related('user'))


def _yubor(elementlar, turi):
    """Admin o'chirgan turlar va bloklangan chatlar o'tkazib yuboriladi. Yuboriladiganlar sonini qaytaradi."""
    if not elementlar or turi in BotSozlama.load().ochirilgan_turlar:
        return 0
    taqiq = set(BotChat.objects.filter(bloklangan=True).values_list('chat_id', flat=True))
    elementlar = [x for x in elementlar if x[1] not in taqiq]
    if elementlar:
        fon(yubor_royxat, elementlar, turi)
    return len(elementlar)


def chatlarga_yubor(juftlar, matn, turi):
    """juftlar: [(user_id | None, chat_id), ...] — tayyor HTML matnni yuboradi."""
    return _yubor([(u, c, matn) for u, c in juftlar], turi)


# --- Hisob hodisalari (foydalanuvchining o'ziga) ----------------------------------
def parol_ozgardi(user_id):
    hisob = _hisob(user_id)
    if hisob:
        _yubor([(user_id, hisob.chat_id,
                 "🔐 <b>Parolingiz o'zgartirildi</b>\nAgar buni siz qilmagan bo'lsangiz, darhol administratorga "
                 "murojaat qiling.")], T.HISOB)


def oqituvchi_tasdiqlandi(user_id):
    hisob = _hisob(user_id)
    if hisob:
        _yubor([(user_id, hisob.chat_id,
                 "✅ <b>Hisobingiz tasdiqlandi</b>\nO'qituvchi paneli endi sizga ochiq."
                 + havola(reverse('panel:bosh'), "Panelni ochish"))], T.HISOB)


# --- Yangi mavzu / material (talabalarga, yo'nalish nazorati bilan) ---------------
def dastur_talabalari():
    """Hozir o'quv dasturiga kira oladigan talabalarning Telegram hisoblari."""
    from talaba.yonalish import talaba_holati

    hisoblar = _hisoblar(Profil.objects.filter(rol=Profil.Rol.TALABA))
    hisoblar = hisoblar.select_related('user__profil__oquv_guruhi__yonalish', 'user__profil__yonalish')
    return [h for h in hisoblar if talaba_holati(h.user.profil).ruxsat]


def yangi_mavzu(mavzu_id):
    from courses.models import Mavzu

    mavzu = Mavzu.objects.filter(pk=mavzu_id, holati=Mavzu.Holat.TAYYOR).first()
    if not mavzu:
        return
    # Mavzu qoralama <-> tayyor qilib o'zgartirilsa, talabalar 6 soat ichida takror xabar olmaydi
    if not cache.add(f'tg:mavzu-xabar:{mavzu.pk}', 1, 6 * 3600):
        return
    cache.set(f'tg:mavzu:{mavzu.pk}', 1, 600)          # shu mavzuga darrov qo'shilgan materiallar takror yozmasin
    matn = (f"📚 <b>Yangi mavzu</b>\n{mavzu.tartib}-mavzu. {e(mavzu.nomi)}\n"
            f"{e(mavzu.get_mashgulot_turi_display())} · {mavzu.soat} soat"
            + havola(mavzu.get_absolute_url(), "Mavzuni ochish"))
    _yubor([(h.user_id, h.chat_id, matn) for h in dastur_talabalari()], T.YANGI_MAVZU)


def yangi_material(material_id):
    from courses.models import Material, Mavzu

    mat = Material.objects.select_related('mavzu').filter(pk=material_id).first()
    if not mat or mat.mavzu.holati != Mavzu.Holat.TAYYOR:
        return                                              # qoralama mavzu talabaga ko'rinmaydi
    if not cache.add(f'tg:mavzu:{mat.mavzu_id}', 1, 600):   # 10 daqiqada bitta mavzu uchun bitta xabar
        return
    mavzu = mat.mavzu
    matn = (f"📎 <b>Yangi material</b>\n{mavzu.tartib}-mavzu. {e(mavzu.nomi)}\n{e(qisqa(mat.sarlavha, 120))}"
            + havola(mavzu.get_absolute_url(), "Mavzuni ochish"))
    _yubor([(h.user_id, h.chat_id, matn) for h in dastur_talabalari()], T.YANGI_MATERIAL)


# --- Baho / test (talabaning o'ziga) --------------------------------------------
def _hisob(user_id):
    return TelegramHisob.objects.filter(user_id=user_id, bildirishnoma_yoqilgan=True, user__is_active=True).first()


def baholandi(javob_id):
    from talaba.models import TopshiriqJavobi

    H = TopshiriqJavobi.Holat
    j = TopshiriqJavobi.objects.select_related('mashq__mavzu').filter(
        pk=javob_id, holati__in=[H.BAHOLANGAN, H.QAYTARILGAN]).first()
    hisob = j and _hisob(j.user_id)
    if not hisob:
        return
    if j.holati == H.BAHOLANGAN:
        natija = f"Baho: <b>{j.baho}</b>"
        if j.ball is not None:
            natija += f" · Ball: {j.ball}" + (f"/{j.mashq.ball}" if j.mashq.ball else '')
        sarlavha = "✅ <b>Topshiriq baholandi</b>"
    else:
        natija, sarlavha = "Qayta ishlab, yana yuboring.", "↩️ <b>Topshiriq qayta ishlashga qaytarildi</b>"
    matn = f"{sarlavha}\n«{e(qisqa(j.mashq.sarlavha, 120))}»\n{natija}"
    if j.izoh:
        matn += f"\nIzoh: {e(qisqa(j.izoh, 300))}"
    matn += havola(reverse('talaba:topshiriq', args=[j.mashq_id]), "Topshiriqni ochish")
    _yubor([(j.user_id, hisob.chat_id, matn)], T.BAHO)


def test_natijasi(urinish_id):
    from talaba.models import TestUrinish

    u = TestUrinish.objects.select_related('mavzu').filter(pk=urinish_id).first()
    hisob = u and _hisob(u.user_id)
    if not hisob:
        return
    matn = (f"📝 <b>Test natijasi</b>\n{u.mavzu.tartib}-mavzu. {e(u.mavzu.nomi)}\n"
            f"To'g'ri javoblar: {u.togri}/{u.jami} ({u.foiz}%) · Baho: <b>{u.baho}</b>"
            + havola(reverse('talaba:test_natija', args=[u.pk]), "Natijani ko'rish"))
    _yubor([(u.user_id, hisob.chat_id, matn)], T.TEST)


# --- O'qituvchiga: talaba topshiriq yubordi --------------------------------------
def oqituvchilar_uchun(talaba_profil):
    """Talabaning guruh rahbari, guruh va yo'nalishga biriktirilgan faol o'qituvchilar."""
    guruh = talaba_profil.oquv_guruhi
    yonalish = talaba_profil.joriy_yonalish
    idlar = set()
    if guruh:
        if guruh.rahbar_id:
            idlar.add(guruh.rahbar_id)
        idlar |= set(guruh.oqituvchilar.values_list('pk', flat=True))
    if yonalish:
        idlar |= set(yonalish.oqituvchilar.values_list('pk', flat=True))
    return (TelegramHisob.objects
            .filter(user_id__in=idlar, bildirishnoma_yoqilgan=True, user__is_active=True,
                    user__profil__rol=Profil.Rol.OQITUVCHI, user__profil__tasdiqlangan=True)
            .select_related('user'))


def topshiriq_yuborildi(javob_id):
    from talaba.models import TopshiriqJavobi

    j = (TopshiriqJavobi.objects.select_related('mashq__mavzu', 'user__profil__oquv_guruhi__yonalish')
         .filter(pk=javob_id, holati=TopshiriqJavobi.Holat.YUBORILGAN).first())
    if not j or not getattr(j.user, 'profil', None):
        return
    matn = (f"📥 <b>Yangi topshiriq</b>\nTalaba: {e(j.user.profil.toliq_ism)}\n"
            f"«{e(qisqa(j.mashq.sarlavha, 120))}» ({j.mashq.mavzu.tartib}-mavzu)"
            + havola(reverse('panel:javob', args=[j.pk]), "Tekshirish"))
    _yubor([(h.user_id, h.chat_id, matn) for h in oqituvchilar_uchun(j.user.profil)], T.TOPSHIRIQ)


# --- E'lon (super admin) -------------------------------------------------------
def elon_oluvchilari(auditoriya):
    hisoblar = TelegramHisob.objects.filter(bildirishnoma_yoqilgan=True, user__is_active=True)
    if auditoriya == 'talaba':
        hisoblar = hisoblar.filter(user__profil__rol=Profil.Rol.TALABA)
    elif auditoriya == 'oqituvchi':
        hisoblar = hisoblar.filter(user__profil__rol=Profil.Rol.OQITUVCHI)
    return hisoblar


def elon_yubor(matn, auditoriya):
    """E'lonni oluvchilarga yuboradi, qabul qiluvchilar sonini qaytaradi."""
    juftlar = list(elon_oluvchilari(auditoriya).values_list('user_id', 'chat_id'))
    return chatlarga_yubor(juftlar, f"📢 <b>E'lon</b>\n{e(matn)}", T.ELON)
