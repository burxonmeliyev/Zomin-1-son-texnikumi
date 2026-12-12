"""
Talabaning «Testlar» va «Topshiriqlar» sahifalari: faqat o'qituvchi joylaganlar, fan bo'yicha guruhlangan.

Ikki manba bor:
  * modulli fanda — AmaliyMashq (test savollari va javob yuboriladigan topshiriqlar);
  * resurslar markazi / «Topshiriq yuklash» — FanResursi (fayl yoki havola), barcha fanlarda.
"""

from django.urls import reverse
from django.utils.translation import gettext as _

from core.models import FanResursi, KasbFani
from core.resurs_xizmat import MAVZU_PREFIKSI, fan_malumoti_ol
from courses.models import Modul
from panel.baholash_views import TOPSHIRIQ_PREFIKSI


def _joyi(fm, kalit):
    """Resurs qaysi mavzu / indikatorga tegishli. O'chirib yuborilgan kalit uchun None."""
    if kalit.startswith(MAVZU_PREFIKSI):
        m = next((m for m in fm.mavzular if f'{MAVZU_PREFIKSI}{m.kalit}' == kalit), None)
        return m and f"{_('%(n)s-mavzu') % {'n': m.tartib}}: {m.nomi}"
    for n in fm.natijalar:
        for i in n.indikatorlar:
            if i.kalit == kalit:
                return f'{i.kodi}: {i.matni}'
        if kalit == f'natija-{n.raqami}':
            return f"{_('%(n)s-natija') % {'n': n.raqami}}: {n.matni}"
    return None


def _qator(fan, fm, r, nomi):
    mavzu = _joyi(fm, r.indikator)
    if mavzu is None:
        return None
    url = reverse('core:resurs_indikator', args=[fan.pk, r.indikator])
    return {'nomi': nomi, 'mavzu': mavzu, 'url': f'{url}?bolim={r.bolim}'}


def test_resurslari(fan, fm):
    qs = FanResursi.objects.filter(fan=fan, bolim='test')
    return [q for q in (_qator(fan, fm, r, r.sarlavha) for r in qs) if q]


def topshiriq_resurslari(fan, fm):
    """Bitta mavzuga fayl va havola alohida yozuv — ro'yxatda bitta qator bo'ladi."""
    qs = FanResursi.objects.filter(fan=fan, bolim='baholash', sarlavha__startswith=TOPSHIRIQ_PREFIKSI)
    yagona = {r.indikator: r for r in qs}
    return [q for q in (_qator(fan, fm, r, r.sarlavha.removeprefix(TOPSHIRIQ_PREFIKSI))
                        for r in yagona.values()) if q]


def _fanlar(profil):
    yonalish = profil.joriy_yonalish
    return list(KasbFani.objects.filter(yonalish=yonalish, faol=True).order_by('tartib', 'pk')) if yonalish else []


def modulli_fan_nomi(profil):
    """Baholar va test natijalari shu fanga tegishli (javob faqat modulli fanda yuboriladi)."""
    fan = next((f for f in _fanlar(profil) if f.modul_ulangan), None)
    if fan:
        return fan.nom
    modul = Modul.joriy()
    return modul.modul_nomi if modul else ''


def guruhlar(profil, mashqlar, resurs_olish):
    """
    [{'nom': fan nomi, 'mashqlar': [...], 'resurslar': [...]}] — bo'sh fanlar chiqmaydi.
    `mashqlar` — modulli fanning obyektlari (mavzular yoki topshiriqlar), `resurs_olish(fan, fm)` — qatorlar.
    """
    fanlar = _fanlar(profil)
    modulli = next((f for f in fanlar if f.modul_ulangan), None)
    natija = []
    if mashqlar and modulli is None:          # modulli fan yo'nalishga biriktirilmagan bo'lsa ham yo'qolmasin
        natija.append({'nom': modulli_fan_nomi(profil), 'mashqlar': mashqlar, 'resurslar': []})
    for fan in fanlar:
        oziniki = mashqlar if fan == modulli else []
        bor = FanResursi.objects.filter(fan=fan).exists()
        resurslar = resurs_olish(fan, fan_malumoti_ol(fan)) if bor else []
        if oziniki or resurslar:
            natija.append({'nom': fan.nom, 'mashqlar': oziniki, 'resurslar': resurslar})
    return natija
