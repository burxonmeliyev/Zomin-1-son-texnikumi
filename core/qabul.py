"""
Qabul yo'nalishlari (bosh sahifadagi kartochkalar). Sonlar — o'rinlar soni.
Yangilash uchun shu ro'yxatni tahrirlang; jami sonlar avtomatik hisoblanadi.
"""

from django.utils.translation import gettext_lazy as _

from courses.utils import uz_slugify

KUNDUZGI, DUAL = _("Kunduzgi"), _("Dual")
GRANT, KONTRAKT = _("Davlat granti"), _("To'lov-kontrakt")


# Kartochka suratlari (manbalari: core/rasm_manbalari.py)
RASMLAR = {'bi-house-gear': 'smart', 'bi-lightning-charge': 'elektr', 'bi-box-seam': 'plast', 'bi-car-front': 'avto', 'bi-scissors': 'tikuv', 'bi-bullseye': 'yigiruv', 'bi-tools': 'metall', 'bi-pc-display': 'it', 'bi-cpu': 'elektron', 'bi-plug': 'elmex', 'bi-diagram-3': 'avtomat', 'bi-gear-wide-connected': 'mexanik', 'bi-wrench-adjustable': 'xizmat'}


def _yonalish(nomi, ikonka, *bolinish, dastur=False):
    """bolinish: (yorliq, soni) juftliklari. dastur=True — saytdagi o'quv dasturi (Modul) shu yo'nalishniki."""
    return {'nomi': nomi, 'slug': uz_slugify(nomi, 80), 'ikonka': ikonka, 'rasm': f'img/foto/{RASMLAR[ikonka]}.jpg', 'bolinish': bolinish,
            'jami': sum(n for _y, n in bolinish), 'dastur': dastur}


def _guruh(sarlavha, yonalishlar):
    return {'sarlavha': sarlavha, 'yonalishlar': yonalishlar, 'jami': sum(y['jami'] for y in yonalishlar)}


QABUL = [
    _guruh(_("Kasb yo'nalishlari"), [
        _yonalish("Raqamli smart maishiy texnika jihozlariga servis", 'bi-house-gear', (DUAL, 30)),
        _yonalish("Elektromontyor", 'bi-lightning-charge', (KUNDUZGI, 30)),
        _yonalish("Plastmassa buyumlari ishlab chiqarish mashinist-operatori", 'bi-box-seam', (KUNDUZGI, 30)),
        _yonalish("Avtomobillar servisi", 'bi-car-front', (KUNDUZGI, 30), (DUAL, 30)),
        _yonalish("Moda va tikuv ishlab chiqarish texnologiyasi", 'bi-scissors', (KUNDUZGI, 30)),
        _yonalish("Yigiruv ishlab chiqarish", 'bi-bullseye', (DUAL, 30)),
        _yonalish("Metallga qayta ishlov berish", 'bi-tools', (KUNDUZGI, 30)),
        _yonalish("Kompyuter tarmoqlari va IT-servis", 'bi-pc-display', (KUNDUZGI, 30), dastur=True),
    ]),
    _guruh(_("11-sinf bazasida — kunduzgi"), [
        _yonalish("Sanoat elektronikasi va tarmoq tizimlari (tarmoqlar bo'yicha)", 'bi-cpu',
                  (GRANT, 30), (KONTRAKT, 30)),
        _yonalish("Elektr va elektromexanik uskunalarni texnik ekspluatatsiya qilish va xizmat ko'rsatish "
                  "(tarmoqlar bo'yicha)", 'bi-plug', (GRANT, 30), (KONTRAKT, 30)),
        _yonalish("Texnologik jarayonlarni avtomatlashtirish va boshqarish (tarmoqlar bo'yicha)", 'bi-diagram-3',
                  (GRANT, 30), (KONTRAKT, 30)),
        _yonalish("Sanoat mexanigi (tarmoqlar bo'yicha)", 'bi-gear-wide-connected', (GRANT, 30), (KONTRAKT, 30)),
    ]),
    _guruh(_("11-sinf bazasida — dual ta'lim"), [
        _yonalish("Elektr uskunalar va jihozlarga texnik xizmat ko'rsatish", 'bi-wrench-adjustable', (KONTRAKT, 30)),
    ]),
]


YONALISH_BY_SLUG = {y['slug']: y for g in QABUL for y in g['yonalishlar']}
