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


@register.simple_tag
def panel_fan():
    """Panel qaysi fanni boshqaradi: to'liq modul ulangan fan (Kompyuter tizimlari). Yo'q bo'lsa — None."""
    from core.models import KasbFani
    return KasbFani.objects.filter(modul_ulangan=True).first()
