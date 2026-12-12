from django import template
from django.db.models import Count, Prefetch

from courses.models import BaholashIndikatori, Mavzu, OqitishNatijasi

register = template.Library()


@register.inclusion_tag('panel/_dastur_daraxti.html', takes_context=True)
def dastur_daraxti(context):
    """Chap menyudagi dastur daraxti: natija → indikator → mavzular (har sahifada 3 ta so'rov)."""
    request = context.get('request')
    yol = request.path if request else ''
    natijalar = list(
        OqitishNatijasi.objects.only('pk', 'raqami', 'matni').prefetch_related(
            Prefetch(
                'indikatorlar',
                queryset=BaholashIndikatori.objects.only('pk', 'kodi', 'matni', 'natija').annotate(
                    mavzu_soni=Count('mavzular')).prefetch_related(
                    Prefetch('mavzular', queryset=Mavzu.objects.only('pk', 'tartib', 'nomi', 'mashgulot_turi', 'indikator')
                             .order_by('tartib')),
                ),
            )
        )
    )
    # Joriy sahifaga mos bandni topib, uning natijasini ochiq qilamiz
    obj = context.get('obj')
    mavzu = context.get('mavzu')
    for n in natijalar:
        n.faol = yol.startswith(f'/oqituvchi/natija/{n.pk}/')
        n.ochiq = n.faol
        for i in n.indikatorlar.all():
            i.faol = yol.startswith(f'/oqituvchi/indikator/{i.pk}/')
            i.ochiq = i.faol
            for m in i.mavzular.all():
                m.faol = (isinstance(obj, Mavzu) and obj.pk == m.pk) or (isinstance(mavzu, Mavzu) and mavzu.pk == m.pk)
                if m.faol:
                    i.ochiq = True
            if i.ochiq:
                n.ochiq = True
    return {'natijalar': natijalar, 'yol': yol}


# Modul dasturini tahrirlaydigan sahifalar — ular har doim to'liq modulli fanga tegishli
MODUL_SAHIFALARI = ('dastur', 'pasport', 'mavzu', 'natija', 'indikator', 'import', 'royxat', 'resurs_jadval',
                    'resurs_bolim')


@register.simple_tag(takes_context=True)
def panel_fan(context):
    """Sahifa tepasida yoziladigan fan: o'qituvchi turgan fan; modul sahifalarida — modulli fan."""
    from core.models import KasbFani

    from ..yonalish import joriy_fan
    request = context['request']
    if request.resolver_match.url_name.startswith(MODUL_SAHIFALARI):
        return KasbFani.objects.filter(modul_ulangan=True).first()
    return joriy_fan(request)
