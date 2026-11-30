"""
Talaba paneli:

  /kabinet/                          — bosh sahifa (accounts.kabinet orqali)
  /talaba/mavzular/                  — barcha mavzular: holati, test va topshiriqlar
  /talaba/mavzu/<pk>/organildi/      — «O'rgandim» belgisini qo'yish / olib tashlash (POST)
  /talaba/testlar/                   — testlar ro'yxati va eng yaxshi natijalar
  /talaba/test/<slug>/               — mavzu testini topshirish
  /talaba/test/natija/<pk>/          — urinish natijasi (to'g'ri / noto'g'ri javoblar)
  /talaba/topshiriqlar/              — amaliy va mustaqil topshiriqlar
  /talaba/topshiriq/<pk>/            — topshiriq va javob yuborish
  /talaba/javob/<pk>/fayl/           — javob faylini yuklab olish (egasi yoki o'qituvchi)
  /talaba/baholarim/                 — baholar va test natijalari jurnali
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import profil_olish
from courses.models import AmaliyMashq, Mavzu, OqitishNatijasi

from . import servis
from .decorators import talaba_kerak
from .forms import JavobForm
from .models import MavzuHolati, TestUrinish, TopshiriqJavobi, foizdan_baho
from django.utils.translation import gettext_lazy as _

M = AmaliyMashq.Turi
H = TopshiriqJavobi.Holat


def _keyingi(request, standart):
    url = request.POST.get('keyingi') or request.GET.get('keyingi') or ''
    from core.xavfsizlik import xavfsiz_yol
    return xavfsiz_yol(request, url, standart)      # /\evil.com kabi aylanma yo'llar ham to'siladi


# ==========================================================================
# Bosh sahifa (accounts.kabinet talaba uchun shu kontekstni ishlatadi)
# ==========================================================================
def bosh_konteksti(user):
    hisobot = servis.talaba_hisoboti(user)
    mavzu, holat = servis.davom_ettirish(user)
    javoblar = servis.javoblar_xaritasi(user)
    navbatdagi = [
        x for x in servis.topshiriqlar_qs().select_related('mavzu').order_by('mavzu__tartib', 'tartib', 'id')
        if x.pk not in javoblar or javoblar[x.pk].holati == H.QAYTARILGAN
    ][:5]
    for x in navbatdagi:
        x.javob = javoblar.get(x.pk)
    return {
        'hisobot': hisobot,
        'davom_mavzu': mavzu,
        'davom_holat': holat,
        'davom_holati': MavzuHolati.objects.filter(user=user, mavzu=mavzu).first() if mavzu else None,
        'natijalar_progress': servis.natijalar_boyicha(user),
        'navbatdagi_topshiriqlar': navbatdagi,
        'oxirgi_baholar': (TopshiriqJavobi.objects.filter(user=user, holati__in=[H.BAHOLANGAN, H.QAYTARILGAN])
                           .select_related('mashq__mavzu').order_by('-baholangan')[:4]),
        'oxirgi_testlar': TestUrinish.objects.filter(user=user).select_related('mavzu')[:4],
    }


# ==========================================================================
# Mavzular
# ==========================================================================
@talaba_kerak
def mavzular(request):
    user = request.user
    holatlar = servis.holatlar_xaritasi(user)
    testlar = servis.eng_yaxshi_testlar(user)
    savollar = servis.test_savollari_soni()
    javoblar = servis.javoblar_xaritasi(user)

    topshiriq_sonlari = {}
    for mashq_id, mavzu_id in servis.topshiriqlar_qs().values_list('pk', 'mavzu_id'):
        d = topshiriq_sonlari.setdefault(mavzu_id, {'jami': 0, 'yuborilgan': 0})
        d['jami'] += 1
        if mashq_id in javoblar:
            d['yuborilgan'] += 1

    f = {k: request.GET.get(k, '') for k in ('natija', 'turi', 'holat', 'q')}
    qs = Mavzu.objects.select_related('indikator__natija').annotate(mat_soni=Count('materiallar')).order_by('tartib')
    if f['natija'].isdigit():
        qs = qs.filter(indikator__natija__raqami=int(f['natija']))
    if f['turi'] in Mavzu.MashgulotTuri.values:
        qs = qs.filter(mashgulot_turi=f['turi'])
    if f['q']:
        qs = qs.filter(nomi__icontains=f['q'])

    royxat = []
    for m in qs:
        m.holat = servis.mavzu_holati_nomi(holatlar.get(m.pk))
        if f['holat'] and m.holat != f['holat']:
            continue
        m.holat_obj = holatlar.get(m.pk)
        m.test = testlar.get(m.pk)
        m.savol_soni = savollar.get(m.pk, 0)
        m.topshiriq = topshiriq_sonlari.get(m.pk)
        royxat.append(m)

    # Natija -> mavzular guruhlari (tartib saqlanadi)
    guruhlar, joriy = [], None
    for m in royxat:
        natija = m.indikator.natija if m.indikator else None
        kalit = natija.pk if natija else None
        if joriy is None or joriy['kalit'] != kalit:
            joriy = {'kalit': kalit, 'natija': natija, 'mavzular': []}
            guruhlar.append(joriy)
        joriy['mavzular'].append(m)
    for g in guruhlar:
        g['organilgan'] = sum(1 for m in g['mavzular'] if m.holat == 'organilgan')

    return render(request, 'talaba/mavzular.html', {
        'profil': request.profil, 'guruhlar': guruhlar, 'topildi': len(royxat), 'f': f,
        'natijalar': OqitishNatijasi.objects.only('raqami'),
        'turlar': Mavzu.MashgulotTuri.choices,
        'hisobot': servis.talaba_hisoboti(user),
    })


@talaba_kerak
@require_POST
def mavzu_organildi(request, pk):
    mavzu = get_object_or_404(Mavzu, pk=pk)
    h, _yangi = MavzuHolati.objects.get_or_create(user=request.user, mavzu=mavzu)
    if h.organilgan:
        h.organilgan = None
        messages.info(request, _("%(n)s-mavzu «o'rganilmoqda» holatiga qaytarildi.") % {'n': mavzu.tartib})
    else:
        h.organilgan = timezone.now()
        keyingi = Mavzu.objects.filter(tartib__gt=mavzu.tartib).order_by('tartib').first()
        matn = _("Barakalla! %(n)s-mavzu o'rganilgan deb belgilandi.") % {'n': mavzu.tartib}
        if keyingi:
            matn += ' ' + _("Keyingisi: %(n)s-mavzu «%(nomi)s».") % {'n': keyingi.tartib, 'nomi': keyingi.nomi}
        messages.success(request, matn)
    h.save(update_fields=['organilgan'])
    return redirect(_keyingi(request, mavzu.get_absolute_url()))


# ==========================================================================
# Testlar
# ==========================================================================
@talaba_kerak
def testlar(request):
    savollar = servis.test_savollari_soni()
    natijalar = servis.eng_yaxshi_testlar(request.user)
    mavzular = list(Mavzu.objects.filter(pk__in=savollar).select_related('indikator').order_by('tartib'))
    for m in mavzular:
        m.savol_soni = savollar[m.pk]
        m.natija = natijalar.get(m.pk)
        m.baho = foizdan_baho(m.natija['foiz']) if m.natija else None
    return render(request, 'talaba/testlar.html', {
        'profil': request.profil, 'mavzular': mavzular,
        'topshirilgan': sum(1 for m in mavzular if m.natija),
        'urinishlar': TestUrinish.objects.filter(user=request.user).select_related('mavzu')[:10],
    })


@talaba_kerak
def test(request, slug):
    mavzu = get_object_or_404(Mavzu, slug=slug)
    savollar = list(mavzu.mashqlar.filter(turi=M.TEST).order_by('tartib', 'id'))
    if not savollar:
        messages.info(request, _("Bu mavzu uchun test savollari hali kiritilmagan."))
        return redirect('talaba:testlar')

    xatolar = False
    tanlangan = {}
    if request.method == 'POST':
        for s in savollar:
            v = request.POST.get(f'savol-{s.pk}', '')
            if v.isdigit() and 1 <= int(v) <= len(s.variantlar_royxati):
                tanlangan[str(s.pk)] = int(v)
        if len(tanlangan) < len(savollar) and 'baribir' not in request.POST:
            xatolar = True
            messages.warning(
                request,
                _("%(n)s ta savolga javob berilmagan. Javob bering yoki «Shunday topshirish» tugmasini bosing.")
                % {'n': len(savollar) - len(tanlangan)},
            )
        else:
            togri = sum(1 for s in savollar if tanlangan.get(str(s.pk)) == s.togri_javob)
            urinish = TestUrinish.objects.create(
                user=request.user, mavzu=mavzu, togri=togri, jami=len(savollar),
                foiz=round(togri * 100 / len(savollar)), javoblar=tanlangan,
            )
            servis.bolimni_belgilash(request.user, mavzu, 'baholash')
            return redirect('talaba:test_natija', pk=urinish.pk)

    for s in savollar:
        s.tanlangan = tanlangan.get(str(s.pk))
    oldingi = TestUrinish.objects.filter(user=request.user, mavzu=mavzu)
    return render(request, 'talaba/test.html', {
        'profil': request.profil, 'mavzu': mavzu, 'savollar': savollar, 'xatolar': xatolar,
        'urinishlar_soni': oldingi.count(),
        'eng_yaxshi': max((u.foiz for u in oldingi), default=None),
    })


@talaba_kerak
def test_natija(request, pk):
    urinish = get_object_or_404(TestUrinish.objects.select_related('mavzu'), pk=pk, user=request.user)
    savollar = list(urinish.mavzu.mashqlar.filter(turi=M.TEST).order_by('tartib', 'id'))
    for s in savollar:
        s.tanlangan = urinish.javoblar.get(str(s.pk))
        s.togrimi = s.tanlangan == s.togri_javob
        s.qatorlar = [
            {'n': i, 'matn': v, 'togri': i == s.togri_javob, 'tanlangan': i == s.tanlangan}
            for i, v in enumerate(s.variantlar_royxati, 1)
        ]
    return render(request, 'talaba/test_natija.html', {
        'profil': request.profil, 'urinish': urinish, 'mavzu': urinish.mavzu, 'savollar': savollar,
        'eng_yaxshi': max(TestUrinish.objects.filter(user=request.user, mavzu=urinish.mavzu)
                          .values_list('foiz', flat=True), default=urinish.foiz),
    })


# ==========================================================================
# Topshiriqlar
# ==========================================================================
HOLAT_FILTRLARI = [
    ('bajarilmagan', _("Bajarilmagan")),
    (H.YUBORILGAN, _("Tekshirilmoqda")),
    (H.QAYTARILGAN, _("Qaytarilgan")),
    (H.BAHOLANGAN, _("Baholangan")),
]


@talaba_kerak
def topshiriqlar(request):
    javoblar = servis.javoblar_xaritasi(request.user)
    f = {k: request.GET.get(k, '') for k in ('holat', 'turi', 'q')}
    qs = servis.topshiriqlar_qs().select_related('mavzu').order_by('mavzu__tartib', 'turi', 'tartib', 'id')
    if f['turi'] in servis.TOPSHIRIQ_TURLARI:
        qs = qs.filter(turi=f['turi'])
    if f['q']:
        qs = qs.filter(Q(sarlavha__icontains=f['q']) | Q(mavzu__nomi__icontains=f['q']))
    royxat = []
    sonlar = {k: 0 for k, _ in HOLAT_FILTRLARI}
    for x in qs:
        x.javob = javoblar.get(x.pk)
        x.holat = x.javob.holati if x.javob else 'bajarilmagan'
        sonlar[x.holat] += 1
        if not f['holat'] or f['holat'] == x.holat:
            royxat.append(x)
    return render(request, 'talaba/topshiriqlar.html', {
        'profil': request.profil, 'topshiriqlar': royxat, 'f': f,
        'holatlar': [(k, nom, sonlar[k]) for k, nom in HOLAT_FILTRLARI],
        'turlar': [(t, M(t).label) for t in servis.TOPSHIRIQ_TURLARI],
        'jami': sum(sonlar.values()),
    })


@talaba_kerak
def topshiriq(request, pk):
    mashq = get_object_or_404(
        AmaliyMashq.objects.select_related('mavzu__indikator'), pk=pk, turi__in=servis.TOPSHIRIQ_TURLARI,
    )
    javob = TopshiriqJavobi.objects.filter(user=request.user, mashq=mashq).first()
    mumkin = javob is None or javob.tahrirlash_mumkin

    form = JavobForm(instance=javob) if mumkin else None
    if request.method == 'POST':
        if not mumkin:
            messages.error(request, _("Bu topshiriq baholangan — javobni o'zgartirib bo'lmaydi."))
            return redirect('talaba:topshiriq', pk=mashq.pk)
        form = JavobForm(request.POST, request.FILES, instance=javob)
        if form.is_valid():
            obj = form.save(commit=False)
            yangi = obj.pk is None
            obj.user, obj.mashq = request.user, mashq
            if not yangi:
                obj.urinish += 1
            obj.holati = H.YUBORILGAN
            obj.yuborilgan = timezone.now()
            obj.save()
            servis.bolimni_belgilash(request.user, mashq.mavzu, 'baholash')
            messages.success(
                request,
                _("Javobingiz o'qituvchiga yuborildi. Baholangach natijani shu yerda va «Baholarim» bo'limida ko'rasiz.")
                if yangi else _("Javob yangilandi va qayta tekshiruvga yuborildi."),
            )
            return redirect('talaba:topshiriq', pk=mashq.pk)
        messages.error(request, _("Javob yuborilmadi — xatolarni tuzating."))

    kriteriyalar = list(mashq.mavzu.indikator.kriteriyalar.order_by('-baho')) if mashq.mavzu.indikator else []
    qolganlar = list(servis.topshiriqlar_qs().filter(mavzu=mashq.mavzu).exclude(pk=mashq.pk))
    return render(request, 'talaba/topshiriq.html', {
        'profil': request.profil, 'mashq': mashq, 'mavzu': mashq.mavzu, 'javob': javob,
        'form': form, 'mumkin': mumkin, 'kriteriyalar': kriteriyalar, 'qolganlar': qolganlar,
    })


@login_required
def javob_fayli(request, pk):
    """Javob fayli faqat egasiga va o'qituvchiga ochiq (media manzili oshkor qilinmaydi)."""
    javob = get_object_or_404(TopshiriqJavobi, pk=pk)
    profil = profil_olish(request.user)
    ruxsat = javob.user_id == request.user.pk or request.user.is_superuser or profil.faol_oqituvchi
    if not ruxsat or not javob.fayl:
        raise Http404
    try:
        return FileResponse(javob.fayl.open('rb'), as_attachment=True, filename=javob.fayl_nomi)
    except (FileNotFoundError, OSError):
        raise Http404(_("Fayl topilmadi"))


# ==========================================================================
# Baholar jurnali
# ==========================================================================
@talaba_kerak
def baholarim(request):
    javoblar = (TopshiriqJavobi.objects.filter(user=request.user)
                .select_related('mashq__mavzu').order_by('mashq__mavzu__tartib', 'mashq__tartib'))
    return render(request, 'talaba/baholarim.html', {
        'profil': request.profil,
        'hisobot': servis.talaba_hisoboti(request.user),
        'javoblar': javoblar,
        'urinishlar': TestUrinish.objects.filter(user=request.user).select_related('mavzu'),
        'natijalar_progress': servis.natijalar_boyicha(request.user),
        'kabinet_url': reverse('accounts:kabinet'),
    })
