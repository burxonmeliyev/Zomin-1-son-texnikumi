"""
O'qituvchi paneli: talabalar javoblarini tekshirish va o'zlashtirishni kuzatish.

  /oqituvchi/javoblar/                — kelgan javoblar (holat, guruh, qidiruv bo'yicha)
  /oqituvchi/javob/<pk>/              — javobni ko'rish, baholash yoki qaytarish
  /oqituvchi/talabalar/               — talabalar o'zlashtirish jadvali
  /oqituvchi/talaba/<pk>/             — bitta talaba: mavzular, testlar, topshiriqlar
"""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Max, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profil
from courses.models import Mavzu
from talaba import servis
from talaba.forms import BaholashForm
from talaba.models import MavzuHolati, TestUrinish, TopshiriqJavobi

from .decorators import oqituvchi_kerak

User = get_user_model()
H = TopshiriqJavobi.Holat


def _guruhlar():
    return list(Profil.objects.filter(rol=Profil.Rol.TALABA).exclude(guruh='')
                .order_by('guruh').values_list('guruh', flat=True).distinct())


# ==========================================================================
# Javoblar
# ==========================================================================
@oqituvchi_kerak
def javoblar(request):
    f = {k: request.GET.get(k, '') for k in ('holat', 'guruh', 'q')}
    if 'holat' not in request.GET:
        f['holat'] = H.YUBORILGAN            # standart: tekshirilmaganlar
    qs = TopshiriqJavobi.objects.select_related('user__profil', 'mashq__mavzu').order_by('yuborilgan')
    sonlar = dict(qs.values_list('holati').annotate(n=Count('id')).order_by())
    if f['holat'] in H.values:
        qs = qs.filter(holati=f['holat'])
    if f['holat'] != H.YUBORILGAN:
        qs = qs.order_by('-yuborilgan')
    if f['guruh']:
        qs = qs.filter(user__profil__guruh=f['guruh'])
    if f['q']:
        qs = qs.filter(Q(user__last_name__icontains=f['q']) | Q(user__first_name__icontains=f['q'])
                       | Q(user__username__icontains=f['q']) | Q(mashq__sarlavha__icontains=f['q'])
                       | Q(mashq__mavzu__nomi__icontains=f['q']))
    return render(request, 'panel/javoblar.html', {
        'javoblar': qs, 'f': f, 'guruhlar': _guruhlar(),
        'holatlar': [(v, l, sonlar.get(v, 0)) for v, l in H.choices],
        'jami': sum(sonlar.values()),
    })


@oqituvchi_kerak
def javob(request, pk):
    obj = get_object_or_404(TopshiriqJavobi.objects.select_related('user__profil', 'mashq__mavzu__indikator', 'baholagan'), pk=pk)
    mashq = obj.mashq
    form = BaholashForm(
        request.POST or None, max_ball=mashq.ball,
        initial={'baho': obj.baho, 'ball': obj.ball, 'izoh': obj.izoh},
    )
    if request.method == 'POST':
        amal = 'qaytarish' if 'qaytarish' in request.POST else 'baholash'
        if form.tekshir(amal):
            d = form.cleaned_data
            obj.izoh = d.get('izoh', '').strip()
            obj.baholagan = request.user
            obj.baholangan = timezone.now()
            if amal == 'qaytarish':
                obj.holati, obj.baho, obj.ball = H.QAYTARILGAN, None, None
                messages.info(request, f"Javob {obj.user.profil.toliq_ism} ga qayta ishlash uchun qaytarildi.")
            else:
                obj.holati, obj.baho, obj.ball = H.BAHOLANGAN, d['baho'], d.get('ball')
                messages.success(request, f"{obj.user.profil.toliq_ism}: «{mashq.sarlavha}» — {obj.baho} baho qo'yildi.")
            obj.save()
            # Navbatdagi tekshirilmagan javobga o'tish
            keyingi = (TopshiriqJavobi.objects.filter(holati=H.YUBORILGAN).exclude(pk=obj.pk)
                       .order_by('yuborilgan').first())
            if keyingi and 'va_keyingi' in request.POST:
                return redirect('panel:javob', pk=keyingi.pk)
            return redirect(reverse('panel:javoblar'))
        messages.error(request, "Saqlanmadi — formadagi xatolarni tuzating.")

    kriteriyalar = list(mashq.mavzu.indikator.kriteriyalar.order_by('-baho')) if mashq.mavzu.indikator else []
    return render(request, 'panel/javob.html', {
        'obj': obj, 'mashq': mashq, 'mavzu': mashq.mavzu, 'form': form, 'kriteriyalar': kriteriyalar,
        'talaba_profil': obj.user.profil,
        'navbatda': TopshiriqJavobi.objects.filter(holati=H.YUBORILGAN).exclude(pk=obj.pk).count(),
    })


# ==========================================================================
# Talabalar
# ==========================================================================
@oqituvchi_kerak
def talabalar(request):
    f = {k: request.GET.get(k, '') for k in ('guruh', 'kurs', 'q')}
    qs = (User.objects.filter(profil__rol=Profil.Rol.TALABA).select_related('profil')
          .order_by('profil__guruh', 'last_name', 'first_name'))
    if f['guruh']:
        qs = qs.filter(profil__guruh=f['guruh'])
    if f['kurs'].isdigit():
        qs = qs.filter(profil__kurs=int(f['kurs']))
    if f['q']:
        qs = qs.filter(Q(last_name__icontains=f['q']) | Q(first_name__icontains=f['q']) | Q(username__icontains=f['q']))
    talabalar = list(qs)
    idlar = [u.pk for u in talabalar]

    jami_mavzu = Mavzu.objects.count()
    jami_topshiriq = servis.topshiriqlar_qs().count()
    organilgan = dict(MavzuHolati.objects.filter(user_id__in=idlar, organilgan__isnull=False)
                      .values_list('user_id').annotate(n=Count('id')).order_by())
    faollik = dict(MavzuHolati.objects.filter(user_id__in=idlar)
                   .values_list('user_id').annotate(t=Max('oxirgi_ochilgan')).order_by())
    # Test: har mavzu bo'yicha eng yaxshi natijalar o'rtachasi
    eng = {}
    for r in (TestUrinish.objects.filter(user_id__in=idlar).values('user_id', 'mavzu_id').annotate(e=Max('foiz'))):
        eng.setdefault(r['user_id'], []).append(r['e'])
    javob_sonlari = {
        r['user_id']: r for r in TopshiriqJavobi.objects.filter(user_id__in=idlar).values('user_id').annotate(
            n=Count('id'), kutilmoqda=Count('id', filter=Q(holati=H.YUBORILGAN)),
            orta=Avg('baho', filter=Q(holati=H.BAHOLANGAN)),
        )
    }
    for u in talabalar:
        u.organilgan = organilgan.get(u.pk, 0)
        u.foiz = round(u.organilgan * 100 / jami_mavzu) if jami_mavzu else 0
        u.faollik = faollik.get(u.pk)
        t = eng.get(u.pk)
        u.test_orta = round(sum(t) / len(t)) if t else None
        u.test_soni = len(t) if t else 0
        j = javob_sonlari.get(u.pk, {})
        u.javob_soni = j.get('n', 0)
        u.kutilmoqda = j.get('kutilmoqda', 0)
        u.orta_baho = round(j['orta'], 1) if j.get('orta') is not None else None

    return render(request, 'panel/talabalar.html', {
        'talabalar': talabalar, 'f': f, 'guruhlar': _guruhlar(), 'kurslar': Profil.Kurs.choices,
        'jami_mavzu': jami_mavzu, 'jami_topshiriq': jami_topshiriq,
        'test_mavzulari': len(servis.test_savollari_soni()),
    })


@oqituvchi_kerak
def talaba(request, pk):
    u = get_object_or_404(User.objects.select_related('profil'), pk=pk, profil__rol=Profil.Rol.TALABA)
    holatlar = servis.holatlar_xaritasi(u)
    testlar = servis.eng_yaxshi_testlar(u)
    mavzular = list(Mavzu.objects.select_related('indikator').order_by('tartib'))
    for m in mavzular:
        m.h = holatlar.get(m.pk)
        m.holat = servis.mavzu_holati_nomi(m.h)
        m.test = testlar.get(m.pk)
    return render(request, 'panel/talaba.html', {
        'u': u, 'talaba_profil': u.profil,
        'hisobot': servis.talaba_hisoboti(u),
        'mavzular': mavzular,
        'javoblar': TopshiriqJavobi.objects.filter(user=u).select_related('mashq__mavzu').order_by('-yuborilgan'),
        'urinishlar': TestUrinish.objects.filter(user=u).select_related('mavzu')[:20],
        'natijalar_progress': servis.natijalar_boyicha(u),
    })
