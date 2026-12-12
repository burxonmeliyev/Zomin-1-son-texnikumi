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

import random

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import profil_olish
from akademik.models import MAKS_TALABA, yonalish_talabalari
from core.fan_xizmat import fan_malumoti
from core.models import KasbFani, SaytMalumoti
from courses.models import AmaliyMashq, Mavzu, OqitishNatijasi

from . import joylangan, ketma_ketlik, servis
from .decorators import talaba_kerak
from .forms import JavobForm
from .yonalish import faol_yonalishlar
from .models import FanMavzuHolati, MavzuHolati, TestUrinish, TopshiriqJavobi, foizdan_baho
from django.utils.translation import gettext_lazy as _

M = AmaliyMashq.Turi
H = TopshiriqJavobi.Holat
TEST_VAQT_ZAXIRASI = 30  # soniya: tarmoq kechikishi uchun


def _keyingi(request, standart):
    url = request.POST.get('keyingi') or request.GET.get('keyingi') or ''
    from core.xavfsizlik import xavfsiz_yol
    return xavfsiz_yol(request, url, standart)      # /\evil.com kabi aylanma yo'llar ham to'siladi


def _vazifalar(user, profil, javoblar):
    """O'qituvchi bergan va hali bajarilmagan test va topshiriqlar — fan bo'yicha."""
    topshirilgan = servis.eng_yaxshi_testlar(user)
    savollar = servis.test_savollari_soni()
    ishlar = [
        {'nomi': m.nomi, 'mavzu': _('%(n)s-mavzu') % {'n': m.tartib}, 'turi': _("Test"), 'holat': 'bajarilmagan',
         'url': reverse('talaba:test', args=[m.slug])}
        for m in Mavzu.objects.filter(pk__in=savollar).exclude(pk__in=topshirilgan).order_by('tartib')
    ]
    for x in servis.topshiriqlar_qs().select_related('mavzu').order_by('mavzu__tartib', 'tartib', 'id'):
        j = javoblar.get(x.pk)
        if j is None or j.holati == H.QAYTARILGAN:
            ishlar.append({
                'nomi': x.sarlavha, 'mavzu': f"{_('%(n)s-mavzu') % {'n': x.mavzu.tartib}}: {x.mavzu.nomi}",
                'turi': x.get_turi_display(), 'holat': 'qaytarilgan' if j else 'bajarilmagan',
                'url': reverse('talaba:topshiriq', args=[x.pk]),
            })

    def fayllilar(fan, fm):
        return ([{**r, 'turi': _("Test")} for r in joylangan.test_resurslari(fan, fm)]
                + [{**r, 'turi': _("Topshiriq")} for r in joylangan.topshiriq_resurslari(fan, fm)])

    return joylangan.guruhlar(profil, ishlar, fayllilar)


# ==========================================================================
# Bosh sahifa (accounts.kabinet talaba uchun shu kontekstni ishlatadi)
# ==========================================================================
def bosh_konteksti(user):
    hisobot = servis.talaba_hisoboti(user)
    mavzu, holat = servis.davom_ettirish(user)
    javoblar = servis.javoblar_xaritasi(user)
    profil = profil_olish(user)
    return {
        'qatorlar': _fan_qatorlari(user, profil.joriy_yonalish),
        'hisobot': hisobot,
        'davom_mavzu': mavzu,
        'davom_holat': holat,
        'davom_holati': MavzuHolati.objects.filter(user=user, mavzu=mavzu).first() if mavzu else None,
        'vazifalar': _vazifalar(user, profil, javoblar),
        'oxirgi_baholar': (TopshiriqJavobi.objects.filter(user=user, holati__in=[H.BAHOLANGAN, H.QAYTARILGAN])
                           .select_related('mashq__mavzu').order_by('-baholangan')[:4]),
        'oxirgi_testlar': TestUrinish.objects.filter(user=user).select_related('mavzu')[:4],
    }


# ==========================================================================
# Yo'nalish va fanlar
# ==========================================================================
@talaba_kerak
def yonalish_tanlash(request):
    """Yo'nalishi yo'q talaba uni bir marta tanlaydi (keyin faqat administrator o'zgartiradi)."""
    if request.profil.joriy_yonalish:
        return redirect('talaba:fanlar')
    faol = faol_yonalishlar()
    if request.method == 'POST':
        qiymat = request.POST.get('yonalish', '')
        y = faol.filter(pk=qiymat).first() if qiymat.isdigit() else None
        if y is None:
            messages.error(request, _("Yo'nalishni tanlang."))
        elif yonalish_talabalari(y).count() >= MAKS_TALABA:
            messages.error(request, _("Bu yo'nalishda bo'sh o'rin qolmagan. Administratorga murojaat qiling."))
        else:
            request.profil.yonalish = y
            request.profil.save(update_fields=['yonalish'])
            messages.success(request, _("Yo'nalish tanlandi. Mana uning fanlari."))
            return redirect('talaba:fanlar')
    return render(request, 'talaba/yonalish.html', {'profil': request.profil, 'yonalishlar': faol})


def _foiz(qism, jami):
    return round(qism * 100 / jami) if jami else 0


def _fan_qatorlari(user, yonalish):
    """Yo'nalish fanlari va har birida o'rganilgan darslar soni."""
    if yonalish is None:
        return []
    qatorlar = []
    for f in KasbFani.objects.filter(yonalish=yonalish, faol=True):
        royxat = ketma_ketlik.qadamlar(user, f)
        tugagan = sum(1 for q in royxat if q['tugagan'])
        qatorlar.append({'fan': f, 'jami': len(royxat), 'tugagan': tugagan, 'foiz': _foiz(tugagan, len(royxat))})
    return qatorlar


@talaba_kerak
def fanlar(request):
    yonalish = request.profil.joriy_yonalish
    if yonalish is None:
        return redirect('talaba:yonalish')
    return render(request, 'talaba/fanlar.html', {
        'profil': request.profil, 'yonalish': yonalish,
        'qatorlar': _fan_qatorlari(request.user, yonalish),
    })


def _oz_fani(request, pk):
    yonalish = request.profil.joriy_yonalish
    if yonalish is None:
        raise Http404
    return get_object_or_404(KasbFani, pk=pk, yonalish=yonalish, faol=True)


@talaba_kerak
def fan(request, pk):
    obj = _oz_fani(request, pk)
    royxat = ketma_ketlik.qadamlar(request.user, obj)
    tugagan = sum(1 for q in royxat if q['tugagan'])
    return render(request, 'talaba/fan.html', {
        'profil': request.profil, 'fan': obj, 'qadamlar': royxat, 'tugagan': tugagan,
        'foiz': _foiz(tugagan, len(royxat)), 'joriy_dars': ketma_ketlik.joriy_qadam(royxat),
    })


@talaba_kerak
@require_POST
def fan_mavzu_organildi(request, pk, tartib):
    """Modulsiz fan darsini tugatish va keyingi darsga o'tish."""
    obj = _oz_fani(request, pk)
    if obj.modul_ulangan:
        raise Http404
    fm = fan_malumoti(obj)
    qadam = next((q for q in ketma_ketlik.qadamlar(request.user, obj, fm) if q['mavzu'].tartib == tartib), None)
    if qadam is None:
        raise Http404
    FanMavzuHolati.objects.get_or_create(user=request.user, fan=obj, kalit=qadam['mavzu'].kalit)
    keyingi = ketma_ketlik.joriy_qadam(ketma_ketlik.qadamlar(request.user, obj, fm))
    if keyingi:
        messages.success(request, _("Barakalla! Keyingi darsga o'tdingiz."))
        return redirect(keyingi['mavzu'].url)
    messages.success(request, _("Tabriklaymiz! Bu fanning barcha darslarini o'rgandingiz."))
    return redirect('talaba:fan', pk=obj.pk)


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
    guruhlar = joylangan.guruhlar(request.profil, mavzular, joylangan.test_resurslari)
    return render(request, 'talaba/testlar.html', {
        'profil': request.profil, 'mavzular': mavzular, 'guruhlar': guruhlar,
        'topshirilgan': sum(1 for m in mavzular if m.natija),
        'urinishlar': TestUrinish.objects.filter(user=request.user).select_related('mavzu')[:10],
    })


def _test_sessiya_kaliti(mavzu):
    return f'test_{mavzu.pk}'


def _test_sessiyasi(request, mavzu, vaqt_limiti, yangilash=False):
    """Test urinishining sessiyadagi holati: aralashtirish urug'i va boshlangan vaqt.

    Sahifa yangilansa, tartib va taymer saqlanib qoladi. Vaqti o'tib ketgan (topshirilmagan)
    sessiya yangisi bilan almashtiriladi.
    """
    kalit = _test_sessiya_kaliti(mavzu)
    hozir = timezone.now().timestamp()
    s = request.session.get(kalit)
    eskirgan = bool(s and vaqt_limiti and hozir - s['boshlangan'] > vaqt_limiti * 60 + TEST_VAQT_ZAXIRASI)
    if not s or (yangilash and eskirgan):
        s = {'urug': random.randrange(1, 2 ** 31), 'boshlangan': hozir}
        request.session[kalit] = s
    return s


def _savollarni_tayyorlash(savollar, urug, aralashtir):
    """Savollar va variantlar tartibini urug' bo'yicha aralashtiradi.

    Variant qiymati (value) — asl raqami, shuning uchun HTML'da to'g'ri javob ko'rinmaydi va
    baholash aralashtirishga bog'liq emas.
    """
    rnd = random.Random(urug)
    if aralashtir:
        rnd.shuffle(savollar)
    for s in savollar:
        s.variantlar_tartibi = list(enumerate(s.variantlar_royxati, 1))
        if aralashtir:
            rnd.shuffle(s.variantlar_tartibi)
    return savollar


def javoblar_ochiqmi(sayt, urinish, urinishlar_soni):
    """Natija sahifasida to'g'ri variantlar ko'rsatiladimi (sayt sozlamasiga ko'ra)."""
    K = sayt.JavobKorsatish
    if sayt.test_javoblarni_korsatish == K.DARHOL:
        return True
    if sayt.test_javoblarni_korsatish == K.YOQ:
        return False
    limit = sayt.test_urinish_limiti
    return urinish.foiz == 100 or bool(limit and urinishlar_soni >= limit)


@talaba_kerak
def test(request, slug):
    mavzu = get_object_or_404(Mavzu, slug=slug)
    savollar = list(mavzu.mashqlar.filter(turi=M.TEST, joylangan=True).order_by('tartib', 'id'))
    if not savollar:
        messages.info(request, _("Bu mavzu uchun test savollari hali kiritilmagan."))
        return redirect('talaba:testlar')

    sayt = SaytMalumoti.load()
    limit, vaqt_limiti = sayt.test_urinish_limiti, sayt.test_vaqti
    oldingi = TestUrinish.objects.filter(user=request.user, mavzu=mavzu)
    urinishlar_soni = oldingi.count()
    if limit and urinishlar_soni >= limit:
        messages.warning(
            request, _("Bu test uchun urinishlar soni tugagan (%(n)s ta).") % {'n': limit},
        )
        return redirect('talaba:test_natija', pk=oldingi.order_by('-sana').first().pk)

    # Vaqti o'tib ketgan, lekin topshirilmagan urinish jimgina qayta boshlanmaydi —
    # u 0 ball bilan yoziladi (aks holda taymerni cheksiz qayta boshlash mumkin bo'lardi).
    kalit = _test_sessiya_kaliti(mavzu)
    eski = request.session.get(kalit)
    if (request.method == 'GET' and eski and vaqt_limiti
            and timezone.now().timestamp() - eski['boshlangan'] > vaqt_limiti * 60 + TEST_VAQT_ZAXIRASI):
        urinish = TestUrinish.objects.create(
            user=request.user, mavzu=mavzu, togri=0, jami=len(savollar), foiz=0, javoblar={},
            sarflangan_vaqt=vaqt_limiti * 60,
        )
        request.session.pop(kalit, None)
        messages.warning(request, _("Oldingi urinish vaqti tugagan va topshirilmagan — u 0 ball bilan hisoblandi."))
        return redirect('talaba:test_natija', pk=urinish.pk)

    sessiya = _test_sessiyasi(request, mavzu, vaqt_limiti, yangilash=request.method == 'GET')
    otgan = int(timezone.now().timestamp() - sessiya['boshlangan'])
    vaqt_tugadi = bool(vaqt_limiti and otgan > vaqt_limiti * 60)
    # Muddat (tarmoq zaxirasi bilan) serverda tekshiriladi: kechikkan javoblar hisoblanmaydi
    kechikdi = bool(vaqt_limiti and otgan > vaqt_limiti * 60 + TEST_VAQT_ZAXIRASI)

    xatolar = False
    tanlangan = {}
    if request.method == 'POST':
        for s in savollar:
            v = request.POST.get(f'savol-{s.pk}', '')
            if v.isdigit() and 1 <= int(v) <= len(s.variantlar_royxati):
                tanlangan[str(s.pk)] = int(v)
        if kechikdi:
            tanlangan = {}
        if len(tanlangan) < len(savollar) and 'baribir' not in request.POST and not vaqt_tugadi:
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
                sarflangan_vaqt=max(otgan, 0),
            )
            request.session.pop(_test_sessiya_kaliti(mavzu), None)
            servis.bolimni_belgilash(request.user, mavzu, 'baholash')
            if kechikdi:
                messages.warning(request, _("Javoblar ajratilgan vaqtdan keyin yuborildi va hisoblanmadi."))
            elif vaqt_tugadi:
                messages.info(request, _("Ajratilgan vaqt tugadi — test avtomatik topshirildi."))
            return redirect('talaba:test_natija', pk=urinish.pk)

    _savollarni_tayyorlash(savollar, sessiya['urug'], sayt.test_aralashtirish)
    for s in savollar:
        s.tanlangan = tanlangan.get(str(s.pk))
    return render(request, 'talaba/test.html', {
        'profil': request.profil, 'mavzu': mavzu, 'savollar': savollar, 'xatolar': xatolar,
        'urinishlar_soni': urinishlar_soni,
        'urinish_limiti': limit,
        'qolgan_urinish': limit - urinishlar_soni if limit else None,
        'qolgan_soniya': max(vaqt_limiti * 60 - otgan, 0) if vaqt_limiti else None,
        'eng_yaxshi': max((u.foiz for u in oldingi), default=None),
    })


@talaba_kerak
def test_natija(request, pk):
    urinish = get_object_or_404(TestUrinish.objects.select_related('mavzu'), pk=pk, user=request.user)
    sayt = SaytMalumoti.load()
    foizlar = list(TestUrinish.objects.filter(user=request.user, mavzu=urinish.mavzu)
                   .values_list('foiz', flat=True))
    ochiq = javoblar_ochiqmi(sayt, urinish, len(foizlar))
    savollar = list(urinish.mavzu.mashqlar.filter(turi=M.TEST).order_by('tartib', 'id'))
    for s in savollar:
        s.tanlangan = urinish.javoblar.get(str(s.pk))
        s.togrimi = s.tanlangan == s.togri_javob
        s.qatorlar = [
            {'n': i, 'matn': v, 'togri': ochiq and i == s.togri_javob, 'tanlangan': i == s.tanlangan}
            for i, v in enumerate(s.variantlar_royxati, 1)
        ]
    limit = sayt.test_urinish_limiti
    return render(request, 'talaba/test_natija.html', {
        'profil': request.profil, 'urinish': urinish, 'mavzu': urinish.mavzu, 'savollar': savollar,
        'eng_yaxshi': max(foizlar, default=urinish.foiz),
        'javoblar_ochiq': ochiq,
        'qayta_mumkin': not limit or len(foizlar) < limit,
        'qolgan_urinish': limit - len(foizlar) if limit else None,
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
    # Faylli / havolali topshiriqlar (javob yuborilmaydigan fanlar) holat filtrida qatnashmaydi
    def fayllilar(fan, fm):
        if f['holat'] or f['turi'] not in ('', M.AMALIY):
            return []
        return [r for r in joylangan.topshiriq_resurslari(fan, fm) if f['q'].lower() in r['nomi'].lower()]

    guruhlar = joylangan.guruhlar(request.profil, royxat, fayllilar)
    fayl_soni = sum(len(g['resurslar']) for g in guruhlar)
    return render(request, 'talaba/topshiriqlar.html', {
        'profil': request.profil, 'guruhlar': guruhlar, 'f': f,
        'holatlar': [(k, nom, sonlar[k]) for k, nom in HOLAT_FILTRLARI],
        'turlar': [(t, M(t).label) for t in servis.TOPSHIRIQ_TURLARI],
        'jami': sum(sonlar.values()) + fayl_soni,
    })


@talaba_kerak
def topshiriq(request, pk):
    # Javob yuborgan talaba topshirig'ini keyin ham ko'ra oladi
    ochiq = AmaliyMashq.objects.filter(Q(joylangan=True) | Q(javoblar__user=request.user)).values('pk')
    mashq = get_object_or_404(
        AmaliyMashq.objects.select_related('mavzu__indikator'), pk=pk, pk__in=ochiq,
        turi__in=servis.TOPSHIRIQ_TURLARI,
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
    urinishlar = TestUrinish.objects.filter(user=request.user).select_related('mavzu')
    return render(request, 'talaba/baholarim.html', {
        'profil': request.profil,
        'fan_nomi': joylangan.modulli_fan_nomi(request.profil),
        'hisobot': servis.talaba_hisoboti(request.user),
        'javoblar': javoblar,
        'urinishlar': urinishlar,
        'kabinet_url': reverse('accounts:kabinet'),
    })
