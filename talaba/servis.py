"""
Talaba o'zlashtirishini hisoblash (talaba paneli va o'qituvchi paneli uchun umumiy).
"""

from django.db.models import Avg, Count, Max, Q
from django.utils import timezone

from courses.models import AmaliyMashq, Mavzu, OqitishNatijasi

from .models import MavzuHolati, TestUrinish, TopshiriqJavobi, foizdan_baho

M = AmaliyMashq.Turi
TOPSHIRIQ_TURLARI = [M.AMALIY, M.MUSTAQIL]
H = TopshiriqJavobi.Holat


def topshiriqlar_qs():
    """Talaba bajarib yuboradigan topshiriqlar (testlardan tashqari)."""
    return AmaliyMashq.objects.filter(turi__in=TOPSHIRIQ_TURLARI, joylangan=True)


def holatlar_xaritasi(user):
    """{mavzu_id: MavzuHolati}"""
    return {h.mavzu_id: h for h in MavzuHolati.objects.filter(user=user)}


def eng_yaxshi_testlar(user):
    """{mavzu_id: {'foiz': eng yuqori %, 'soni': urinishlar}}"""
    return {
        r['mavzu_id']: {'foiz': r['eng'], 'soni': r['n']}
        for r in TestUrinish.objects.filter(user=user).values('mavzu_id').annotate(eng=Max('foiz'), n=Count('id'))
    }


def javoblar_xaritasi(user):
    """{mashq_id: TopshiriqJavobi}"""
    return {j.mashq_id: j for j in TopshiriqJavobi.objects.filter(user=user)}


def test_savollari_soni():
    """{mavzu_id: test savollari soni}"""
    return {
        r['mavzu_id']: r['n']
        for r in AmaliyMashq.objects.filter(turi=M.TEST, joylangan=True).values('mavzu_id').annotate(n=Count('id'))
    }


def mavzu_holati_nomi(h):
    """'organilgan' / 'jarayonda' / 'yangi'"""
    if h is None:
        return 'yangi'
    return 'organilgan' if h.organilgan else 'jarayonda'


def bolimni_belgilash(user, mavzu, bolim_slug=None):
    """Talaba mavzuni (yoki uning bo'limini) ochganda chaqiriladi."""
    h, _ = MavzuHolati.objects.get_or_create(user=user, mavzu=mavzu)
    h.oxirgi_ochilgan = timezone.now()
    maydonlar = ['oxirgi_ochilgan']
    if bolim_slug and bolim_slug not in h.korilgan_bolimlar:
        h.korilgan_bolimlar = [*h.korilgan_bolimlar, bolim_slug]
        maydonlar.append('korilgan_bolimlar')
    h.save(update_fields=maydonlar)
    return h


def talaba_hisoboti(user):
    """Talabaning umumiy ko'rsatkichlari (bosh sahifa va o'qituvchi uchun)."""
    jami_mavzu = Mavzu.objects.count()
    holatlar = MavzuHolati.objects.filter(user=user)
    organilgan = holatlar.filter(organilgan__isnull=False).count()
    ochilgan = holatlar.count()

    testlar = eng_yaxshi_testlar(user)
    test_mavzulari = len(test_savollari_soni())
    test_orta = round(sum(t['foiz'] for t in testlar.values()) / len(testlar)) if testlar else None

    jami_topshiriq = topshiriqlar_qs().count()
    javoblar = TopshiriqJavobi.objects.filter(user=user)
    sonlar = javoblar.aggregate(
        yuborilgan=Count('id'),
        tekshirilmoqda=Count('id', filter=Q(holati=H.YUBORILGAN)),
        qaytarilgan=Count('id', filter=Q(holati=H.QAYTARILGAN)),
        baholangan=Count('id', filter=Q(holati=H.BAHOLANGAN)),
        orta_baho=Avg('baho', filter=Q(holati=H.BAHOLANGAN)),
    )
    return {
        'jami_mavzu': jami_mavzu,
        'organilgan': organilgan,
        'ochilgan': ochilgan,
        'jarayonda': ochilgan - organilgan,
        'foiz': round(organilgan * 100 / jami_mavzu) if jami_mavzu else 0,
        'test_mavzulari': test_mavzulari,
        'topshirilgan_test': len(testlar),
        'test_orta': test_orta,
        'test_orta_baho': foizdan_baho(test_orta) if test_orta is not None else None,
        'jami_topshiriq': jami_topshiriq,
        'bajarilmagan': max(jami_topshiriq - sonlar['yuborilgan'], 0),
        **{k: v for k, v in sonlar.items() if k != 'orta_baho'},
        'orta_baho': round(sonlar['orta_baho'], 1) if sonlar['orta_baho'] is not None else None,
        'oxirgi_faollik': holatlar.aggregate(t=Max('oxirgi_ochilgan'))['t'],
    }


def natijalar_boyicha(user):
    """Har bir o'qitish natijasi bo'yicha o'rganilgan mavzular ulushi."""
    organilganlar = set(
        MavzuHolati.objects.filter(user=user, organilgan__isnull=False).values_list('mavzu_id', flat=True)
    )
    mavzular = {}
    for pk, natija_id in Mavzu.objects.filter(indikator__isnull=False).values_list('pk', 'indikator__natija_id'):
        mavzular.setdefault(natija_id, []).append(pk)
    natija = []
    for n in OqitishNatijasi.objects.only('pk', 'raqami', 'matni'):
        idlar = mavzular.get(n.pk, [])
        tugagan = sum(1 for i in idlar if i in organilganlar)
        natija.append({
            'natija': n, 'jami': len(idlar), 'organilgan': tugagan,
            'foiz': round(tugagan * 100 / len(idlar)) if idlar else 0,
        })
    return natija


def davom_ettirish(user):
    """
    Talaba qayerdan davom ettirishi kerak:
    oxirgi ochgan, lekin tugatmagan mavzu, aks holda tartib bo'yicha birinchi o'rganilmagan mavzu.
    """
    oxirgi = (MavzuHolati.objects.filter(user=user, organilgan__isnull=True)
              .select_related('mavzu').order_by('-oxirgi_ochilgan').first())
    if oxirgi:
        return oxirgi.mavzu, 'davom'
    tugaganlar = MavzuHolati.objects.filter(user=user, organilgan__isnull=False).values('mavzu_id')
    keyingi = Mavzu.objects.exclude(pk__in=tugaganlar).order_by('tartib').first()
    if keyingi:
        return keyingi, ('yangi' if not MavzuHolati.objects.filter(user=user).exists() else 'keyingi')
    return None, 'tugadi'
