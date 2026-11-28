"""
Talaba uchun o'quv sahifalari:
  /dastur/                     — 5 ta o'qitish natijasi (kartochkalar)
  /dastur/natija/<raqam>/      — natija: indikatorlar, nazariy / amaliy / mustaqil mavzular, kriteriyalar
  /mavzu/<slug>/               — mavzu sahifasi
"""

from django.db.models import Count, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404, render

from .models import BaholashIndikatori, BaholashKriteriyasi, Mavzu, OqitishNatijasi

T = Mavzu.MashgulotTuri

# Natija sahifasida guruhlash tartibi: (tur, sarlavha, ikonka)
TUR_GURUHLARI = [
    (T.NAZARIY, "Nazariy mashg'ulotlar", 'bi-book'),
    (T.AMALIY, "Amaliy mashg'ulotlar", 'bi-tools'),
    (T.LABORATORIYA, "Laboratoriya mashg'ulotlari", 'bi-cpu'),
    (T.ISHLAB_CHIQARISH, "Ishlab chiqarish amaliyoti", 'bi-building-gear'),
    (T.MUSTAQIL, "Mustaqil ta'lim", 'bi-person-workspace'),
]


def dastur(request):
    natijalar = (
        OqitishNatijasi.objects
        .annotate(
            ind_soni=Count('indikatorlar', distinct=True),
            mavzu_soni=Count('indikatorlar__mavzular', distinct=True),
            tayyor_soni=Count('indikatorlar__mavzular', distinct=True,
                              filter=Q(indikatorlar__mavzular__holati=Mavzu.Holat.TAYYOR)),
        )
        .prefetch_related(Prefetch('indikatorlar', queryset=BaholashIndikatori.objects.only('kodi', 'natija')))
    )
    # Soatlarni turlar bo'yicha alohida hisoblaymiz (bir so'rovda JOIN ko'payib ketmasligi uchun)
    soatlar = {}
    for qator in (Mavzu.objects.filter(indikator__isnull=False)
                  .values('indikator__natija_id', 'mashgulot_turi').annotate(s=Sum('soat'))):
        soatlar.setdefault(qator['indikator__natija_id'], {})[qator['mashgulot_turi']] = qator['s']
    for n in natijalar:
        s = soatlar.get(n.pk, {})
        n.nazariy_soat = s.get(T.NAZARIY, 0)
        n.amaliy_soat = s.get(T.AMALIY, 0) + s.get(T.LABORATORIYA, 0) + s.get(T.ISHLAB_CHIQARISH, 0)
        n.mustaqil_soat = s.get(T.MUSTAQIL, 0)
        n.jami_soat = n.nazariy_soat + n.amaliy_soat + n.mustaqil_soat
    return render(request, 'courses/dastur.html', {'natijalar': natijalar})


def natija(request, raqami):
    natija = get_object_or_404(OqitishNatijasi, raqami=raqami)
    indikatorlar = natija.indikatorlar.prefetch_related(
        Prefetch('mavzular', queryset=Mavzu.objects.order_by('tartib').prefetch_related('materiallar')),
        Prefetch('kriteriyalar', queryset=BaholashKriteriyasi.objects.order_by('-baho')),
    )
    bloklar = []
    jami = {'nazariy': 0, 'amaliy': 0, 'mustaqil': 0, 'mavzu': 0}
    for ind in indikatorlar:
        mavzular = list(ind.mavzular.all())
        guruhlar = []
        for turi, sarlavha, ikonka in TUR_GURUHLARI:
            royxat = [m for m in mavzular if m.mashgulot_turi == turi]
            if royxat:
                guruhlar.append({
                    'turi': turi, 'sarlavha': sarlavha, 'ikonka': ikonka,
                    'mavzular': royxat, 'soat': sum(m.soat for m in royxat),
                })
                if turi == T.NAZARIY:
                    jami['nazariy'] += sum(m.soat for m in royxat)
                elif turi == T.MUSTAQIL:
                    jami['mustaqil'] += sum(m.soat for m in royxat)
                else:
                    jami['amaliy'] += sum(m.soat for m in royxat)
        jami['mavzu'] += len(mavzular)
        bloklar.append({
            'indikator': ind, 'guruhlar': guruhlar,
            'kriteriyalar': list(ind.kriteriyalar.all()),
            'soat': sum(m.soat for m in mavzular), 'mavzu_soni': len(mavzular),
        })
    jami['soat'] = jami['nazariy'] + jami['amaliy'] + jami['mustaqil']

    barcha = list(OqitishNatijasi.objects.values_list('raqami', flat=True))
    i = barcha.index(natija.raqami)
    context = {
        'natija': natija,
        'bloklar': bloklar,
        'jami': jami,
        'barcha_natijalar': OqitishNatijasi.objects.only('raqami', 'matni'),
        'oldingi': barcha[i - 1] if i > 0 else None,
        'keyingi': barcha[i + 1] if i + 1 < len(barcha) else None,
    }
    return render(request, 'courses/natija.html', context)


def mavzu(request, slug):
    mavzu = get_object_or_404(
        Mavzu.objects.select_related('indikator__natija').prefetch_related('materiallar'), slug=slug,
    )
    oldingi = Mavzu.objects.filter(tartib__lt=mavzu.tartib).order_by('-tartib').only('slug', 'nomi', 'tartib').first()
    keyingi = Mavzu.objects.filter(tartib__gt=mavzu.tartib).order_by('tartib').only('slug', 'nomi', 'tartib').first()
    return render(request, 'courses/mavzu.html', {
        'mavzu': mavzu, 'oldingi': oldingi, 'keyingi': keyingi,
        'materiallar': mavzu.materiallar.all(),
    })
