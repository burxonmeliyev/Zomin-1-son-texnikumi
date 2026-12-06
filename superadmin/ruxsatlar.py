"""
Admin (cheklangan administrator) ruxsatlari.

    Super admin  — is_superuser, barcha huquqlar, adminlarni tayinlaydi.
    Admin        — AdminRuxsati yozuvi bor oddiy foydalanuvchi; super admin paneliga
                   faqat belgilangan ruxsatlar doirasida kira oladi. Adminlar va
                   super adminlarni boshqara olmaydi.
"""

# (guruh, ikonka, [(kod, nomi, izoh), ...])
RUXSAT_GURUHLARI = [
    ("Foydalanuvchilar", 'bi-people', [
        ('foyd_korish', "Foydalanuvchilar ro'yxatini ko'rish", "Talaba va o'qituvchilar ro'yxati, qidiruv, filtrlar"),
        ('foyd_qoshish', "Talaba / o'qituvchi qo'shish va tahrirlash", "Yangi hisob ochish, ma'lumotlarni o'zgartirish"),
        ('foyd_tasdiqlash', "O'qituvchilarni tasdiqlash", "O'qituvchi paneliga kirishga ruxsat berish yoki bekor qilish"),
        ('foyd_bloklash', "Bloklash / faollashtirish", "Hisobni vaqtincha to'xtatish va qayta yoqish"),
        ('foyd_ochirish', "Foydalanuvchini o'chirish", "Hisobni butunlay o'chirish"),
        ('foyd_parol', "Parolni tiklash", "Foydalanuvchiga yangi parol berish"),
        ('foyd_eksport', "Excel (CSV) ga eksport", "Foydalanuvchilar ro'yxatini yuklab olish"),
    ]),
    ("O'quv dasturi", 'bi-journal-bookmark', [
        ('modul', "Modul pasportini tahrirlash", "Soatlar, prerekvizit, tuzuvchilar"),
        ('kontent', "O'quv kontentini qo'shish va tahrirlash", "Natijalar, indikatorlar, mavzular, materiallar, glossariy, testlar"),
        ('kontent_ochirish', "O'quv kontentini o'chirish", "Mavzu, material va boshqa yozuvlarni o'chirish"),
    ]),
    ("O'quv jarayoni", 'bi-diagram-3', [
        ('oquv_jarayoni', "Yo'nalish, fan va guruhlarni boshqarish",
         "Yo'nalish qo'shish, fan va o'qituvchilarni biriktirish, guruh shakllantirish"),
    ]),
    ("Sayt", 'bi-sliders', [
        ('blog', "Blog postlarini boshqarish", "Yangilik va maqolalarni qo'shish, tahrirlash va o'chirish"),
        ('kasb_fanlari', "Kasb fanlari (bosh sahifa)", "Fan qo'shish, tahrirlash, o'chirish: nom, soat, tavsif, mavzular"),
        ('oqituvchilar', "Bosh sahifa o'qituvchilari", "Slayd-shoudagi o'qituvchilar: rasm, lavozim, tartib"),
        ('sozlamalar', "Sayt sozlamalari", "Muassasa, muallif, ro'yxatdan o'tish va boshqa sozlamalar"),
        ('zaxira', "Zaxira nusxa yuklab olish", "Butun bazani yuklab olish (barcha ma'lumotlar!)"),
        ('jurnal', "Amallar jurnalini ko'rish", "Kim, qachon, nima qilgani"),
    ]),
]

RUXSATLAR = {kod: nomi for _, _, royxat in RUXSAT_GURUHLARI for kod, nomi, _ in royxat}
BARCHA = frozenset(RUXSATLAR)

# Biror ruxsat boshqasisiz ma'nosiz: (ruxsat -> zarur ruxsat)
BOGLIQLIK = {
    'foyd_qoshish': 'foyd_korish', 'foyd_tasdiqlash': 'foyd_korish', 'foyd_bloklash': 'foyd_korish',
    'foyd_ochirish': 'foyd_korish', 'foyd_parol': 'foyd_korish', 'foyd_eksport': 'foyd_korish',
    'kontent_ochirish': 'kontent',
}


def toldirish(kodlar):
    """Noma'lum kodlarni olib tashlaydi va bog'liq ruxsatlarni qo'shadi (tartib saqlanadi)."""
    tanlangan = {k for k in kodlar if k in BARCHA}
    tanlangan |= {BOGLIQLIK[k] for k in tanlangan if k in BOGLIQLIK}
    return [k for k in RUXSATLAR if k in tanlangan]


def admin_yozuvi(user):
    """Faol admin yozuvi yoki None."""
    if not user.is_authenticated or user.is_superuser:
        return None
    try:
        return user.admin_ruxsati
    except Exception:  # noqa: BLE001 — RelatedObjectDoesNotExist
        return None


def adminmi(user):
    return admin_yozuvi(user) is not None


def foydalanuvchi_ruxsatlari(user):
    """Foydalanuvchining super admin panelidagi ruxsatlari (frozenset)."""
    if not user.is_authenticated or not user.is_active:
        return frozenset()
    if user.is_superuser:
        return BARCHA
    a = admin_yozuvi(user)
    return frozenset(a.ruxsatlar) & BARCHA if a else frozenset()


def panelga_kira_oladi(user):
    return user.is_authenticated and (user.is_superuser or adminmi(user))


def boshqara_oladi(joriy, nishon):
    """`joriy` foydalanuvchi `nishon` hisobini boshqara oladimi (admin — faqat oddiy foydalanuvchilarni)."""
    if joriy.is_superuser:
        return True
    return not nishon.is_superuser and not adminmi(nishon)
