"""
Super admin paneli — saytni to'liq boshqarish (Django admin o'rniga):
foydalanuvchilar, o'quv kontenti (kontent.py dagi barcha bo'limlar), modul pasporti,
sayt sozlamalari, global qidiruv, amallar jurnali va zaxira nusxa.
"""

import csv
import os
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Count, Q
from django.db.models.deletion import Collector
from django.db.models.functions import TruncDate
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Profil
from accounts.permissions import profil_olish
from core.models import SaytMalumoti
from courses.models import Adabiyot, AmaliyMashq, Atama, BaholashIndikatori, ImtihonTalabi, Material, Modul
from courses.statistika import tayyorlik_hisoboti
from panel.forms import SuperModulForm

from .decorators import ruxsat_kerak
from .forms import FoydalanuvchiForm, ParolForm, SaytForm
from .kontent import BOLIM, BOLIMLAR
from .models import AmalJurnali, jurnalga_yoz
from .ruxsatlar import RUXSATLAR, boshqara_oladi, foydalanuvchi_ruxsatlari

A = AmalJurnali.Amal

User = get_user_model()


def _keyingi(request, standart):
    url = request.POST.get('keyingi') or request.GET.get('keyingi') or ''
    from core.xavfsizlik import xavfsiz_yol
    return xavfsiz_yol(request, url, standart)      # /\evil.com kabi aylanma yo'llar ham to'siladi


# ==========================================================================
# Bosh sahifa
# ==========================================================================
@ruxsat_kerak()
def bosh(request):
    profillar = Profil.objects.select_related('user')
    hafta = timezone.now() - timedelta(days=7)
    sayt = SaytMalumoti.load()
    context = {
        'talabalar': profillar.filter(rol=Profil.Rol.TALABA).count(),
        'oqituvchilar': profillar.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=True).count(),
        'kutayotganlar': profillar.filter(rol=Profil.Rol.OQITUVCHI, tasdiqlangan=False,
                                          user__admin_ruxsati__isnull=True).count(),
        'adminlar': User.objects.filter(is_superuser=True).count(),
        'cheklangan_adminlar': User.objects.filter(admin_ruxsati__isnull=False, is_superuser=False).count(),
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
        'atamalar': Atama.objects.count(),
        'mashqlar': AmaliyMashq.objects.count(),
        'sayt': sayt,
        'royxat_grafik': _royxat_grafigi(14),
        'oxirgi_amallar': AmalJurnali.objects.select_related('foydalanuvchi')[:8],
    }
    return render(request, 'superadmin/bosh.html', context)


def _royxat_grafigi(kun):
    """Oxirgi `kun` kunda ro'yxatdan o'tganlar soni: [{'sana', 'n', 'foiz'}]."""
    bugun = timezone.localdate()
    boshi = bugun - timedelta(days=kun - 1)
    sonlar = dict(
        User.objects.filter(date_joined__date__gte=boshi)
        .annotate(s=TruncDate('date_joined')).values_list('s').annotate(n=Count('id'))
    )
    qatorlar = [{'sana': boshi + timedelta(days=i), 'n': sonlar.get(boshi + timedelta(days=i), 0)} for i in range(kun)]
    eng_kop = max((q['n'] for q in qatorlar), default=0) or 1
    for q in qatorlar:
        q['foiz'] = round(q['n'] * 100 / eng_kop)
    return qatorlar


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
# Amal -> kerakli admin ruxsati
AMAL_RUXSATI = {
    'tasdiqlash': 'foyd_tasdiqlash', 'tasdiq_bekor': 'foyd_tasdiqlash',
    'faollashtirish': 'foyd_bloklash', 'bloklash': 'foyd_bloklash',
    'ochirish': 'foyd_ochirish',
}


def _boshqariladiganlar(request, qs):
    """Oddiy admin uchun: super admin va adminlarni chiqarib tashlash."""
    if request.user.is_superuser:
        return qs
    return qs.filter(is_superuser=False, admin_ruxsati__isnull=True)


def _boshqarish_mumkinmi(request, user):
    if boshqara_oladi(request.user, user):
        return True
    messages.error(request, "Admin va super admin hisoblarini faqat super admin boshqara oladi.")
    return False


def _ommaviy_amal(request, amal, idlar):
    """Belgilangan foydalanuvchilar ustida amal. O'zingizga va oxirgi super adminga ta'sir qilmaydi."""
    qs = _boshqariladiganlar(request, User.objects.filter(pk__in=idlar).exclude(pk=request.user.pk))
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
        ochiriladi = list(qs.values_list('pk', 'username'))
        n = len(ochiriladi)
        qs.delete()
        for pk, nom in ochiriladi:
            jurnalga_yoz(request, A.OCHIRISH, "Foydalanuvchilar", nom, reverse('superadmin:foydalanuvchi', args=[pk]))
    return n


@ruxsat_kerak('foyd_korish')
def foydalanuvchilar(request):
    ruxsat = foydalanuvchi_ruxsatlari(request.user)
    amallar = {k: v for k, v in OMMAVIY_AMALLAR.items() if AMAL_RUXSATI[k] in ruxsat}
    if request.method == 'POST':
        amal = request.POST.get('amal')
        idlar = [int(i) for i in request.POST.getlist('tanlangan') if i.isdigit()]
        if amal in OMMAVIY_AMALLAR and amal not in amallar:
            messages.error(request, "Bu amal uchun sizda ruxsat yo'q.")
        elif amal not in OMMAVIY_AMALLAR:
            messages.error(request, "Amalni tanlang.")
        elif not idlar:
            messages.error(request, "Hech kim belgilanmagan.")
        else:
            if request.user.pk in idlar:
                messages.warning(request, "O'z hisobingiz amaldan chiqarib qo'yildi.")
            n = _ommaviy_amal(request, amal, idlar)
            messages.success(request, f"«{OMMAVIY_AMALLAR[amal]}»: {n} ta foydalanuvchi.")
            if amal != 'ochirish':
                jurnalga_yoz(request, A.OZGARTIRISH, "Foydalanuvchilar", f"{OMMAVIY_AMALLAR[amal]}: {n} ta")
        return redirect(_keyingi(request, reverse('superadmin:foydalanuvchilar')))

    qs = User.objects.select_related('profil', 'admin_ruxsati').order_by('-date_joined')
    f = {k: request.GET.get(k, '') for k in ('rol', 'holat', 'q', 'guruh')}
    if f['rol'] == 'superadmin':
        qs = qs.filter(is_superuser=True)
    elif f['rol'] == 'admin':
        qs = qs.filter(is_superuser=False, admin_ruxsati__isnull=False)
    elif f['rol'] in Profil.Rol.values:
        qs = qs.filter(profil__rol=f['rol'], is_superuser=False, admin_ruxsati__isnull=True)
    if f['holat'] == 'faol':
        qs = qs.filter(is_active=True)
    elif f['holat'] == 'bloklangan':
        qs = qs.filter(is_active=False)
    elif f['holat'] == 'kutilmoqda':
        qs = qs.filter(profil__rol=Profil.Rol.OQITUVCHI, profil__tasdiqlangan=False,
                       is_superuser=False, admin_ruxsati__isnull=True)
    if f['guruh']:
        qs = qs.filter(profil__guruh__iexact=f['guruh'])
    if f['q']:
        q = f['q'].strip()
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
                       | Q(email__icontains=q) | Q(profil__telefon__icontains=q) | Q(profil__guruh__icontains=q))
    sahifa = Paginator(qs, 25).get_page(request.GET.get('sahifa'))
    for u in sahifa:
        u.boshqara = u.pk != request.user.pk and boshqara_oladi(request.user, u)
    oddiy = Profil.objects.filter(user__is_superuser=False, user__admin_ruxsati__isnull=True)
    soni = {
        'hammasi': User.objects.count(),
        'talaba': oddiy.filter(rol=Profil.Rol.TALABA).count(),
        'oqituvchi': oddiy.filter(rol=Profil.Rol.OQITUVCHI).count(),
        'admin': User.objects.filter(is_superuser=False, admin_ruxsati__isnull=False).count(),
        'superadmin': User.objects.filter(is_superuser=True).count(),
    }
    guruhlar = (Profil.objects.exclude(guruh='').values_list('guruh', flat=True).distinct().order_by('guruh'))
    parametrlar = request.GET.copy()
    parametrlar.pop('sahifa', None)
    return render(request, 'superadmin/foydalanuvchilar.html', {
        'sahifa': sahifa, 'f': f, 'soni': soni, 'guruhlar': guruhlar,
        'amallar': amallar, 'parametrlar': parametrlar.urlencode(),
    })


@ruxsat_kerak('foyd_qoshish')
def foydalanuvchi_forma(request, pk=None):
    user = get_object_or_404(User.objects.select_related('profil'), pk=pk) if pk else None
    if user is not None:
        if not _boshqarish_mumkinmi(request, user):
            return redirect('superadmin:foydalanuvchilar')
        profil_olish(user)
    initial = None
    if user is None:
        rol = request.GET.get('rol')
        ruxsatli = [k for k, _ in FoydalanuvchiForm.base_fields['rol'].choices]
        if not request.user.is_superuser:
            ruxsatli = list(Profil.Rol.values)
        initial = {'rol': rol if rol in ruxsatli else Profil.Rol.TALABA,
                   'is_active': True, 'tasdiqlangan': rol != 'admin'}
    kw = {'user': user, 'joriy_admin': request.user}
    if initial is not None:
        kw['initial'] = initial
    form = FoydalanuvchiForm(request.POST or None, **kw)
    if request.method == 'POST' and form.is_valid():
        saqlangan = form.save()
        havola = reverse('superadmin:foydalanuvchi', args=[saqlangan.pk])
        if user is None:
            messages.success(request, f"«{saqlangan.username}» hisobi yaratildi.")
            jurnalga_yoz(request, A.QOSHISH, "Foydalanuvchilar", saqlangan.username, havola)
        else:
            messages.success(request, f"«{saqlangan.username}» ma'lumotlari saqlandi.")
            jurnalga_yoz(request, A.OZGARTIRISH, "Foydalanuvchilar", saqlangan.username, havola)
        if 'va_yangi' in request.POST:
            return redirect(reverse('superadmin:foydalanuvchi_yangi') + f"?rol={form.cleaned_data['rol']}")
        return redirect('superadmin:foydalanuvchilar')
    return render(request, 'superadmin/foydalanuvchi_forma.html', {
        'form': form, 'obj': user, 'admin_yozuvi': form.admin_yozuvi,
    })


@ruxsat_kerak('foyd_parol')
def foydalanuvchi_parol(request, pk):
    user = get_object_or_404(User, pk=pk)
    if not _boshqarish_mumkinmi(request, user):
        return redirect('superadmin:foydalanuvchilar')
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
        jurnalga_yoz(request, A.OZGARTIRISH, "Foydalanuvchilar", f"{user.username} — parol yangilandi")
        if not form.cleaned_data.get('tasodifiy'):
            return redirect('superadmin:foydalanuvchilar')
    return render(request, 'superadmin/parol.html', {'form': form, 'obj': user, 'yangi': yangi})


@ruxsat_kerak('foyd_tasdiqlash', 'foyd_bloklash')
@require_POST
def foydalanuvchi_tezkor(request, pk, amal):
    """Bitta foydalanuvchi uchun tezkor amal (ro'yxatdagi tugmalar)."""
    user = get_object_or_404(User, pk=pk)
    if user.pk == request.user.pk:
        messages.error(request, "Bu amalni o'z hisobingizga qo'llab bo'lmaydi.")
    elif amal in AMAL_RUXSATI and AMAL_RUXSATI[amal] not in foydalanuvchi_ruxsatlari(request.user):
        messages.error(request, "Bu amal uchun sizda ruxsat yo'q.")
    elif not _boshqarish_mumkinmi(request, user):
        pass
    elif amal in ('tasdiqlash', 'tasdiq_bekor', 'faollashtirish', 'bloklash'):
        _ommaviy_amal(request, amal, [user.pk])
        messages.success(request, f"«{user.username}»: {OMMAVIY_AMALLAR[amal].lower()}.")
        jurnalga_yoz(request, A.OZGARTIRISH, "Foydalanuvchilar", f"{user.username} — {OMMAVIY_AMALLAR[amal].lower()}")
    return redirect(_keyingi(request, reverse('superadmin:foydalanuvchilar')))


@ruxsat_kerak('foyd_ochirish')
def foydalanuvchi_ochirish(request, pk):
    user = get_object_or_404(User.objects.select_related('profil'), pk=pk)
    if user.pk == request.user.pk:
        messages.error(request, "O'z hisobingizni o'chira olmaysiz.")
        return redirect('superadmin:foydalanuvchilar')
    if not _boshqarish_mumkinmi(request, user):
        return redirect('superadmin:foydalanuvchilar')
    if user.is_superuser and not User.objects.filter(is_superuser=True).exclude(pk=user.pk).exists():
        messages.error(request, "Oxirgi super adminni o'chirib bo'lmaydi.")
        return redirect('superadmin:foydalanuvchilar')
    if request.method == 'POST':
        nom, havola = user.username, reverse('superadmin:foydalanuvchi', args=[user.pk])
        user.delete()
        messages.success(request, f"«{nom}» hisobi o'chirildi.")
        jurnalga_yoz(request, A.OCHIRISH, "Foydalanuvchilar", nom, havola)
        return redirect('superadmin:foydalanuvchilar')
    return render(request, 'superadmin/ochirish.html', {'obj': user})


# ==========================================================================
# Sayt sozlamalari
# ==========================================================================
@ruxsat_kerak('sozlamalar')
def sozlamalar(request):
    sayt = SaytMalumoti.load()
    form = SaytForm(request.POST or None, request.FILES or None, instance=sayt)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, "Sayt sozlamalari saqlandi.")
            jurnalga_yoz(request, A.OZGARTIRISH, "Sayt sozlamalari", ", ".join(form.changed_data)[:200] or "—",
                         reverse('superadmin:sozlamalar'))
            return redirect('superadmin:sozlamalar')
        messages.error(request, "Saqlanmadi — qizil bilan belgilangan maydonlarni tuzating.")
    return render(request, 'superadmin/sozlamalar.html', {'form': form, 'sayt': sayt})


# ==========================================================================
# Zaxira nusxa
# ==========================================================================
def _zaxira_tayyorlash(db_yol, media=None):
    """Ishlab turgan SQLite bazadan xavfsiz nusxa oladi.

    media berilsa — baza va media papkasi bitta ZIP faylga joylanadi.
    Natija — yopilganda o'zi o'chadigan vaqtinchalik fayl (diskda keraksiz nusxa qolmaydi).
    """
    fd, nusxa_nomi = tempfile.mkstemp(suffix='.sqlite3', prefix='rtr_zaxira_')
    os.close(fd)
    nusxa = Path(nusxa_nomi)
    try:
        manba = sqlite3.connect(str(db_yol))
        nishon = sqlite3.connect(str(nusxa))
        try:
            with nishon:
                manba.backup(nishon)       # ishlab turgan bazadan xavfsiz nusxa
        finally:
            manba.close()
            nishon.close()
        natija = tempfile.TemporaryFile()
        if media is None:
            with open(nusxa, 'rb') as f:
                shutil.copyfileobj(f, natija)
        else:
            with zipfile.ZipFile(natija, 'w', zipfile.ZIP_DEFLATED) as z:
                z.write(nusxa, 'db.sqlite3')
                if media.exists():
                    for f in sorted(media.rglob('*')):
                        if f.is_file():
                            z.write(f, Path('media') / f.relative_to(media))
        natija.seek(0)
        return natija
    finally:
        nusxa.unlink(missing_ok=True)


@ruxsat_kerak('zaxira')
def zaxira(request):
    db_yol = Path(settings.DATABASES['default']['NAME'])
    media = Path(settings.MEDIA_ROOT)
    media_hajm = sum(f.stat().st_size for f in media.rglob('*') if f.is_file()) if media.exists() else 0
    if request.method == 'POST':
        if connection.vendor != 'sqlite':
            messages.error(request, "Zaxira faqat SQLite bazasi uchun ishlaydi.")
            return redirect('superadmin:zaxira')
        vaqt = timezone.localtime().strftime('%Y-%m-%d_%H-%M')
        toliq = request.POST.get('tur') == 'toliq'
        fayl = _zaxira_tayyorlash(db_yol, media if toliq else None)
        if toliq:
            jurnalga_yoz(request, A.BOSHQA, "Zaxira nusxa", f"Baza va fayllar (ZIP) yuklab olindi ({vaqt})")
            return FileResponse(fayl, as_attachment=True, filename=f"rtr_toliq_zaxira_{vaqt}.zip")
        jurnalga_yoz(request, A.BOSHQA, "Zaxira nusxa", f"Baza yuklab olindi ({vaqt})")
        return FileResponse(fayl, as_attachment=True, filename=f"rtr_zaxira_{vaqt}.sqlite3")
    return render(request, 'superadmin/zaxira.html', {
        'db_hajm': db_yol.stat().st_size if db_yol.exists() else 0,
        'media_hajm': media_hajm,
        'media_yol': media, 'db_yol': db_yol,
        'material_soni': Material.objects.count(),
    })


# ==========================================================================
# Foydalanuvchilarni CSV (Excel) ga eksport qilish
# ==========================================================================
EXCEL_BOM = chr(0xFEFF)       # Excel UTF-8 ni to'g'ri ochishi uchun


@ruxsat_kerak('foyd_eksport')
def foydalanuvchilar_eksport(request):
    javob = HttpResponse(content_type='text/csv; charset=utf-8')
    javob['Content-Disposition'] = f'attachment; filename="foydalanuvchilar_{timezone.localdate():%Y-%m-%d}.csv"'
    javob.write(EXCEL_BOM)
    w = csv.writer(javob, delimiter=';')
    w.writerow(["Login", "Familiya", "Ism", "Otasining ismi", "Rol", "Guruh", "Kurs", "Lavozim",
                "Telefon", "E-pochta", "Faol", "Super admin", "Ro'yxatdan o'tgan", "Oxirgi kirish"])
    for u in User.objects.select_related('profil', 'admin_ruxsati').order_by('last_name', 'first_name'):
        p = getattr(u, 'profil', None)
        w.writerow([
            u.username, u.last_name, u.first_name, p.otasining_ismi if p else '',
            "Super admin" if u.is_superuser else "Admin" if hasattr(u, 'admin_ruxsati')
            else (p.get_rol_display() if p else ''),
            p.guruh if p else '', (p.kurs or '') if p else '',
            p.lavozim if p else '', p.telefon if p else '', u.email,
            "ha" if u.is_active else "yo'q", "ha" if u.is_superuser else "yo'q",
            timezone.localtime(u.date_joined).strftime('%d.%m.%Y %H:%M'),
            timezone.localtime(u.last_login).strftime('%d.%m.%Y %H:%M') if u.last_login else '',
        ])
    jurnalga_yoz(request, A.BOSHQA, "Foydalanuvchilar", "CSV eksport")
    return javob


# ==========================================================================
# Modul pasporti (yagona yozuv)
# ==========================================================================
@ruxsat_kerak('modul')
def modul_pasport(request):
    modul = Modul.joriy()
    form = SuperModulForm(request.POST or None, instance=modul)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, "Modul pasporti saqlandi.")
            jurnalga_yoz(request, A.QOSHISH if modul is None else A.OZGARTIRISH, "Modul pasporti",
                         form.instance.modul_nomi, reverse('superadmin:modul'))
            return redirect('superadmin:modul')
        messages.error(request, "Saqlanmadi — qizil bilan belgilangan maydonlarni tuzating.")
    return render(request, 'superadmin/modul.html', {'form': form, 'modul': modul})


# ==========================================================================
# O'quv kontenti: umumiy ro'yxat / forma / o'chirish (kontent.py)
# ==========================================================================
def _bolim(kalit):
    b = BOLIM.get(kalit)
    if b is None:
        raise Http404("Bunday bo'lim yo'q")
    return b


def _bolim_ruxsati_yoq(request, b, ochirish=False):
    """Bo'limning o'z ruxsati (masalan blog — «blog») bo'lmasa: redirect, aks holda None."""
    mumkin = b.ochirish_mumkin(request.user) if ochirish else (
        b.tahrir_mumkin(request.user) or b.ochirish_mumkin(request.user))
    if mumkin:
        return None
    kod = b.ochirish_ruxsati if ochirish else b.ruxsat
    messages.error(request, f"Sizda «{RUXSATLAR.get(kod, b.nomi)}» ruxsati yo'q. Super adminga murojaat qiling.")
    return redirect('superadmin:bosh')


@ruxsat_kerak()
def kontent_royxat(request, kalit):
    if kalit == 'fanlar':          # eski manzil: saytdagi fanlar ro'yxati
        return redirect('superadmin:kontent', 'kasb_fanlari')
    b = _bolim(kalit)
    if (javob := _bolim_ruxsati_yoq(request, b)):
        return javob
    if request.method == 'POST':
        idlar = [int(i) for i in request.POST.getlist('tanlangan') if i.isdigit()]
        if not b.ochirish_mumkin(request.user):
            messages.error(request, f"{b.nomi}: o'chirish uchun sizda ruxsat yo'q.")
        elif request.POST.get('amal') != 'ochirish':
            messages.error(request, "Amalni tanlang.")
        elif not idlar:
            messages.error(request, "Hech narsa belgilanmagan.")
        else:
            qs = b.model.objects.filter(pk__in=idlar)
            n = 0
            for obj in qs:                 # signal'lar (fayllarni o'chirish) ishlashi uchun birma-bir
                nom, havola = str(obj), reverse('superadmin:kontent_tahrir', args=[kalit, obj.pk])
                obj.delete()
                jurnalga_yoz(request, A.OCHIRISH, b.nomi, nom, havola)
                n += 1
            messages.success(request, f"{n} ta {b.birlik} o'chirildi.")
        return redirect(_keyingi(request, reverse('superadmin:kontent', args=[kalit])))

    qs = b.queryset()
    f = {'q': request.GET.get('q', '').strip()}
    if f['q']:
        qs = b.qidir(qs, f['q'])
    filtrlangan = bool(f['q'])
    for fl in b.filtrlar:
        v = request.GET.get(fl.param, '')
        if v and v not in {k for k, _ in fl.tanlovlar}:
            v = ''                     # noto'g'ri qiymat (?natija=abc) — 500 emas, filtrsiz
        f[fl.param] = v
        if v:
            qs = qs.filter(**{fl.lookup: v})
            filtrlangan = True
    sahifa = Paginator(qs, 30).get_page(request.GET.get('sahifa'))
    qatorlar = [(obj, [(u, u.chiqar(obj)) for u in b.ustunlar], b.sayt_url(obj) if b.sayt_url else None)
                for obj in sahifa]
    parametrlar = request.GET.copy()
    parametrlar.pop('sahifa', None)
    return render(request, 'superadmin/kontent_royxat.html', {
        'b': b, 'sahifa': sahifa, 'qatorlar': qatorlar, 'f': f,
        'filtr_qiymatlari': [(fl, f.get(fl.param, '')) for fl in b.filtrlar],
        'parametrlar': parametrlar.urlencode(), 'filtrlangan': filtrlangan,
        'jami': b.soni(),
    })


@ruxsat_kerak()
def kontent_forma(request, kalit, pk=None):
    b = _bolim(kalit)
    if not b.tahrir_mumkin(request.user):
        return _bolim_ruxsati_yoq(request, b, ochirish=False) or redirect('superadmin:kontent', kalit)
    if b.kalit == 'natijalar' and Modul.joriy() is None:
        messages.warning(request, "Avval modul pasportini to'ldiring — o'qitish natijalari modulga bog'lanadi.")
        return redirect('superadmin:modul')
    obj = get_object_or_404(b.model, pk=pk) if pk else None
    kw = b.forma_kwargs()
    if obj is None:
        # ?mavzu=5 kabi boshlang'ich qiymatlar
        boshlangich = {k: v for k, v in request.GET.items() if k in ('mavzu', 'natija', 'indikator', 'turi')}
        if boshlangich:
            kw['initial'] = boshlangich
    form = b.forma(request.POST or None, request.FILES or None, instance=obj, **kw)
    if request.method == 'POST':
        if form.is_valid():
            if obj is None and hasattr(form.instance, 'muallif_id') and not form.instance.muallif_id:
                form.instance.muallif = request.user          # blog post muallifi
            saqlangan = form.save()
            havola = reverse('superadmin:kontent_tahrir', args=[kalit, saqlangan.pk])
            jurnalga_yoz(request, A.QOSHISH if obj is None else A.OZGARTIRISH, b.nomi, str(saqlangan), havola)
            messages.success(request, f"«{saqlangan}» saqlandi.")
            if 'va_yangi' in request.POST:
                return redirect('superadmin:kontent_yangi', kalit)
            if 'davom' in request.POST:
                return redirect(havola)
            return redirect('superadmin:kontent', kalit)
        messages.error(request, "Saqlanmadi — qizil bilan belgilangan maydonlarni tuzating.")

    guruhlar = None
    if b.maydon_guruhlari:
        guruhlar = [(nom, ikonka, [form[m] for m in maydonlar if m in form.fields])
                    for nom, ikonka, maydonlar in b.maydon_guruhlari]
    return render(request, 'superadmin/kontent_forma.html', {
        'b': b, 'form': form, 'obj': obj, 'guruhlar': guruhlar,
        'sayt_url': b.sayt_url(obj) if (obj and b.sayt_url) else None,
    })


def _bogliq_obyektlar(obj):
    """O'chirilganda birga o'chadigan obyektlar: [(nomi, soni), ...]."""
    c = Collector(using='default')
    c.collect([obj])
    natija = {}
    for model, obyektlar in c.data.items():
        if model is type(obj):
            continue
        nom = str(model._meta.verbose_name_plural)
        natija[nom] = natija.get(nom, 0) + len(obyektlar)
    for qs in c.fast_deletes:
        n = qs.count()
        if n:
            nom = str(qs.model._meta.verbose_name_plural)
            natija[nom] = natija.get(nom, 0) + n
    return sorted(natija.items())


@ruxsat_kerak()
def kontent_ochirish(request, kalit, pk):
    b = _bolim(kalit)
    if (javob := _bolim_ruxsati_yoq(request, b, ochirish=True)):
        return javob
    obj = get_object_or_404(b.model, pk=pk)
    if request.method == 'POST':
        nom, havola = str(obj), reverse('superadmin:kontent_tahrir', args=[kalit, obj.pk])
        obj.delete()
        messages.success(request, f"«{nom}» o'chirildi.")
        jurnalga_yoz(request, A.OCHIRISH, b.nomi, nom, havola)
        return redirect('superadmin:kontent', kalit)
    return render(request, 'superadmin/kontent_ochirish.html', {
        'b': b, 'obj': obj, 'bogliqlar': _bogliq_obyektlar(obj),
    })


# ==========================================================================
# Global qidiruv
# ==========================================================================
@ruxsat_kerak()
def qidiruv(request):
    q = request.GET.get('q', '').strip()
    natijalar = []
    ruxsat = foydalanuvchi_ruxsatlari(request.user)
    if len(q) >= 2 and 'foyd_korish' in ruxsat:
        foyd = list(User.objects.select_related('profil').filter(
            Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
            | Q(email__icontains=q) | Q(profil__guruh__icontains=q) | Q(profil__telefon__icontains=q))[:10])
        if foyd:
            natijalar.append({
                'nomi': "Foydalanuvchilar", 'ikonka': 'bi-people',
                'royxat_url': reverse('superadmin:foydalanuvchilar'),
                'elementlar': [{'sarlavha': u.profil.toliq_ism if hasattr(u, 'profil') else u.username,
                                'izoh': u.username, 'url': reverse('superadmin:foydalanuvchi', args=[u.pk])}
                               for u in foyd],
            })
    if len(q) >= 2:
        for b in BOLIMLAR:
            if not ({b.ruxsat, b.ochirish_ruxsati} & ruxsat):
                continue
            topildi = list(b.qidir(b.queryset(), q)[:8])
            if topildi:
                natijalar.append({
                    'nomi': b.nomi, 'ikonka': b.ikonka,
                    'royxat_url': reverse('superadmin:kontent', args=[b.kalit]),
                    'elementlar': [{'sarlavha': str(o), 'izoh': b.birlik,
                                    'url': reverse('superadmin:kontent_tahrir', args=[b.kalit, o.pk])}
                                   for o in topildi],
                })
    return render(request, 'superadmin/qidiruv.html', {
        'q': q, 'natijalar': natijalar, 'jami': sum(len(n['elementlar']) for n in natijalar),
    })


# ==========================================================================
# Amallar jurnali
# ==========================================================================
@ruxsat_kerak('jurnal')
def jurnal(request):
    qs = AmalJurnali.objects.select_related('foydalanuvchi')
    f = {k: request.GET.get(k, '') for k in ('amal', 'bolim', 'q')}
    if f['amal'] in A.values:
        qs = qs.filter(amal=f['amal'])
    if f['bolim']:
        qs = qs.filter(bolim=f['bolim'])
    if f['q']:
        qs = qs.filter(Q(obyekt__icontains=f['q']) | Q(foydalanuvchi__username__icontains=f['q']))
    sahifa = Paginator(qs, 40).get_page(request.GET.get('sahifa'))
    parametrlar = request.GET.copy()
    parametrlar.pop('sahifa', None)
    return render(request, 'superadmin/jurnal.html', {
        'sahifa': sahifa, 'f': f, 'amallar': [c for c in A.choices if c[0] != A.OCHIRISH],
        'bolimlar': AmalJurnali.objects.values_list('bolim', flat=True).distinct().order_by('bolim'),
        'parametrlar': parametrlar.urlencode(),
    })
