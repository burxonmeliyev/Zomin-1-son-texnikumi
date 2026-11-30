"""Super admin paneli menyusi: bo'limlar, sonlar va faol band — bitta joyda."""

from django import template
from django.contrib.auth import get_user_model
from django.urls import reverse

from accounts.models import Profil

from ..kontent import BOLIMLAR

register = template.Library()


@register.simple_tag(takes_context=True)
def sa_menyu(context):
    request = context['request']
    m = request.resolver_match
    nom, kalit = (m.url_name if m else ''), (m.kwargs.get('kalit') if m else None)
    User = get_user_model()
    kutayotgan = Profil.objects.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=False).count()

    def band(nomi, ikonka, url, faol=False, soni=None, ogoh=False, tashqi=False):
        return {'nomi': nomi, 'ikonka': ikonka, 'url': url, 'faol': faol,
                'soni': soni, 'ogoh': ogoh, 'tashqi': tashqi}

    foyd_sahifalari = {'foydalanuvchilar', 'foydalanuvchi', 'foydalanuvchi_parol', 'foydalanuvchi_ochirish'}
    return [
        ("Asosiy", [
            band("Boshqaruv paneli", 'bi-grid-1x2', reverse('superadmin:bosh'), nom == 'bosh'),
            band("Amallar jurnali", 'bi-clock-history', reverse('superadmin:jurnal'), nom == 'jurnal'),
        ]),
        ("Foydalanuvchilar", [
            band("Barcha foydalanuvchilar", 'bi-people', reverse('superadmin:foydalanuvchilar'),
                 nom in foyd_sahifalari and request.GET.get('holat') != 'kutilmoqda', User.objects.count()),
            band("Tasdiq kutayotganlar", 'bi-hourglass-split',
                 reverse('superadmin:foydalanuvchilar') + '?holat=kutilmoqda',
                 nom == 'foydalanuvchilar' and request.GET.get('holat') == 'kutilmoqda',
                 kutayotgan or None, ogoh=bool(kutayotgan)),
            band("Yangi foydalanuvchi", 'bi-person-plus', reverse('superadmin:foydalanuvchi_yangi'),
                 nom == 'foydalanuvchi_yangi'),
        ]),
        ("O'quv dasturi", [
            band("Modul pasporti", 'bi-file-earmark-text', reverse('superadmin:modul'), nom == 'modul'),
            *[band(b.nomi, b.ikonka, reverse('superadmin:kontent', args=[b.kalit]), kalit == b.kalit, b.soni())
              for b in BOLIMLAR],
            band("Excel'dan import", 'bi-file-earmark-spreadsheet', reverse('panel:import')),
        ]),
        ("Sayt", [
            band("Sayt sozlamalari", 'bi-sliders', reverse('superadmin:sozlamalar'), nom == 'sozlamalar'),
            band("Zaxira nusxa", 'bi-hdd-stack', reverse('superadmin:zaxira'), nom == 'zaxira'),
            band("Saytni ochish", 'bi-box-arrow-up-right', reverse('core:home'), tashqi=True),
        ]),
    ]
