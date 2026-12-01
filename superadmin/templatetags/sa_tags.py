"""Super admin paneli menyusi: bo'limlar, sonlar va faol band — bitta joyda (ruxsatlarga qarab)."""

from django import template
from django.contrib.auth import get_user_model
from django.urls import reverse

from accounts.models import Profil

from ..kontent import BOLIMLAR
from ..ruxsatlar import foydalanuvchi_ruxsatlari

register = template.Library()


@register.simple_tag(takes_context=True)
def sa_menyu(context):
    request = context['request']
    m = request.resolver_match
    nom, kalit = (m.url_name if m else ''), (m.kwargs.get('kalit') if m else None)
    User = get_user_model()
    ruxsat = foydalanuvchi_ruxsatlari(request.user)
    superadmin = request.user.is_superuser
    rol_param = request.GET.get('rol')

    def band(nomi, ikonka, url, faol=False, soni=None, ogoh=False, tashqi=False):
        return {'nomi': nomi, 'ikonka': ikonka, 'url': url, 'faol': faol,
                'soni': soni, 'ogoh': ogoh, 'tashqi': tashqi}

    foyd_url = reverse('superadmin:foydalanuvchilar')
    foyd_sahifalari = {'foydalanuvchilar', 'foydalanuvchi', 'foydalanuvchi_parol', 'foydalanuvchi_ochirish'}

    asosiy = [band("Boshqaruv paneli", 'bi-grid-1x2', reverse('superadmin:bosh'), nom == 'bosh')]
    if 'jurnal' in ruxsat:
        asosiy.append(band("Amallar jurnali", 'bi-clock-history', reverse('superadmin:jurnal'), nom == 'jurnal'))

    foyd = []
    if 'foyd_korish' in ruxsat:
        kutayotgan = Profil.objects.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=False, user__is_superuser=False,
                                           user__admin_ruxsati__isnull=True).count()
        foyd += [
            band("Barcha foydalanuvchilar", 'bi-people', foyd_url,
                 nom in foyd_sahifalari and request.GET.get('holat') != 'kutilmoqda'
                 and rol_param not in ('admin', 'superadmin'), User.objects.count()),
            band("Tasdiq kutayotganlar", 'bi-hourglass-split', foyd_url + '?holat=kutilmoqda',
                 nom == 'foydalanuvchilar' and request.GET.get('holat') == 'kutilmoqda',
                 kutayotgan or None, ogoh=bool(kutayotgan)),
        ]
    if superadmin:
        foyd.append(band("Adminlar va ruxsatlar", 'bi-shield-lock', foyd_url + '?rol=admin',
                         nom == 'foydalanuvchilar' and rol_param in ('admin', 'superadmin'),
                         User.objects.filter(is_superuser=False, admin_ruxsati__isnull=False).count()))
    if 'foyd_qoshish' in ruxsat:
        foyd.append(band("Yangi foydalanuvchi", 'bi-person-plus', reverse('superadmin:foydalanuvchi_yangi'),
                         nom == 'foydalanuvchi_yangi'))

    dastur = []
    if 'modul' in ruxsat:
        dastur.append(band("Modul pasporti", 'bi-file-earmark-text', reverse('superadmin:modul'), nom == 'modul'))
    def kontent_bandlari(guruh):
        return [band(b.nomi, b.ikonka, reverse('superadmin:kontent', args=[b.kalit]), kalit == b.kalit, b.soni())
                for b in BOLIMLAR if b.guruh == guruh and {b.ruxsat, b.ochirish_ruxsati} & ruxsat]

    dastur += kontent_bandlari("O'quv dasturi")
    if superadmin:
        dastur.append(band("Excel'dan import", 'bi-file-earmark-spreadsheet', reverse('panel:import')))

    oquv = kontent_bandlari("O'quv jarayoni")   # Yo'nalishlar, fanlar, guruhlar

    sayt = kontent_bandlari("Sayt")          # Blog
    if 'sozlamalar' in ruxsat:
        sayt.append(band("Sayt sozlamalari", 'bi-sliders', reverse('superadmin:sozlamalar'), nom == 'sozlamalar'))
    if 'zaxira' in ruxsat:
        sayt.append(band("Zaxira nusxa", 'bi-hdd-stack', reverse('superadmin:zaxira'), nom == 'zaxira'))
    sayt.append(band("Saytni ochish", 'bi-box-arrow-up-right', reverse('core:home'), tashqi=True))

    return [(g, bandlar) for g, bandlar in (
        ("Asosiy", asosiy), ("Foydalanuvchilar", foyd), ("O'quv jarayoni", oquv), ("O'quv dasturi", dastur), ("Sayt", sayt),
    ) if bandlar]
