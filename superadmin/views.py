"""
Super admin paneli: foydalanuvchilar, sayt sozlamalari, statistika va zaxira nusxa.
O'quv dasturi (natija, indikator, mavzu, material) — O'qituvchi panelida (/oqituvchi/).
"""

import sqlite3
import tempfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Profil
from accounts.permissions import profil_olish
from core.models import SaytMalumoti
from courses.models import Adabiyot, BaholashIndikatori, ImtihonTalabi, Material, Modul
from courses.statistika import tayyorlik_hisoboti

from .decorators import superadmin_kerak
from .forms import FoydalanuvchiForm, ParolForm, SaytForm

User = get_user_model()


def _keyingi(request, standart):
    url = request.POST.get('keyingi') or request.GET.get('keyingi') or ''
    return url if url.startswith('/') and not url.startswith('//') else standart


# ==========================================================================
# Bosh sahifa
# ==========================================================================
@superadmin_kerak
def bosh(request):
    profillar = Profil.objects.select_related('user')
    hafta = timezone.now() - timedelta(days=7)
    sayt = SaytMalumoti.load()
    context = {
        'talabalar': profillar.filter(rol=Profil.Rol.TALABA).count(),
        'oqituvchilar': profillar.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=True).count(),
        'kutayotganlar': profillar.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=False).count(),
        'adminlar': User.objects.filter(is_superuser=True).count(),
        'bloklanganlar': User.objects.filter(is_active=False).count(),
        'shu_hafta': User.objects.filter(date_joined__gte=hafta).count(),
        'jami_foydalanuvchi': User.objects.count(),
        'yangilar': User.objects.select_related('profil').order_by('-date_joined')[:8],
        'oxirgi_kirganlar': User.objects.exclude(last_login=None).select_related('profil').order_by('-last_login')[:6],
        'hisobot': tayyorlik_hisoboti(),
        'modul': Modul.joriy(),
        'indikatorlar': BaholashIndikatori.objects.count(),
        'imtihon': ImtihonTalabi.objects.count(),
        'adabiyot': Adabiyot.objects.count(),
        'sayt': sayt,
    }
    return render(request, 'superadmin/bosh.html', context)


# ==========================================================================
# Foydalanuvchilar
# ==========================================================================
OMMAVIY_AMALLAR = {
    'tasdiqlash': "O'qituvchilarni tasdiqlash",
    'tasdiq_bekor': "O'qituvchi tasdig'ini bekor qilish",
    'faollashtirish': "Faollashtirish",
    'bloklash': "Bloklash",
    'ochirish': "O'chirish",
}


def _ommaviy_amal(request, amal, idlar):
    """Belgilangan foydalanuvchilar ustida amal. O'zingizga va oxirgi super adminga ta'sir qilmaydi."""
    qs = User.objects.filter(pk__in=idlar).exclude(pk=request.user.pk)
    n = 0
    if amal in ('tasdiqlash', 'tasdiq_bekor'):
        holat = amal == 'tasdiqlash'
        for p in Profil.objects.filter(user__in=qs, rol=Profil.Rol.OQITUVCHI).exclude(tasdiqlangan=holat):
            p.tasdiqlangan = holat
            p.save()
            n += 1
    elif amal == 'faollashtirish':
        n = qs.filter(is_active=False).update(is_active=True)
    elif amal == 'bloklash':
        n = qs.filter(is_active=True).update(is_active=False)
    elif amal == 'ochirish':
        n = qs.count()
        qs.delete()
    return n


@superadmin_kerak
def foydalanuvchilar(request):
    if request.method == 'POST':
        amal = request.POST.get('amal')
        idlar = [int(i) for i in request.POST.getlist('tanlangan') if i.isdigit()]
        if amal not in OMMAVIY_AMALLAR:
            messages.error(request, "Amalni tanlang.")
        elif not idlar:
            messages.error(request, "Hech kim belgilanmagan.")
        else:
            if request.user.pk in idlar:
                messages.warning(request, "O'z hisobingiz amaldan chiqarib qo'yildi.")
            n = _ommaviy_amal(request, amal, idlar)
            messages.success(request, f"«{OMMAVIY_AMALLAR[amal]}»: {n} ta foydalanuvchi.")
        return redirect(_keyingi(request, reverse('superadmin:foydalanuvchilar')))

    qs = User.objects.select_related('profil').order_by('-date_joined')
    f = {k: request.GET.get(k, '') for k in ('rol', 'holat', 'q', 'guruh')}
    if f['rol'] == 'admin':
        qs = qs.filter(is_superuser=True)
    elif f['rol'] in Profil.Rol.values:
        qs = qs.filter(profil__rol=f['rol'], is_superuser=False)
    if f['holat'] == 'faol':
        qs = qs.filter(is_active=True)
    elif f['holat'] == 'bloklangan':
        qs = qs.filter(is_active=False)
    elif f['holat'] == 'kutilmoqda':
        qs = qs.filter(profil__rol=Profil.Rol.OQITUVCHI, profil__tasdiqlangan=False)
    if f['guruh']:
        qs = qs.filter(profil__guruh__iexact=f['guruh'])
    if f['q']:
        q = f['q'].strip()
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
                       | Q(email__icontains=q) | Q(profil__telefon__icontains=q) | Q(profil__guruh__icontains=q))
    sahifa = Paginator(qs, 25).get_page(request.GET.get('sahifa'))
    soni = {
        'hammasi': User.objects.count(),
        'talaba': Profil.objects.filter(rol=Profil.Rol.TALABA, user__is_superuser=False).count(),
        'oqituvchi': Profil.objects.filter(rol=Profil.Rol.OQITUVCHI, user__is_superuser=False).count(),
        'admin': User.objects.filter(is_superuser=True).count(),
    }
    guruhlar = (Profil.objects.exclude(guruh='').values_list('guruh', flat=True).distinct().order_by('guruh'))
    parametrlar = request.GET.copy()
    parametrlar.pop('sahifa', None)
    return render(request, 'superadmin/foydalanuvchilar.html', {
        'sahifa': sahifa, 'f': f, 'soni': soni, 'guruhlar': guruhlar,
        'amallar': OMMAVIY_AMALLAR, 'parametrlar': parametrlar.urlencode(),
    })


@superadmin_kerak
def foydalanuvchi_forma(request, pk=None):
    user = get_object_or_404(User.objects.select_related('profil'), pk=pk) if pk else None
    if user is not None:
        profil_olish(user)
    initial = None
    if user is None:
        initial = {'rol': request.GET.get('rol') if request.GET.get('rol') in Profil.Rol.values else Profil.Rol.TALABA,
                   'is_active': True, 'tasdiqlangan': True}
    kw = {'user': user, 'joriy_admin': request.user}
    if initial is not None:
        kw['initial'] = initial
    form = FoydalanuvchiForm(request.POST or None, **kw)
    if request.method == 'POST' and form.is_valid():
        saqlangan = form.save()
        if user is None:
            messages.success(request, f"«{saqlangan.username}» hisobi yaratildi.")
        else:
            messages.success(request, f"«{saqlangan.username}» ma'lumotlari saqlandi.")
        if 'va_yangi' in request.POST:
            return redirect(reverse('superadmin:foydalanuvchi_yangi') + f"?rol={form.cleaned_data['rol']}")
        return redirect('superadmin:foydalanuvchilar')
    return render(request, 'superadmin/foydalanuvchi_forma.html', {'form': form, 'obj': user})


@superadmin_kerak
def foydalanuvchi_parol(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = ParolForm(request.POST or None, user=user)
    yangi = None
    if request.method == 'POST' and form.is_valid():
        yangi = form.cleaned_data['yangi']
        user.set_password(yangi)
        user.save(update_fields=['password'])
        if user.pk == request.user.pk:
            from django.contrib.auth import update_session_auth_hash
            update_session_auth_hash(request, user)
        messages.success(request, f"«{user.username}» paroli yangilandi.")
        if not form.cleaned_data.get('tasodifiy'):
            return redirect('superadmin:foydalanuvchilar')
    return render(request, 'superadmin/parol.html', {'form': form, 'obj': user, 'yangi': yangi})


@superadmin_kerak
@require_POST
def foydalanuvchi_tezkor(request, pk, amal):
    """Bitta foydalanuvchi uchun tezkor amal (ro'yxatdagi tugmalar)."""
    user = get_object_or_404(User, pk=pk)
    if user.pk == request.user.pk:
        messages.error(request, "Bu amalni o'z hisobingizga qo'llab bo'lmaydi.")
    elif amal in ('tasdiqlash', 'tasdiq_bekor', 'faollashtirish', 'bloklash'):
        _ommaviy_amal(request, amal, [user.pk])
        messages.success(request, f"«{user.username}»: {OMMAVIY_AMALLAR[amal].lower()}.")
    return redirect(_keyingi(request, reverse('superadmin:foydalanuvchilar')))


@superadmin_kerak
def foydalanuvchi_ochirish(request, pk):
    user = get_object_or_404(User.objects.select_related('profil'), pk=pk)
    if user.pk == request.user.pk:
        messages.error(request, "O'z hisobingizni o'chira olmaysiz.")
        return redirect('superadmin:foydalanuvchilar')
    if user.is_superuser and not User.objects.filter(is_superuser=True).exclude(pk=user.pk).exists():
        messages.error(request, "Oxirgi super adminni o'chirib bo'lmaydi.")
        return redirect('superadmin:foydalanuvchilar')
    if request.method == 'POST':
        nom = user.username
        user.delete()
        messages.success(request, f"«{nom}» hisobi o'chirildi.")
        return redirect('superadmin:foydalanuvchilar')
    return render(request, 'superadmin/ochirish.html', {'obj': user})


# ==========================================================================
# Sayt sozlamalari
# ==========================================================================
@superadmin_kerak
def sozlamalar(request):
    sayt = SaytMalumoti.load()
    form = SaytForm(request.POST or None, request.FILES or None, instance=sayt)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, "Sayt sozlamalari saqlandi.")
            return redirect('superadmin:sozlamalar')
        messages.error(request, "Saqlanmadi — qizil bilan belgilangan maydonlarni tuzating.")
    return render(request, 'superadmin/sozlamalar.html', {'form': form, 'sayt': sayt})


# ==========================================================================
# Zaxira nusxa
# ==========================================================================
@superadmin_kerak
def zaxira(request):
    db_yol = Path(settings.DATABASES['default']['NAME'])
    media = Path(settings.MEDIA_ROOT)
    media_hajm = sum(f.stat().st_size for f in media.rglob('*') if f.is_file()) if media.exists() else 0
    if request.method == 'POST':
        if connection.vendor != 'sqlite':
            messages.error(request, "Zaxira faqat SQLite bazasi uchun ishlaydi.")
            return redirect('superadmin:zaxira')
        vaqt = timezone.localtime().strftime('%Y-%m-%d_%H-%M')
        nusxa = Path(tempfile.gettempdir()) / f"rtr_zaxira_{vaqt}.sqlite3"
        manba = sqlite3.connect(str(db_yol))
        nishon = sqlite3.connect(str(nusxa))
        with nishon:
            manba.backup(nishon)       # ishlab turgan bazadan xavfsiz nusxa
        manba.close()
        nishon.close()
        return FileResponse(open(nusxa, 'rb'), as_attachment=True, filename=f"rtr_zaxira_{vaqt}.sqlite3")
    return render(request, 'superadmin/zaxira.html', {
        'db_hajm': db_yol.stat().st_size if db_yol.exists() else 0,
        'media_hajm': media_hajm,
        'media_yol': media, 'db_yol': db_yol,
        'material_soni': Material.objects.count(),
    })
